from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Config
from app.db.models import Caso, Cliente, Contrato, Evento, Usuario
from app.dominio.enums import Perfil, Produto, StatusCaso
from app.painel.formularios import CasoForm, validar
from app.painel.web import (
    PODE_ABRIR_CASO,
    avisar,
    exigir_perfil,
    ip_de,
    obter_config,
    obter_db,
    obter_ou_404,
    render,
    usuario_atual,
)
from app.servicos.casos import (
    ENCERRAVEIS_SEM_PROTOCOLO,
    TRANSICOES,
    ConflitoDeInteresse,
    ErroDeCaso,
    abrir_caso,
    contratos_do_caso,
    data_limite_do_caso,
    encerrar_caso,
)
from app.ingestao.pipeline import sincronizar_caso
from app.painel.rotas.acompanhamento import contexto_de_acompanhamento
from app.painel.rotas.documentos import contexto_de_documentos
from app.painel.rotas.financeiro import contexto_financeiro
from app.servicos.conflito import impedimentos_ativos

rotas = APIRouter()


def _alvo(db: Session, contrato_id: int | None, cliente_id: int | None) -> tuple[Cliente, Contrato | None]:
    """Um caso nasce de um contrato (P2 a P5) ou da carteira de um cliente (P1). A Gestão
    Contínua (P6) é contratada na página do cliente, não aberta como caso."""
    if contrato_id is not None:
        contrato = obter_ou_404(db, Contrato, contrato_id)
        return contrato.cliente, contrato
    if cliente_id is not None:
        return obter_ou_404(db, Cliente, cliente_id), None
    raise HTTPException(400, "Abra o caso a partir de um contrato ou da carteira de um cliente.")


def _form(request, db, config, cliente, contrato, valores, erros, status_code=200, bloqueio=None):
    hoje = config.hoje()
    alcancados = contratos_do_caso(cliente, contrato, hoje)
    return render(
        request,
        "casos/form.html",
        status_code=status_code,
        cliente=cliente,
        contrato=contrato,
        alcancados=alcancados,
        produtos=[p for p in Produto if p.de_carteira == (contrato is None) and p is not Produto.P6],
        analistas=db.scalars(
            select(Usuario).where(Usuario.perfil == Perfil.ANALISTA, Usuario.ativo).order_by(Usuario.nome)
        ).all(),
        # A checagem aparece já ao abrir o formulário; quem decide é sempre `abrir_caso`.
        impedimentos=bloqueio or impedimentos_ativos(db, {c.orgao_id for c in alcancados}, hoje),
        data_limite=data_limite_do_caso(alcancados),
        v=valores,
        erros=erros,
    )


@rotas.get("/casos/novo")
def novo(
    request: Request,
    contrato_id: int | None = None,
    cliente_id: int | None = None,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(exigir_perfil(*PODE_ABRIR_CASO)),
):
    cliente, contrato = _alvo(db, contrato_id, cliente_id)
    padrao = {"analista_id": usuario.id if usuario.perfil == Perfil.ANALISTA else None}
    return _form(request, db, config, cliente, contrato, padrao, {})


@rotas.post("/casos/novo")
async def criar(
    request: Request,
    contrato_id: int | None = None,
    cliente_id: int | None = None,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(exigir_perfil(*PODE_ABRIR_CASO)),
):
    cliente, contrato = _alvo(db, contrato_id, cliente_id)
    dados = await request.form()
    form, erros = validar(CasoForm, dados)
    if erros or not form:
        return _form(request, db, config, cliente, contrato, dados, erros, 422)
    analista = db.get(Usuario, form.analista_id) if form.analista_id else None
    if form.analista_id and analista is None:
        return _form(request, db, config, cliente, contrato, dados, {"analista_id": "Analista não encontrado."}, 422)
    try:
        caso = abrir_caso(
            db,
            cliente=cliente,
            contrato=contrato,
            produto=form.produto,
            analista=analista,
            usuario=usuario,
            hoje=config.hoje(),
            ip=ip_de(request),
        )
    except ConflitoDeInteresse as conflito:
        return _form(request, db, config, cliente, contrato, dados, {}, 409, bloqueio=conflito.impedimentos)
    except ErroDeCaso as erro:
        return _form(request, db, config, cliente, contrato, dados, {"__all__": str(erro)}, 422)
    avisar(request, f"Caso nº {caso.id} aberto em rascunho.")
    return RedirectResponse(f"/casos/{caso.id}", 303)


@rotas.get("/casos/{caso_id}")
def detalhe(
    caso_id: int,
    request: Request,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(usuario_atual),
):
    caso = obter_ou_404(db, Caso, caso_id)
    hoje = config.hoje()
    try:
        sincronizar_caso(db, caso, hoje)  # p.ex.: suspensão encerrada com a extração já terminada
    except ErroDeCaso:
        db.rollback()
    historico = db.scalars(
        select(Evento).where(Evento.entidade == "caso", Evento.entidade_id == caso.id).order_by(Evento.id)
    ).all()
    return render(
        request,
        "casos/detalhe.html",
        **contexto_de_documentos(db, caso, usuario, config),
        alcancados=contratos_do_caso(caso.cliente, caso.contrato, hoje),
        proximos=sorted(TRANSICOES[caso.status]),
        historico=historico,
        pode_encerrar=caso.status in ENCERRAVEIS_SEM_PROTOCOLO and usuario.perfil in PODE_ABRIR_CASO,
        producao=_producao(caso, usuario),
        **contexto_de_acompanhamento(caso, usuario),
        **contexto_financeiro(db, caso, usuario, config),
    )


_TEXTOS_DA_PRODUCAO = {
    StatusCaso.CALCULANDO: "Os campos estão validados. Parametrize a planilha e rode o motor de cálculo.",
    StatusCaso.REDIGINDO: "Cálculo concluído. Os textos estão em redação.",
    StatusCaso.AUDITANDO: "O dossiê está em auditoria.",
    StatusCaso.REVISAO_HUMANA: "O dossiê passou pelas auditorias e aguarda a aprovação de um analista.",
    StatusCaso.ENTREGUE: "Dossiê aprovado e entregue. O pacote final está guardado.",
}


def _producao(caso: Caso, usuario: Usuario) -> dict | None:
    """Atalho, na tela do caso, para as telas de cálculo e de dossiê."""
    depois_da_entrega = caso.valor_pedido_mensal is not None and caso.status not in _TEXTOS_DA_PRODUCAO
    if caso.status not in _TEXTOS_DA_PRODUCAO and not depois_da_entrega:
        return None
    return {
        "texto": _TEXTOS_DA_PRODUCAO.get(caso.status, "O cálculo e o dossiê deste caso ficam guardados."),
        "pode_abrir": usuario.perfil in PODE_ABRIR_CASO,
        "etapa": "calculo" if caso.status is StatusCaso.CALCULANDO else "dossie",
        "tem_dossie": caso.status is not StatusCaso.CALCULANDO,
    }


@rotas.post("/casos/{caso_id}/encerrar")
async def encerrar(
    caso_id: int,
    request: Request,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(exigir_perfil(*PODE_ABRIR_CASO)),
):
    caso = obter_ou_404(db, Caso, caso_id)
    motivo = str((await request.form()).get("motivo") or "")
    try:
        encerrar_caso(db, caso, motivo, usuario, config.hoje(), ip_de(request))
    except ErroDeCaso as erro:
        db.rollback()
        avisar(request, str(erro), "erro")
        return RedirectResponse(f"/casos/{caso.id}#encerrar", 303)
    avisar(request, "Caso encerrado sem protocolo. Os documentos brutos serão excluídos em 12 meses.")
    return RedirectResponse(f"/casos/{caso.id}", 303)
