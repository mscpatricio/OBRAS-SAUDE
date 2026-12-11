"""Radar do PNCP (M6): órgãos monitorados, contratos publicados por fornecedor e importação
de um contrato publicado para a carteira do cliente.

A API de consulta do PNCP não filtra por fornecedor: o radar baixa os contratos dos órgãos
monitorados e a busca por CNPJ é feita nessa cópia local.
"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.config import Config
from app.db.models import Cliente, Contrato, ContratoPncp, Orgao, Prospect, Usuario
from app.dominio import enums as e
from app.dominio.validadores import cnpj_valido, decimal_br, limpar_cnpj
from app.motor import prazos
from app.motor.base import ErroDeCalculo
from app.motor.estimativa_raiox import valor_mensal_de_referencia
from app.painel.web import (
    PODE_CADASTRAR,
    avisar,
    exigir_perfil,
    ip_de,
    obter_config,
    obter_db,
    obter_ou_404,
    render,
)
from app.radar import pncp
from app.servicos import comercial, eventos
from app.servicos.casos import ErroDeCaso

rotas = APIRouter()
prospector = exigir_perfil(*comercial.PODE_PROSPECTAR)
MAXIMO_NA_LISTA = 200


def _data(texto: str) -> date | None:
    try:
        return date.fromisoformat(texto.strip()) if texto.strip() else None
    except ValueError:
        return None


def referencia_mensal(publicado: ContratoPncp):
    """Valor global ÷ meses de vigência, só como ponto de partida para quem preenche."""
    meses = pncp.meses_de_vigencia(publicado.vigencia_inicio, publicado.vigencia_fim)
    if meses is None or publicado.valor_global is None:
        return None, meses
    try:
        return valor_mensal_de_referencia(publicado.valor_global, meses), meses
    except ErroDeCalculo:
        return None, meses


@rotas.get("/radar")
def painel(
    request: Request,
    cnpj: str = "",
    q: str = "",
    encerrados: str = "",
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(prospector),
):
    hoje = config.hoje()
    cnpj, q = cnpj.strip(), " ".join(q.split())
    erro = None
    consulta = select(ContratoPncp)
    if cnpj:
        if cnpj_valido(cnpj):
            consulta = consulta.where(ContratoPncp.fornecedor_ni == limpar_cnpj(cnpj))
        else:
            erro = "CNPJ inválido (confira os dígitos verificadores)."
    if q:
        trecho = f"%{q.lower()}%"
        consulta = consulta.where(or_(func.lower(ContratoPncp.objeto).like(trecho), func.lower(ContratoPncp.fornecedor_nome).like(trecho)))
    if not encerrados:
        consulta = consulta.where(ContratoPncp.vigencia_fim >= hoje)
    contratos = [] if erro else list(db.scalars(consulta.order_by(ContratoPncp.vigencia_fim, ContratoPncp.id).limit(MAXIMO_NA_LISTA + 1)))
    cnpjs = {c.fornecedor_ni for c in contratos}
    prospects = {p.cnpj: p for p in db.scalars(select(Prospect).where(Prospect.cnpj.in_(cnpjs)))} if cnpjs else {}
    clientes = {c.cnpj: c for c in db.scalars(select(Cliente).where(Cliente.cnpj.in_(cnpjs)))} if cnpjs else {}
    importados = set(db.scalars(select(Contrato.id_pncp).where(Contrato.id_pncp.in_({c.numero_controle for c in contratos})))) if contratos else set()
    orgaos = db.scalars(select(Orgao).order_by(Orgao.monitorado_pncp.desc(), Orgao.nome)).all()
    return render(
        request,
        "radar/painel.html",
        status_code=422 if erro else 200,
        contratos=contratos[:MAXIMO_NA_LISTA],
        cortado=len(contratos) > MAXIMO_NA_LISTA,
        maximo=MAXIMO_NA_LISTA,
        filtro={"cnpj": cnpj, "q": q, "encerrados": bool(encerrados)},
        erro=erro,
        prospects=prospects,
        clientes=clientes,
        limites={c.id: prazos.data_limite_protocolo(c.vigencia_fim)[0] for c in contratos if c.vigencia_fim},
        importados=importados,
        orgaos=orgaos,
        total_baixados=db.scalar(select(func.count(ContratoPncp.id))),
        gravado=config.pncp_modo.lower() == "gravado",
        pode_importar=usuario.perfil in PODE_CADASTRAR,
    )  # fmt: skip


@rotas.post("/radar/orgaos/{orgao_id}/monitorar")
def monitorar(orgao_id: int, request: Request, db: Session = Depends(obter_db), usuario: Usuario = Depends(prospector)):
    orgao = obter_ou_404(db, Orgao, orgao_id)
    if not orgao.monitorado_pncp and not orgao.cnpj:
        avisar(request, "O órgão não tem CNPJ cadastrado: complete o cadastro antes de monitorar.", "erro")
        return RedirectResponse("/radar#orgaos", 303)
    orgao.monitorado_pncp = not orgao.monitorado_pncp
    eventos.registrar(
        db, "PNCP_MONITORAMENTO_LIGADO" if orgao.monitorado_pncp else "PNCP_MONITORAMENTO_DESLIGADO",
        usuario=usuario, entidade="orgao", entidade_id=orgao.id, ip=ip_de(request),
    )  # fmt: skip
    db.commit()
    avisar(request, f"{orgao.nome}: {'entra' if orgao.monitorado_pncp else 'sai'} do radar do PNCP.")
    return RedirectResponse("/radar#orgaos", 303)


@rotas.post("/radar/orgaos/{orgao_id}/sincronizar")
def sincronizar(
    orgao_id: int,
    request: Request,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(prospector),
):
    orgao = obter_ou_404(db, Orgao, orgao_id)
    if not orgao.monitorado_pncp:
        raise HTTPException(409, "O órgão não está no radar.")
    fonte = pncp.criar_fonte(config)
    try:
        r = pncp.sincronizar_orgao(db, fonte, orgao, config.hoje(), dias_iniciais=config.pncp_dias_iniciais, usuario=usuario, ip=ip_de(request))
    finally:
        fonte.fechar()
    if r.erro:
        avisar(request, f"{orgao.nome}: a consulta ao PNCP falhou e nada foi gravado. {r.erro}", "erro")
    else:
        avisar(request, f"{orgao.nome}: {r.novos} contrato(s) novo(s), {r.atualizados} atualizado(s) e {r.ignorados} ignorado(s), de {r.inicio:%d/%m/%Y} a {r.fim:%d/%m/%Y}.")
    return RedirectResponse("/radar#orgaos", 303)


@rotas.post("/radar/contratos/{publicado_id}/prospectar")
def prospectar(publicado_id: int, request: Request, db: Session = Depends(obter_db), usuario: Usuario = Depends(prospector)):
    publicado = obter_ou_404(db, ContratoPncp, publicado_id)
    try:
        prospect = comercial.prospectar_do_radar(db, publicado, usuario, ip_de(request))
    except ErroDeCaso as erro:
        db.rollback()
        avisar(request, str(erro), "erro")
        return RedirectResponse("/radar", 303)
    return RedirectResponse(f"/comercial/prospects/{prospect.id}", 303)


# ------------------------------------------------------------------ importação para a carteira


def _form_importar(request, publicado, cliente, v, erro=None, status_code=200):
    return render(
        request, "radar/importar.html", status_code=status_code, p=publicado, cliente=cliente, v=v, erro=erro,
        categorias=list(e.CategoriaContrato), esferas=list(e.Esfera),
    )  # fmt: skip


def _cliente_do_publicado(db: Session, publicado: ContratoPncp) -> Cliente:
    cliente = db.scalar(select(Cliente).where(Cliente.cnpj == publicado.fornecedor_ni))
    if cliente is None:
        raise HTTPException(409, "O fornecedor deste contrato não é cliente cadastrado. Feche o prospect ou cadastre o cliente antes.")
    return cliente


@rotas.get("/radar/contratos/{publicado_id}/importar")
def importar(publicado_id: int, request: Request, db: Session = Depends(obter_db), _: Usuario = Depends(exigir_perfil(*PODE_CADASTRAR))):
    publicado = obter_ou_404(db, ContratoPncp, publicado_id)
    cliente = _cliente_do_publicado(db, publicado)
    referencia, meses = referencia_mensal(publicado)
    esfera = pncp.ESFERAS.get(publicado.esfera or "")
    v = {
        "numero": publicado.numero or "",
        "esfera": esfera.value if esfera else "",
        "inicio_vigencia": publicado.vigencia_inicio.isoformat() if publicado.vigencia_inicio else "",
        "fim_vigencia": publicado.vigencia_fim.isoformat() if publicado.vigencia_fim else "",
        "valor_mensal": format(referencia, "f").replace(".", ",") if referencia is not None else "",
        "_meses": meses,
    }
    return _form_importar(request, publicado, cliente, v)


@rotas.post("/radar/contratos/{publicado_id}/importar")
async def importar_salvar(
    publicado_id: int, request: Request, db: Session = Depends(obter_db), usuario: Usuario = Depends(exigir_perfil(*PODE_CADASTRAR))
):
    publicado = obter_ou_404(db, ContratoPncp, publicado_id)
    cliente = _cliente_do_publicado(db, publicado)
    form = await request.form()
    v = {k: str(form.get(k) or "").strip() for k in ("numero", "categoria", "esfera", "inicio_vigencia", "fim_vigencia", "valor_mensal")}
    try:
        try:
            categoria, esfera = e.CategoriaContrato(v["categoria"]), e.Esfera(v["esfera"])
        except ValueError:
            raise pncp.ErroPncp("Escolha a categoria e a esfera do contrato.") from None
        inicio, fim = _data(v["inicio_vigencia"]), _data(v["fim_vigencia"])
        if not v["numero"] or inicio is None or fim is None:
            raise pncp.ErroPncp("Informe o número e as datas de vigência do contrato.")
        try:
            mensal = decimal_br(v["valor_mensal"]) if v["valor_mensal"] else None
        except ValueError:
            raise pncp.ErroPncp("Valor mensal inválido.") from None
        if mensal is not None and mensal <= 0:
            raise pncp.ErroPncp("O valor mensal deve ser maior que zero.")
        contrato = pncp.importar_contrato(
            db, publicado, cliente, pncp.DadosDeImportacao(categoria, esfera, v["numero"][:60], inicio, fim, mensal), usuario, ip_de(request)
        )
    except (pncp.ErroPncp, ErroDeCaso) as erro:
        db.rollback()
        return _form_importar(request, publicado, cliente, v, str(erro), 422)
    avisar(request, "Contrato importado do PNCP. Complete o cadastro (índice de reajuste, sindicato, data do orçamento) e confira o valor mensal.")
    return RedirectResponse(f"/contratos/{contrato.id}", 303)
