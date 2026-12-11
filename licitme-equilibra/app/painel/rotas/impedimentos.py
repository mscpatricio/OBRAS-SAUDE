"""Cadastro de impedimentos (conflito de interesse) da equipe."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Config
from app.db.models import Contrato, Impedimento, Usuario
from app.painel.formularios import EncerrarImpedimentoForm, ImpedimentoForm, validar
from app.painel.web import (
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

rotas = APIRouter()


def _lista(request: Request, db: Session, valores, erros, status_code=200):
    impedimentos = db.scalars(select(Impedimento).order_by(Impedimento.orgao, Impedimento.membro_equipe)).all()
    orgaos = sorted(set(db.scalars(select(Contrato.orgao))) | {i.orgao for i in impedimentos})
    membros = sorted(set(db.scalars(select(Usuario.nome).where(Usuario.ativo))) | {i.membro_equipe for i in impedimentos})
    return render(
        request,
        "impedimentos/lista.html",
        status_code=status_code,
        impedimentos=impedimentos,
        orgaos=orgaos,
        membros=membros,
        v=valores,
        erros=erros,
    )


@rotas.get("/impedimentos")
def listar(
    request: Request,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    _: Usuario = Depends(usuario_atual),
):
    return _lista(request, db, {"inicio": config.hoje()}, {})


@rotas.post("/impedimentos")
async def criar(
    request: Request, db: Session = Depends(obter_db), usuario: Usuario = Depends(exigir_perfil(*SO_ADMIN))
):
    dados = await request.form()
    form, erros = validar(ImpedimentoForm, dados)
    if erros or not form:
        return _lista(request, db, dados, erros, 422)
    impedimento = Impedimento(**form.model_dump())
    db.add(impedimento)
    db.flush()
    eventos.registrar(
        db,
        "IMPEDIMENTO_CRIADO",
        usuario=usuario,
        entidade="impedimento",
        entidade_id=impedimento.id,
        detalhes={"membro": impedimento.membro_equipe, "orgao": impedimento.orgao},
        ip=ip_de(request),
    )
    db.commit()
    avisar(request, f"Impedimento registrado: novos casos com {impedimento.orgao} ficam bloqueados.")
    return RedirectResponse("/impedimentos", 303)


@rotas.post("/impedimentos/{impedimento_id}/encerrar")
async def encerrar(
    impedimento_id: int,
    request: Request,
    db: Session = Depends(obter_db),
    usuario: Usuario = Depends(exigir_perfil(*SO_ADMIN)),
):
    impedimento = obter_ou_404(db, Impedimento, impedimento_id)
    form, erros = validar(EncerrarImpedimentoForm, await request.form())
    if form and form.fim < impedimento.inicio:
        erros["fim"] = "O fim não pode ser anterior ao início."
    if erros or not form:
        avisar(request, f"Não foi possível encerrar: {erros.get('fim', 'data inválida')}", "erro")
        return RedirectResponse("/impedimentos", 303)
    impedimento.fim = form.fim
    eventos.registrar(
        db,
        "IMPEDIMENTO_ENCERRADO",
        usuario=usuario,
        entidade="impedimento",
        entidade_id=impedimento.id,
        detalhes={"fim": form.fim.isoformat()},
        ip=ip_de(request),
    )
    db.commit()
    avisar(request, "Impedimento encerrado na data informada.")
    return RedirectResponse("/impedimentos", 303)
