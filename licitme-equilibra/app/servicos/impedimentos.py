"""Registro e encerramento de impedimentos, com o efeito sobre os casos em andamento."""

from __future__ import annotations

from datetime import date

from sqlalchemy.orm import Session

from app.db.models import Caso, Impedimento, Orgao, Usuario
from app.servicos import eventos
from app.servicos.casos import casos_alcancados_por_orgao, impedimentos_do_caso


def registrar_impedimento(
    db: Session,
    *,
    orgao: Orgao,
    membro_equipe: str,
    motivo: str,
    inicio: date,
    fim: date | None,
    usuario: Usuario,
    hoje: date,
    ip: str | None = None,
) -> tuple[Impedimento, list[Caso]]:
    """Grava o impedimento e devolve os casos em andamento que ele alcança.

    Se o impedimento já vale hoje, esses casos ficam suspensos de imediato e a suspensão
    entra no histórico de cada um. Se começa no futuro, a suspensão passa a valer na data
    de início, sem nova ação de ninguém."""
    impedimento = Impedimento(orgao_id=orgao.id, membro_equipe=membro_equipe, motivo=motivo, inicio=inicio, fim=fim)
    db.add(impedimento)
    db.flush()
    eventos.registrar(
        db,
        "IMPEDIMENTO_CRIADO",
        usuario=usuario,
        entidade="impedimento",
        entidade_id=impedimento.id,
        detalhes={"membro": membro_equipe, "orgao_id": orgao.id, "orgao": orgao.nome},
        ip=ip,
    )
    alcancados = casos_alcancados_por_orgao(db, orgao.id, hoje)
    if impedimento.ativo_em(hoje):
        for caso in alcancados:
            eventos.registrar(
                db,
                "CASO_SUSPENSO_POR_IMPEDIMENTO",
                usuario=usuario,
                entidade="caso",
                entidade_id=caso.id,
                detalhes={"impedimento_id": impedimento.id, "membro": membro_equipe, "orgao": orgao.nome},
                ip=ip,
            )
    db.commit()
    return impedimento, alcancados


def encerrar_impedimento(
    db: Session, impedimento: Impedimento, fim: date, usuario: Usuario, hoje: date, ip: str | None = None
) -> list[Caso]:
    """Define o último dia de vigência. Devolve os casos que voltaram a ficar livres hoje."""
    estava_ativo = impedimento.ativo_em(hoje)
    impedimento.fim = fim
    eventos.registrar(
        db,
        "IMPEDIMENTO_ENCERRADO",
        usuario=usuario,
        entidade="impedimento",
        entidade_id=impedimento.id,
        detalhes={"fim": fim.isoformat()},
        ip=ip,
    )
    db.flush()
    liberados: list[Caso] = []
    if estava_ativo and not impedimento.ativo_em(hoje):
        for caso in casos_alcancados_por_orgao(db, impedimento.orgao_id, hoje):
            if not impedimentos_do_caso(db, caso, hoje):  # pode haver outro impedimento vigente
                liberados.append(caso)
                eventos.registrar(
                    db,
                    "CASO_LIBERADO_FIM_DO_IMPEDIMENTO",
                    usuario=usuario,
                    entidade="caso",
                    entidade_id=caso.id,
                    detalhes={"impedimento_id": impedimento.id},
                    ip=ip,
                )
    db.commit()
    return liberados
