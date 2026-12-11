"""Base curada (M8): índices de reajuste e convenções coletivas, com "fonte" e "conferido em".

Como nas normas, o sistema não traz dado pronto: uma pessoa cadastra com a fonte e outra
conferência o libera. A Gestão Contínua só reage a índice e a CCT conferidos.
"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.base_curada import indices as servico
from app.config import Config
from app.db.models import Cct, Indice, Usuario
from app.dominio.enums import NomeIndice
from app.dominio.validadores import decimal_br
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


# ------------------------------------------------------------------ índices


def _tela_indices(request, db, usuario, v=None, erro=None, editando=None, status_code=200):
    return render(
        request, "base_curada/indices.html", status_code=status_code,
        indices=db.scalars(select(Indice).order_by(Indice.competencia.desc(), Indice.nome)).all(),
        nomes=list(NomeIndice), pode_curar=usuario.perfil in PODE_OPERAR_DOCUMENTOS, v=v or {}, erro=erro, editando=editando,
    )  # fmt: skip


@rotas.get("/indices")
def indices(request: Request, editar: int | None = None, db: Session = Depends(obter_db), usuario: Usuario = Depends(usuario_atual)):
    editando = db.get(Indice, editar) if editar and usuario.perfil in PODE_OPERAR_DOCUMENTOS else None
    v = {}
    if editando is not None:
        v = {
            "nome": editando.nome.value, "competencia": f"{editando.competencia:%Y-%m}",
            "numero": format(editando.valor_numero_indice.normalize(), "f").replace(".", ","), "fonte": editando.fonte,
        }  # fmt: skip
    return _tela_indices(request, db, usuario, v, editando=editando)


@rotas.post("/indices")
async def salvar_indice(request: Request, db: Session = Depends(obter_db), usuario: Usuario = Depends(curador)):
    form = await request.form()
    v = {k: str(form.get(k) or "").strip() for k in ("id", "nome", "competencia", "numero", "fonte")}
    indice = db.get(Indice, int(v["id"])) if v["id"].isdigit() else None
    try:
        try:
            nome = NomeIndice(v["nome"])
        except ValueError:
            raise servico.ErroDeBaseCurada("Escolha o índice.") from None
        try:
            numero = decimal_br(v["numero"]) if v["numero"] else None
        except ValueError:
            raise servico.ErroDeBaseCurada("Número-índice inválido.") from None
        servico.salvar_indice(
            db, indice, nome=nome, competencia=_data(f"{v['competencia']}-01") if v["competencia"] else None, numero=numero,
            fonte=v["fonte"], usuario=usuario, ip=ip_de(request),
        )  # fmt: skip
    except ErroDeCaso as erro:
        db.rollback()
        return _tela_indices(request, db, usuario, v, str(erro), indice, 422)
    avisar(request, "Índice salvo. Ele só é usado depois de conferido na fonte.")
    return RedirectResponse("/indices", 303)


@rotas.post("/indices/{indice_id}/conferir")
def conferir_indice(
    indice_id: int, request: Request, db: Session = Depends(obter_db), config: Config = Depends(obter_config), usuario: Usuario = Depends(curador)
):
    indice = obter_ou_404(db, Indice, indice_id)
    servico.conferir_indice(db, indice, usuario, config.hoje(), ip_de(request))
    avisar(request, f"{indice.nome.value} de {indice.competencia:%m/%Y} conferido por {usuario.nome}.")
    return RedirectResponse("/indices", 303)


# ------------------------------------------------------------------ convenções coletivas

_CAMPOS_DE_DATA = ("data_base", "vigencia_inicio", "vigencia_fim")


def _form_cct(request, cct, v, erro=None, status_code=200):
    return render(request, "base_curada/cct_form.html", status_code=status_code, cct=cct, v=v, erro=erro, ufs=servico.UFS)


@rotas.get("/ccts")
def ccts(request: Request, db: Session = Depends(obter_db), usuario: Usuario = Depends(usuario_atual)):
    return render(
        request, "base_curada/ccts.html",
        ccts=db.scalars(select(Cct).order_by(Cct.data_base.desc(), Cct.sindicato_laboral)).all(),
        pode_curar=usuario.perfil in PODE_OPERAR_DOCUMENTOS,
    )  # fmt: skip


@rotas.get("/ccts/nova")
def nova_cct(request: Request, _: Usuario = Depends(curador)):
    return _form_cct(request, None, {})


@rotas.get("/ccts/{cct_id}/editar")
def editar_cct(cct_id: int, request: Request, db: Session = Depends(obter_db), _: Usuario = Depends(curador)):
    cct = obter_ou_404(db, Cct, cct_id)
    v = {c: (getattr(cct, c).isoformat() if c in _CAMPOS_DE_DATA else (getattr(cct, c) or "")) for c in servico.CAMPOS_CCT}
    return _form_cct(request, cct, v)


async def _salvar_cct(request: Request, db: Session, usuario: Usuario, cct: Cct | None):
    form = await request.form()
    v = {c: str(form.get(c) or "").strip() for c in servico.CAMPOS_CCT}
    dados = {**v, **{c: _data(v[c]) for c in _CAMPOS_DE_DATA}}
    try:
        servico.salvar_cct(db, cct, dados, usuario, ip_de(request))
    except ErroDeCaso as erro:
        db.rollback()
        return _form_cct(request, cct, v, str(erro), 422)
    avisar(request, "Convenção coletiva salva. A Gestão Contínua só reage a ela depois da conferência na fonte.")
    return RedirectResponse("/ccts", 303)


@rotas.post("/ccts/nova")
async def criar_cct(request: Request, db: Session = Depends(obter_db), usuario: Usuario = Depends(curador)):
    return await _salvar_cct(request, db, usuario, None)


@rotas.post("/ccts/{cct_id}/editar")
async def alterar_cct(cct_id: int, request: Request, db: Session = Depends(obter_db), usuario: Usuario = Depends(curador)):
    return await _salvar_cct(request, db, usuario, obter_ou_404(db, Cct, cct_id))


@rotas.post("/ccts/{cct_id}/conferir")
def conferir_cct(
    cct_id: int, request: Request, db: Session = Depends(obter_db), config: Config = Depends(obter_config), usuario: Usuario = Depends(curador)
):
    cct = obter_ou_404(db, Cct, cct_id)
    servico.conferir_cct(db, cct, usuario, config.hoje(), ip_de(request))
    avisar(request, f"Convenção de {cct.sindicato_laboral} (data-base {cct.data_base:%d/%m/%Y}) conferida por {usuario.nome}.")
    return RedirectResponse("/ccts", 303)
