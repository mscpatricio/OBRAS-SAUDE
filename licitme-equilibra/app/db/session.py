"""Criação do motor e da fábrica de sessões."""

from __future__ import annotations

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker


def criar_motor(database_url: str) -> Engine:
    if database_url.startswith("sqlite"):
        motor = create_engine(database_url, connect_args={"check_same_thread": False})

        @event.listens_for(motor, "connect")
        def _ligar_chaves_estrangeiras(conexao, _):
            conexao.execute("PRAGMA foreign_keys=ON")

        return motor
    return create_engine(database_url, pool_pre_ping=True)


def criar_fabrica(motor: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=motor, expire_on_commit=False)
