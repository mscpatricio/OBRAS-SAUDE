"""Regra inegociável 5 — conflito de interesse bloqueia."""

from __future__ import annotations

from datetime import date

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.db.models import Impedimento
from app.dominio.validadores import chave_orgao


def impedimentos_ativos(db: Session, orgaos: list[str], em: date) -> list[Impedimento]:
    """Impedimentos de qualquer membro da equipe, vigentes em `em`, para os órgãos dados."""
    chaves = {chave_orgao(o) for o in orgaos}
    if not chaves:
        return []
    consulta = (
        select(Impedimento)
        .where(
            Impedimento.orgao_chave.in_(chaves),
            Impedimento.inicio <= em,
            or_(Impedimento.fim.is_(None), Impedimento.fim >= em),
        )
        .order_by(Impedimento.orgao, Impedimento.membro_equipe)
    )
    return list(db.scalars(consulta))
