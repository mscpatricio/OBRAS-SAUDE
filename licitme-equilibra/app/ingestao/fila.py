"""Fila de processamento dos documentos.

- `FILA_MODO=local` (desenvolvimento e testes): o documento é processado no próprio
  servidor, logo depois da resposta ao navegador.
- `FILA_MODO=rq` (produção): o documento entra na fila do Redis e é processado pelo worker:
      rq worker equilibra --url $REDIS_URL
"""

from __future__ import annotations

import logging

from sqlalchemy.orm import Session, sessionmaker

from app.config import Config
from app.db.models import Documento
from app.dominio.enums import StatusDocumento
from app.ia.cliente import ClienteIA, criar_cliente
from app.ingestao import pipeline
from app.servicos import eventos
from app.servicos.cofre import Cofre, ErroDeCofre

NOME_DA_FILA = "equilibra"
TEMPO_LIMITE_SEGUNDOS = 1800

registro = logging.getLogger(__name__)


class ErroDeFila(Exception):
    pass


def executar(fabrica: sessionmaker[Session], config: Config, documento_id: int, ia: ClienteIA | None = None) -> None:
    """Processa um documento com sessão própria. Nunca levanta exceção: falha vira status."""
    with fabrica() as db:
        try:
            cofre = Cofre.da_config(config)
            ia = ia or criar_cliente(config)
        except (ErroDeCofre, RuntimeError) as erro:
            doc = db.get(Documento, documento_id)
            if doc is not None and doc.status is StatusDocumento.NA_FILA:
                doc.status = StatusDocumento.FALHOU
                doc.erro = str(erro)
                eventos.registrar(
                    db, "DOCUMENTO_FALHOU", entidade="documento", entidade_id=doc.id, detalhes={"erro": str(erro)}
                )
                db.commit()
            return
        pipeline.processar(db, documento_id, cofre=cofre, ia=ia, config=config)


def enfileirar(estado, documento_id: int, tarefas) -> None:
    """Agenda o processamento. `estado` é `app.state`; `tarefas`, o BackgroundTasks da requisição."""
    config: Config = estado.config
    if config.fila_modo.lower() == "rq":
        try:
            from redis import Redis
            from rq import Queue

            Queue(NOME_DA_FILA, connection=Redis.from_url(config.redis_url)).enqueue(
                "app.ingestao.tarefas.processar_documento", documento_id, job_timeout=TEMPO_LIMITE_SEGUNDOS
            )
        except Exception as erro:  # Redis fora do ar, URL errada...
            registro.exception("Não foi possível enfileirar o documento %s", documento_id)
            raise ErroDeFila("A fila de processamento (Redis) está indisponível.") from erro
        return
    tarefas.add_task(executar, estado.fabrica, config, documento_id, getattr(estado, "cliente_ia", None))


def enfileirar_producao(estado, tarefa: str, caso_id: int, tarefas, *argumentos) -> None:
    """Agenda uma tarefa da produção do dossiê: "redacao" ou "auditoria" (Fase 4)."""
    from app.servicos import producao

    config: Config = estado.config
    if config.fila_modo.lower() == "rq":
        try:
            from redis import Redis
            from rq import Queue

            Queue(NOME_DA_FILA, connection=Redis.from_url(config.redis_url)).enqueue(
                f"app.ingestao.tarefas.{tarefa}", caso_id, *argumentos, job_timeout=TEMPO_LIMITE_SEGUNDOS
            )
        except Exception as erro:  # Redis fora do ar, URL errada...
            registro.exception("Não foi possível enfileirar a %s do caso %s", tarefa, caso_id)
            raise ErroDeFila("A fila de processamento (Redis) está indisponível.") from erro
        return
    executar_tarefa = {"redacao": producao.executar_redacao, "auditoria": producao.executar_auditoria}[tarefa]
    tarefas.add_task(executar_tarefa, estado.fabrica, config, caso_id, *argumentos, ia=getattr(estado, "cliente_ia", None))
