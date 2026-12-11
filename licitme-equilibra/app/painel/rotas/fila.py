"""Fila de produção: casos por status, analista e data-limite (menor data-limite primeiro)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.db.models import Caso, Usuario
from app.dominio.enums import Perfil, StatusCaso
from app.config import Config
from app.painel.web import obter_config, obter_db, render, usuario_atual
from app.servicos.casos import ids_dos_suspensos

rotas = APIRouter()

FINAIS = [s for s in StatusCaso if s.final]


@rotas.get("/")
def fila(
    request: Request,
    status: str = "",
    analista: str = "",
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(usuario_atual),
):
    consulta = (
        select(Caso)
        .options(selectinload(Caso.cliente), selectinload(Caso.contrato), selectinload(Caso.analista))
        # menor data-limite primeiro; casos sem data-limite vão para o fim
        .order_by(Caso.data_limite_protocolo.is_(None), Caso.data_limite_protocolo, Caso.id)
    )
    if status in StatusCaso.__members__:
        consulta = consulta.where(Caso.status == StatusCaso[status])
    elif status != "todos":
        status = ""
        consulta = consulta.where(Caso.status.not_in(FINAIS))
    if analista == "sem":
        consulta = consulta.where(Caso.analista_id.is_(None))
    elif analista.isdigit():
        consulta = consulta.where(Caso.analista_id == int(analista))
    else:
        analista = ""

    por_status = dict(db.execute(select(Caso.status, func.count()).group_by(Caso.status)).all())
    analistas = db.scalars(
        select(Usuario).where(Usuario.perfil == Perfil.ANALISTA, Usuario.ativo).order_by(Usuario.nome)
    ).all()
    casos = db.scalars(consulta).all()
    return render(
        request,
        "fila.html",
        casos=casos,
        suspensos=ids_dos_suspensos(db, casos, config.hoje()),
        por_status=[(s, por_status[s]) for s in StatusCaso if s in por_status],
        analistas=analistas,
        filtro_status=status,
        filtro_analista=analista,
    )
