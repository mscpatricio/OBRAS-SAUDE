"""Log de auditoria: quem fez o quê e quando."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.db.models import Evento, Usuario


def registrar(
    db: Session,
    acao: str,
    *,
    usuario: Usuario | None = None,
    entidade: str | None = None,
    entidade_id: int | None = None,
    detalhes: dict[str, Any] | None = None,
    ip: str | None = None,
) -> Evento:
    """Acrescenta um evento à sessão. Quem chama faz o commit junto com a operação registrada."""
    evento = Evento(
        usuario_id=usuario.id if usuario else None,
        acao=acao,
        entidade=entidade,
        entidade_id=entidade_id,
        detalhes_json=detalhes,
        ip=ip,
    )
    db.add(evento)
    return evento
