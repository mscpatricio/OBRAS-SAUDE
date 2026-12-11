"""Cadastro único de órgãos contratantes, identificados por CNPJ."""

from __future__ import annotations

import re

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import Config
from app.db.models import Contrato, Orgao, Usuario
from app.dominio.validadores import chave_orgao
from app.painel.formularios import OrgaoForm, validar
from app.painel.web import (
    PODE_CADASTRAR,
    SO_ADMIN,
    avisar,
    exigir_perfil,
    ip_de,
    obter_config,
    obter_db,
    obter_ou_404,
    render,
    usuario_atual,
)
from app.servicos import eventos
from app.servicos.conflito import orgaos_impedidos

rotas = APIRouter()

# Para onde o cadastro de órgão pode devolver o usuário (nunca um endereço externo).
_PROXIMOS = re.compile(r"/(clientes/\d+/contratos/novo|contratos/\d+/editar|impedimentos)")


def _proximo_seguro(proximo: str | None) -> str | None:
    return proximo if proximo and _PROXIMOS.fullmatch(proximo) else None


def _form(request: Request, orgao: Orgao | None, valores, erros, proximo, status_code=200):
    return render(
        request, "orgaos/form.html", status_code=status_code, orgao=orgao, v=valores, erros=erros, proximo=proximo
    )


def _conferir_unicidade(db: Session, form: OrgaoForm, erros: dict[str, str], ignorar_id: int | None = None) -> None:
    def existe(condicao) -> Orgao | None:
        consulta = select(Orgao).where(condicao)
        if ignorar_id is not None:
            consulta = consulta.where(Orgao.id != ignorar_id)
        return db.scalar(consulta)

    repetido = existe(Orgao.cnpj == form.cnpj)
    if repetido:
        erros["cnpj"] = f"Este CNPJ já está cadastrado: {repetido.rotulo}."
    repetido = existe(Orgao.nome_chave == chave_orgao(form.nome))
    if repetido:
        erros["nome"] = f"Já existe um órgão com este nome: {repetido.rotulo}."


@rotas.get("/orgaos")
def listar(
    request: Request,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    _: Usuario = Depends(usuario_atual),
):
    linhas = db.execute(
        select(Orgao, func.count(Contrato.id))
        .outerjoin(Contrato, Contrato.orgao_id == Orgao.id)
        .group_by(Orgao.id)
        .order_by(Orgao.nome)
    ).all()
    return render(request, "orgaos/lista.html", linhas=linhas, impedidos=orgaos_impedidos(db, config.hoje()))


@rotas.get("/orgaos/novo")
def novo(request: Request, proximo: str | None = None, _: Usuario = Depends(exigir_perfil(*PODE_CADASTRAR))):
    return _form(request, None, {}, {}, _proximo_seguro(proximo))


@rotas.post("/orgaos/novo")
async def criar(
    request: Request,
    proximo: str | None = None,
    db: Session = Depends(obter_db),
    usuario: Usuario = Depends(exigir_perfil(*PODE_CADASTRAR)),
):
    proximo = _proximo_seguro(proximo)
    dados = await request.form()
    form, erros = validar(OrgaoForm, dados)
    if form:
        _conferir_unicidade(db, form, erros)
    if erros or not form:
        return _form(request, None, dados, erros, proximo, 422)
    orgao = Orgao(**form.model_dump())
    db.add(orgao)
    db.flush()
    eventos.registrar(
        db,
        "ORGAO_CRIADO",
        usuario=usuario,
        entidade="orgao",
        entidade_id=orgao.id,
        detalhes={"nome": orgao.nome, "cnpj": orgao.cnpj},
        ip=ip_de(request),
    )
    db.commit()
    avisar(request, f"Órgão cadastrado: {orgao.rotulo}.")
    return RedirectResponse(f"{proximo}?orgao_id={orgao.id}" if proximo else "/orgaos", 303)


@rotas.get("/orgaos/{orgao_id}/editar")
def editar(
    orgao_id: int, request: Request, db: Session = Depends(obter_db), _: Usuario = Depends(exigir_perfil(*SO_ADMIN))
):
    orgao = obter_ou_404(db, Orgao, orgao_id)
    return _form(request, orgao, {c: getattr(orgao, c) for c in OrgaoForm.model_fields}, {}, None)


@rotas.post("/orgaos/{orgao_id}/editar")
async def atualizar(
    orgao_id: int,
    request: Request,
    db: Session = Depends(obter_db),
    usuario: Usuario = Depends(exigir_perfil(*SO_ADMIN)),
):
    orgao = obter_ou_404(db, Orgao, orgao_id)
    dados = await request.form()
    form, erros = validar(OrgaoForm, dados)
    if form:
        _conferir_unicidade(db, form, erros, ignorar_id=orgao.id)
    if erros or not form:
        return _form(request, orgao, dados, erros, None, 422)
    antes = {"nome": orgao.nome, "sigla": orgao.sigla, "cnpj": orgao.cnpj}
    for campo, valor in form.model_dump().items():
        setattr(orgao, campo, valor)
    eventos.registrar(
        db,
        "ORGAO_ALTERADO",
        usuario=usuario,
        entidade="orgao",
        entidade_id=orgao.id,
        detalhes={"antes": antes, "depois": form.model_dump()},
        ip=ip_de(request),
    )
    db.commit()
    avisar(request, "Órgão atualizado.")
    return RedirectResponse("/orgaos", 303)
