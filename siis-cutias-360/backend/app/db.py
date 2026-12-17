"""Acesso ao banco. No MVP usamos SQLite (arquivo único, roda em qualquer notebook).
Em produção o mesmo modelo vai para PostgreSQL 16 + PostGIS (ver docs/decisoes.md).
Os 'schemas' bronze/prata/ouro/governanca viram prefixos de tabela."""
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from . import config

ESQUEMA = Path(__file__).with_name("esquema.sql")


def conectar(caminho=None) -> sqlite3.Connection:
    caminho = Path(caminho or config.DB_PATH)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(caminho, check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con


def criar_esquema(con):
    con.executescript(ESQUEMA.read_text(encoding="utf-8"))
    # bancos criados antes da coluna existir
    cols = {r[1] for r in con.execute("PRAGMA table_info(governanca_plano_acao)")}
    if "periodo_inicial" not in cols:
        con.execute("ALTER TABLE governanca_plano_acao ADD COLUMN periodo_inicial TEXT")
    con.commit()


@contextmanager
def sessao():
    con = conectar()
    try:
        yield con
    finally:
        con.close()


def linhas(con, sql, params=()):
    return [dict(r) for r in con.execute(sql, params).fetchall()]


def um(con, sql, params=()):
    r = con.execute(sql, params).fetchone()
    return dict(r) if r else None


def valor(con, sql, params=()):
    r = con.execute(sql, params).fetchone()
    return r[0] if r else None
