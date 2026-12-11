"""Ambiente do Alembic. A URL vem de DATABASE_URL, salvo se quem chama definir `sqlalchemy.url`."""

from __future__ import annotations

from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine

from app.config import obter_config
from app.db.models import Base
from app.db.session import criar_motor

config = context.config
if config.config_file_name is not None and config.attributes.get("configurar_log", True):
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata
URL = config.get_main_option("sqlalchemy.url") or obter_config().database_url


def _opcoes() -> dict:
    # render_as_batch: o SQLite não tem ALTER TABLE completo
    return {"target_metadata": target_metadata, "render_as_batch": True, "compare_type": True}


def migrar_offline() -> None:
    context.configure(url=URL, literal_binds=True, dialect_opts={"paramstyle": "named"}, **_opcoes())
    with context.begin_transaction():
        context.run_migrations()


def _motor():
    # No SQLite, alterar uma tabela é recriá-la; com as chaves estrangeiras ligadas (como a
    # aplicação usa), a recriação falharia nas tabelas referenciadas. Na migração elas ficam
    # desligadas e a integridade é conferida no fim.
    if URL.startswith("sqlite"):
        return create_engine(URL)
    return criar_motor(URL)


def migrar_online() -> None:
    motor = _motor()
    with motor.connect() as conexao:
        context.configure(connection=conexao, **_opcoes())
        with context.begin_transaction():
            context.run_migrations()
        if conexao.dialect.name == "sqlite":
            violacoes = conexao.exec_driver_sql("PRAGMA foreign_key_check").fetchall()
            if violacoes:
                raise RuntimeError(f"Migração deixou chaves estrangeiras órfãs: {violacoes[:5]}")
    motor.dispose()


if context.is_offline_mode():
    migrar_offline()
else:
    migrar_online()
