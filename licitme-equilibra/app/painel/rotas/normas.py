"""Base curada de normas (M8): cadastro e conferência por pessoas da equipe."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.base_curada import normas as servico
from app.config import Config
from app.db.models import Norma, Usuario
from app.painel.web import (
    PODE_OPERAR_DOCUMENTOS,
    avisar,
    exigir_perfil,
    ip_de,
    obter_config,
    obter_db,
    obter_ou_404,
    render,
    usuario_atual,
)
from app.servicos.casos import ErroDeCaso

rotas = APIRouter()
curador = exigir_perfil(*PODE_OPERAR_DOCUMENTOS)


def _data(texto: str) -> date | None:
    try:
        return date.fromisoformat(texto.strip()) if texto.strip() else None
    except ValueError:
        return None


@rotas.get("/normas")
def lista(
    request: Request,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(usuario_atual),
):
    normas = db.scalars(select(Norma).order_by(Norma.codigo)).all()
    return render(
        request,
        "normas/lista.html",
        normas=normas,
        sugestoes=servico.sugestoes_pendentes(db),
        pode_curar=usuario.perfil in PODE_OPERAR_DOCUMENTOS,
        utilizaveis=sum(n.utilizavel_em(config.hoje()) for n in normas),
    )


def _form(request: Request, norma: Norma | None, v: dict, erro: str | None = None, status_code: int = 200):
    return render(request, "normas/form.html", status_code=status_code, norma=norma, v=v, erro=erro)


@rotas.get("/normas/nova")
def nova(request: Request, codigo: str = "", _usuario: Usuario = Depends(curador)):
    sugerida = dict(servico.SUGERIDAS).get(codigo)
    return _form(request, None, {"codigo": codigo if sugerida else "", "dispositivo": sugerida or ""})


@rotas.get("/normas/{norma_id}/editar")
def editar(norma_id: int, request: Request, db: Session = Depends(obter_db), _usuario: Usuario = Depends(curador)):
    norma = obter_ou_404(db, Norma, norma_id)
    v = {
        "codigo": norma.codigo,
        "dispositivo": norma.dispositivo,
        "texto_resumo": norma.texto_resumo,
        "url_oficial": norma.url_oficial,
        "vigente_desde": norma.vigente_desde.isoformat(),
        "vigente_ate": norma.vigente_ate.isoformat() if norma.vigente_ate else "",
    }
    return _form(request, norma, v)


async def _salvar(request: Request, db: Session, usuario: Usuario, norma: Norma | None):
    form = await request.form()
    v = {k: str(form.get(k) or "") for k in ("codigo", "dispositivo", "texto_resumo", "url_oficial", "vigente_desde", "vigente_ate")}
    dados = {**v, "vigente_desde": _data(v["vigente_desde"]), "vigente_ate": _data(v["vigente_ate"])}
    try:
        salva = servico.salvar(db, norma, dados, usuario, ip_de(request))
    except ErroDeCaso as erro:
        db.rollback()
        return _form(request, norma, v, str(erro), 422)
    avisar(request, f"{salva.codigo} salva. Ela só entra na lista do redator depois de conferida na fonte oficial.")
    return RedirectResponse("/normas", 303)


@rotas.post("/normas/nova")
async def criar(request: Request, db: Session = Depends(obter_db), usuario: Usuario = Depends(curador)):
    return await _salvar(request, db, usuario, None)


@rotas.post("/normas/{norma_id}/editar")
async def alterar(norma_id: int, request: Request, db: Session = Depends(obter_db), usuario: Usuario = Depends(curador)):
    return await _salvar(request, db, usuario, obter_ou_404(db, Norma, norma_id))


@rotas.post("/normas/{norma_id}/conferir")
def conferir(
    norma_id: int,
    request: Request,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(curador),
):
    norma = obter_ou_404(db, Norma, norma_id)
    servico.conferir(db, norma, usuario, config.hoje(), ip_de(request))
    avisar(request, f"{norma.codigo} conferida por {usuario.nome}.")
    return RedirectResponse("/normas", 303)


@rotas.post("/normas/{norma_id}/retirar-conferencia")
def retirar(norma_id: int, request: Request, db: Session = Depends(obter_db), usuario: Usuario = Depends(curador)):
    norma = obter_ou_404(db, Norma, norma_id)
    servico.retirar_conferencia(db, norma, usuario, ip_de(request))
    avisar(request, f"{norma.codigo} voltou a aguardar conferência e saiu da lista do redator.")
    return RedirectResponse("/normas", 303)
