"""Documentos do caso: termo de confidencialidade, upload, validação lado a lado."""

from __future__ import annotations

from datetime import date
from urllib.parse import quote

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.datastructures import UploadFile

from app.config import Config
from app.db.models import CampoExtraido, Caso, Documento, Evento, Usuario
from app.dominio.enums import StatusDocumento, TipoDocumento
from app.ingestao import ocr
from app.ingestao.fila import ErroDeFila, enfileirar
from app.ingestao.schemas import SCHEMAS
from app.ingestao.schemas.base import ValorInvalido
from app.painel.web import (
    PODE_OPERAR_DOCUMENTOS,
    avisar,
    exigir_perfil,
    ip_de,
    obter_config,
    obter_db,
    obter_ou_404,
    render,
)
from app.servicos import documentos as servico
from app.servicos.casos import ErroDeCaso, impedimentos_do_caso
from app.servicos.cofre import Cofre, ErroDeCofre

rotas = APIRouter()
operador = exigir_perfil(*PODE_OPERAR_DOCUMENTOS)


def contexto_de_documentos(db: Session, caso: Caso, usuario: Usuario, config: Config) -> dict:
    """O que a seção "Documentos" da tela do caso precisa saber."""
    suspensao = impedimentos_do_caso(db, caso, config.hoje())
    return {
        "caso": caso,
        "suspensao": suspensao,
        "documentos": caso.documentos,
        "pode_operar": usuario.perfil in PODE_OPERAR_DOCUMENTOS,
        "aceita_documentos": caso.status in servico.ETAPAS_DE_DOCUMENTOS and not suspensao,
        "em_andamento": any(d.status.em_andamento for d in caso.documentos),
        "indicadores": servico.indicadores(caso.documentos),
        "pendencias": servico.pendencias_do_caso(caso),
        "tipos": list(TipoDocumento),
        "ia_simulada": _ia_simulada(config),
        "pode_destravar": servico.pode_destravar,
    }


def _ia_simulada(config: Config) -> bool:
    try:
        return config.ia_simulada()
    except RuntimeError:
        return False


def _agendar(request: Request, db: Session, doc: Documento, tarefas: BackgroundTasks) -> None:
    try:
        enfileirar(request.app.state, doc.id, tarefas)
    except ErroDeFila as erro:
        doc.status = StatusDocumento.FALHOU
        doc.erro = f"{erro} Use “Reprocessar” quando ela voltar."
        db.commit()
        avisar(request, f"{doc.nome_arquivo}: {erro}", "erro")


def _voltar(caso_id: int) -> RedirectResponse:
    return RedirectResponse(f"/casos/{caso_id}#documentos", 303)


# ------------------------------------------------------------------ na tela do caso


@rotas.post("/casos/{caso_id}/termo")
async def registrar_termo(
    caso_id: int,
    request: Request,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(operador),
):
    caso = obter_ou_404(db, Caso, caso_id)
    dados = await request.form()
    try:
        assinado_em = date.fromisoformat(str(dados.get("assinado_em") or ""))
    except ValueError:
        avisar(request, "Informe a data de assinatura do termo.", "erro")
        return _voltar(caso.id)
    try:
        servico.registrar_termo(
            db,
            caso,
            referencia=str(dados.get("referencia") or ""),
            assinado_em=assinado_em,
            usuario=usuario,
            hoje=config.hoje(),
            ip=ip_de(request),
        )
    except ErroDeCaso as erro:
        db.rollback()
        avisar(request, str(erro), "erro")
        return _voltar(caso.id)
    avisar(request, "Termo de confidencialidade registrado. O caso já pode receber documentos.")
    return _voltar(caso.id)


@rotas.post("/casos/{caso_id}/documentos")
async def enviar(
    caso_id: int,
    request: Request,
    tarefas: BackgroundTasks,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(operador),
):
    caso = obter_ou_404(db, Caso, caso_id)
    dados = await request.form()
    arquivos = [a for a in dados.getlist("arquivos") if isinstance(a, UploadFile) and a.filename]
    if not arquivos:
        avisar(request, "Escolha ao menos um arquivo.", "erro")
        return _voltar(caso.id)
    tipo_informado = str(dados.get("tipo") or "")
    try:
        tipo = TipoDocumento(tipo_informado) if tipo_informado else None
    except ValueError:
        raise HTTPException(400, "Tipo de documento inválido.") from None
    try:
        cofre = Cofre.da_config(config)
    except ErroDeCofre as erro:
        avisar(request, str(erro), "erro")
        return _voltar(caso.id)

    limite = config.upload_max_mb * 1024 * 1024
    recebidos = 0
    for arquivo in arquivos:
        conteudo = await arquivo.read(limite + 1)
        try:
            doc = servico.receber_documento(
                db,
                caso,
                nome=arquivo.filename,
                conteudo=conteudo,
                tipo=tipo,
                usuario=usuario,
                cofre=cofre,
                hoje=config.hoje(),
                limite_bytes=limite,
                ip=ip_de(request),
            )
        except ErroDeCaso as erro:
            db.rollback()
            avisar(request, f"{arquivo.filename}: {erro}", "erro")
            continue
        _agendar(request, db, doc, tarefas)
        recebidos += 1
    if recebidos:
        avisar(request, f"{recebidos} documento(s) recebido(s) e cifrado(s). O processamento segue em segundo plano.")
    return _voltar(caso.id)


@rotas.get("/casos/{caso_id}/documentos")
def lista(
    caso_id: int,
    request: Request,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(operador),
):
    """Trecho da tela do caso, consultado a cada poucos segundos enquanto há processamento."""
    caso = obter_ou_404(db, Caso, caso_id)
    contexto = contexto_de_documentos(db, caso, usuario, config)
    resposta = render(request, "documentos/_lista.html", **contexto)
    if not contexto["em_andamento"]:
        resposta.headers["HX-Refresh"] = "true"  # terminou: recarrega a tela (o status do caso mudou)
    return resposta


@rotas.post("/casos/{caso_id}/concluir-validacao")
def concluir(
    caso_id: int,
    request: Request,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(operador),
):
    caso = obter_ou_404(db, Caso, caso_id)
    try:
        servico.concluir_validacao(db, caso, usuario, config.hoje(), ip_de(request))
    except ErroDeCaso as erro:
        db.rollback()
        avisar(request, str(erro), "erro")
        return _voltar(caso.id)
    avisar(request, "Validação concluída. O caso seguiu para o cálculo.")
    return RedirectResponse(f"/casos/{caso.id}", 303)


# ------------------------------------------------------------------ tela do documento


def _tela(request: Request, db: Session, config: Config, doc: Documento, **extra):
    campos = doc.campos
    grupos: list[tuple[str, list[CampoExtraido]]] = []
    for campo in campos:
        if not grupos or grupos[-1][0] != campo.grupo:
            grupos.append((campo.grupo, []))
        grupos[-1][1].append(campo)
    historico = db.scalars(
        select(Evento).where(Evento.entidade == "documento", Evento.entidade_id == doc.id).order_by(Evento.id.desc()).limit(40)
    ).all()
    return render(
        request,
        "documentos/detalhe.html",
        doc=doc,
        caso=doc.caso,
        grupos=grupos,
        indicadores=servico.indicadores([doc]),
        editavel=_editavel(db, doc, config),
        tem_schema=doc.tipo in SCHEMAS,
        tipos=list(TipoDocumento),
        ia_simulada=_ia_simulada(config),
        valor_para_tela=servico.valor_para_tela,
        pode_destravar=servico.pode_destravar(doc),
        pode_baixar=servico.pode_baixar_original,
        pagina=1,
        campo_em_foco=None,
        historico=historico,
        **extra,
    )


def _editavel(db: Session, doc: Documento, config: Config) -> bool:
    return (
        doc.status in (StatusDocumento.EXTRAIDO, StatusDocumento.VALIDADO)
        and doc.mascarado_em is None
        and doc.caso.status in servico.ETAPAS_DE_DOCUMENTOS
        and not impedimentos_do_caso(db, doc.caso, config.hoje())
    )


@rotas.get("/documentos/{doc_id}")
def detalhe(
    doc_id: int,
    request: Request,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(operador),
):
    doc = obter_ou_404(db, Documento, doc_id)
    servico.registrar_acesso(db, doc, "DOCUMENTO_VISUALIZADO", usuario, ip_de(request))
    return _tela(request, db, config, doc)


@rotas.get("/documentos/{doc_id}/situacao")
def situacao(doc_id: int, db: Session = Depends(obter_db), _: Usuario = Depends(operador)):
    """Consulta periódica da tela do documento enquanto ele é processado. Não mostra conteúdo
    (por isso não entra no log de acessos); quando o processamento termina, manda recarregar."""
    doc = obter_ou_404(db, Documento, doc_id)
    resposta = Response(status_code=204)
    if not doc.status.em_andamento:
        resposta.headers["HX-Refresh"] = "true"
    return resposta


@rotas.get("/documentos/{doc_id}/visor")
def visor(
    doc_id: int,
    request: Request,
    pagina: int = 1,
    campo: int | None = None,
    db: Session = Depends(obter_db),
    _: Usuario = Depends(operador),
):
    """Trecho com a imagem de uma página — é o lado direito da validação."""
    doc = obter_ou_404(db, Documento, doc_id)
    total = doc.paginas or 1
    return render(
        request, "documentos/_visor.html", doc=doc, pagina=min(max(pagina, 1), total), campo_em_foco=campo
    )


@rotas.get("/documentos/{doc_id}/pagina/{numero}.png")
def imagem_da_pagina(
    doc_id: int,
    numero: int,
    request: Request,
    campo: int | None = None,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(operador),
):
    doc = obter_ou_404(db, Documento, doc_id)
    if doc.mascarado_em is not None:  # a página da folha mostra nomes e CPF: depois do mascaramento, não mais
        raise HTTPException(404, "Folha com dados pessoais mascarados: a imagem da página não é mais exibida.")
    destaque = None
    if campo is not None:
        alvo = db.get(CampoExtraido, campo)
        if alvo is not None and alvo.documento_id == doc.id and alvo.pagina == numero:
            destaque = alvo.trecho_origem
    try:
        conteudo = servico.conteudo_do_documento(doc, Cofre.da_config(config))
        png = ocr.imagem_da_pagina(conteudo, doc.formato, numero, destaque)
    except (ErroDeCaso, ErroDeCofre, ocr.ErroDeLeitura) as erro:
        raise HTTPException(404, str(erro)) from None
    # A imagem é conteúdo do documento: quem a pede sem ter aberto a tela também fica no log
    servico.registrar_acesso(db, doc, "DOCUMENTO_VISUALIZADO", usuario, ip_de(request), se_nao_houver_em_minutos=30)
    return Response(png, media_type="image/png", headers={"Cache-Control": "private, no-store"})


@rotas.get("/documentos/{doc_id}/arquivo")
def baixar(
    doc_id: int,
    request: Request,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(operador),
):
    doc = obter_ou_404(db, Documento, doc_id)
    if not servico.pode_baixar_original(doc, usuario):
        servico.registrar_acesso(db, doc, "DOCUMENTO_DOWNLOAD_NEGADO", usuario, ip_de(request))
        raise HTTPException(403, "O original de uma folha com dados pessoais mascarados só é baixado pelo admin.")
    try:
        conteudo = servico.conteudo_do_documento(doc, Cofre.da_config(config))
    except (ErroDeCaso, ErroDeCofre) as erro:
        raise HTTPException(404, str(erro)) from None
    servico.registrar_acesso(db, doc, "DOCUMENTO_BAIXADO", usuario, ip_de(request))
    return Response(
        conteudo,
        media_type=ocr.FORMATOS[doc.formato],
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(doc.nome_arquivo)}",
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


def _acao(nome: str, sucesso: str, *, enfileira: bool = False, volta_ao_caso: bool = False):
    """Fábrica das rotas POST de uma ação simples sobre o documento."""

    def rota(
        doc_id: int,
        request: Request,
        tarefas: BackgroundTasks,
        db: Session = Depends(obter_db),
        config: Config = Depends(obter_config),
        usuario: Usuario = Depends(operador),
    ):
        doc = obter_ou_404(db, Documento, doc_id)
        caso_id = doc.caso_id
        destino = f"/casos/{caso_id}#documentos" if volta_ao_caso else f"/documentos/{doc.id}"
        try:
            resultado = getattr(servico, nome)(db, doc, usuario, config.hoje(), ip_de(request))
        except ErroDeCaso as erro:
            db.rollback()
            avisar(request, str(erro), "erro")
            return RedirectResponse(f"/documentos/{doc_id}", 303)
        if enfileira:
            _agendar(request, db, doc, tarefas)
        avisar(request, sucesso.format(n=resultado))
        return RedirectResponse(destino, 303)

    return rota


rotas.post("/documentos/{doc_id}/reprocessar")(_acao("reprocessar", "Documento devolvido à fila.", enfileira=True))
rotas.post("/documentos/{doc_id}/preencher")(_acao("preencher_manualmente", "Campos abertos para preenchimento manual."))
rotas.post("/documentos/{doc_id}/mascarar")(
    _acao("mascarar_folha", "Vínculo concluído: dados pessoais de {n} empregado(s) mascarados.")
)
rotas.post("/documentos/{doc_id}/remover")(_acao("remover_documento", "Documento removido.", volta_ao_caso=True))


@rotas.post("/documentos/{doc_id}/tipo")
async def definir_tipo(
    doc_id: int,
    request: Request,
    tarefas: BackgroundTasks,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(operador),
):
    doc = obter_ou_404(db, Documento, doc_id)
    try:
        tipo = TipoDocumento(str((await request.form()).get("tipo") or ""))
    except ValueError:
        raise HTTPException(400, "Tipo de documento inválido.") from None
    try:
        servico.definir_tipo(db, doc, tipo, usuario, config.hoje(), ip_de(request))
    except ErroDeCaso as erro:
        db.rollback()
        avisar(request, str(erro), "erro")
        return RedirectResponse(f"/documentos/{doc.id}", 303)
    _agendar(request, db, doc, tarefas)
    avisar(request, f"Tipo definido como “{tipo.rotulo}”. O documento voltou à fila.")
    return RedirectResponse(f"/documentos/{doc.id}", 303)


@rotas.post("/campos/{campo_id}")
async def validar_campo(
    campo_id: int,
    request: Request,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(operador),
):
    campo = obter_ou_404(db, CampoExtraido, campo_id)
    doc = campo.documento
    dados = await request.form()
    erro_do_campo = None
    try:
        servico.validar_campo(
            db,
            campo,
            digitado=str(dados.get("valor") or ""),
            nao_consta=dados.get("acao") == "nao_consta",
            usuario=usuario,
            hoje=config.hoje(),
            ip=ip_de(request),
        )
    except ValorInvalido as erro:
        db.rollback()
        erro_do_campo = str(erro)
    except ErroDeCaso as erro:
        db.rollback()
        erro_do_campo = str(erro)

    if request.headers.get("HX-Request"):
        return render(
            request,
            "documentos/_campo_resposta.html",
            status_code=422 if erro_do_campo else 200,
            c=campo,
            doc=doc,
            indicadores=servico.indicadores([doc]),
            editavel=_editavel(db, doc, config),
            valor_para_tela=servico.valor_para_tela,
            erro_do_campo=erro_do_campo,
            digitado=str(dados.get("valor") or "") if erro_do_campo else None,
        )
    if erro_do_campo:
        avisar(request, f"{campo.rotulo}: {erro_do_campo}", "erro")
    return RedirectResponse(f"/documentos/{doc.id}#campo-{campo.id}", 303)
