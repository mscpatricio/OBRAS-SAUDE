"""Regra inegociável 5 — conflito de interesse bloqueia.

A comparação é pelo cadastro do órgão (`orgao_id`, identificado por CNPJ), nunca por texto.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.db.models import Impedimento


def _vigentes(em: date):
    return (Impedimento.inicio <= em, or_(Impedimento.fim.is_(None), Impedimento.fim >= em))


def impedimentos_ativos(db: Session, orgao_ids: Iterable[int], em: date) -> list[Impedimento]:
    """Impedimentos de qualquer membro da equipe, vigentes em `em`, para os órgãos dados."""
    ids = set(orgao_ids)
    if not ids:
        return []
    consulta = (
        select(Impedimento)
        .where(Impedimento.orgao_id.in_(ids), *_vigentes(em))
        .order_by(Impedimento.orgao_id, Impedimento.membro_equipe)
    )
    return list(db.scalars(consulta))


def orgaos_impedidos(db: Session, em: date) -> set[int]:
    """Ids dos órgãos com algum impedimento vigente em `em`."""
    return set(db.scalars(select(Impedimento.orgao_id).where(*_vigentes(em))))
