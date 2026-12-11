"""Tarefas executadas pelo worker do RQ (`rq worker equilibra`)."""

from __future__ import annotations

from functools import lru_cache

from app.config import obter_config
from app.db.session import criar_fabrica, criar_motor
from app.ingestao.fila import executar


@lru_cache
def _fabrica():
    return criar_fabrica(criar_motor(obter_config().database_url))


def processar_documento(documento_id: int) -> None:
    executar(_fabrica(), obter_config(), documento_id)


def redacao(caso_id: int, tipos: list[str] | None = None) -> None:
    from app.servicos.producao import executar_redacao

    executar_redacao(_fabrica(), obter_config(), caso_id, tipos)


def auditoria(caso_id: int) -> None:
    from app.servicos.producao import executar_auditoria

    executar_auditoria(_fabrica(), obter_config(), caso_id)
