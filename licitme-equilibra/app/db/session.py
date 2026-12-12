"""Criação do motor e da fábrica de sessões."""

from __future__ import annotations

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.engine import URL, make_url
from sqlalchemy.orm import Session, sessionmaker


def pooler_por_transacao(database_url: str) -> bool:
    """Conexão por um "pooler" em modo transação (Supabase na porta 6543, PgBouncer): cada
    transação pode cair numa conexão diferente do servidor, então comandos preparados não servem."""
    url = make_url(database_url)
    return url.port == 6543 or "pgbouncer=true" in database_url.lower()


def conexao_postgres(database_url: str) -> tuple[URL, dict]:
    """A URL e os argumentos de conexão do psycopg para este banco."""
    url = make_url(database_url)
    argumentos: dict = {}
    if pooler_por_transacao(database_url):
        argumentos["prepare_threshold"] = None  # psycopg 3: nunca preparar comandos no servidor
        url = url.difference_update_query(["pgbouncer"])  # parâmetro de outros clientes; o psycopg não o conhece
    return url, argumentos


def criar_motor(database_url: str) -> Engine:
    if database_url.startswith("sqlite"):
        motor = create_engine(database_url, connect_args={"check_same_thread": False})

        @event.listens_for(motor, "connect")
        def _ligar_chaves_estrangeiras(conexao, _):
            conexao.execute("PRAGMA foreign_keys=ON")

        return motor
    url, argumentos = conexao_postgres(database_url)
    # Poucas conexões por processo (painel, agendador e rotinas somam): bancos hospedados
    # limitam o total. pool_recycle: o pooler derruba conexões paradas há muito tempo.
    return create_engine(url, pool_pre_ping=True, pool_size=4, max_overflow=4, pool_recycle=300, connect_args=argumentos)


def criar_fabrica(motor: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=motor, expire_on_commit=False)
