"""Fecha as tabelas para a API de dados do Supabase.

O Supabase publica, por uma API REST, as tabelas do esquema `public` para os papéis `anon` e
`authenticated` — quem tiver a chave pública do projeto lê e grava em toda tabela que não
tenha segurança por linha (RLS); o papel `service_role` (chave secreta) passa por cima do RLS. O EQUILIBRA·IA não usa essa API: fala com o banco só pela
conexão direta, como dono das tabelas (o dono não é barrado pelo RLS). Então cada tabela do
sistema fica com o RLS ligado, sem nenhuma política, e sem permissão para esses três papéis
(é a receita da documentação do Supabase para tirar uma tabela da API).

Só age quando os papéis do Supabase existem; em outro PostgreSQL não faz nada. Pode rodar
quantas vezes for: `implantacao/iniciar.sh` roda a cada partida, depois das migrações, para
cobrir as tabelas que uma versão nova criar.
"""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.models import Base

def _papeis(db: Session) -> list[str]:
    """Papéis da API que existem neste banco; vazio se não for um banco do Supabase."""
    if db.get_bind().dialect.name != "postgresql":
        return []
    papeis = list(
        db.scalars(text("SELECT rolname FROM pg_roles WHERE rolname IN ('anon', 'authenticated', 'service_role') ORDER BY rolname"))
    )
    return papeis if "anon" in papeis or "authenticated" in papeis else []


def _tabelas() -> list[str]:
    return [t.name for t in Base.metadata.sorted_tables] + ["alembic_version"]


def tabelas_expostas(db: Session) -> list[str] | None:
    """Tabelas do sistema que a API do Supabase alcança. `None` se o banco não é do Supabase."""
    papeis = _papeis(db)
    if not papeis:
        return None
    com_permissao = " OR ".join(f"has_table_privilege('{p}', c.oid, 'SELECT, INSERT, UPDATE, DELETE')" for p in papeis)
    expostas = []
    for tabela in _tabelas():
        linha = db.execute(
            text(f"SELECT c.relrowsecurity, ({com_permissao}) AS permitida FROM pg_class c WHERE c.oid = to_regclass(:nome)"),
            {"nome": f'"{tabela}"'},
        ).first()
        if linha is not None and (not linha.relrowsecurity or linha.permitida):
            expostas.append(tabela)
    return expostas


def blindar(db: Session) -> str:
    """Liga o RLS e tira as permissões da API em cada tabela do sistema. Devolve o que fez."""
    papeis = _papeis(db)
    if not papeis:
        return "Banco sem a API de dados do Supabase: nada a fechar."
    lista = ", ".join(papeis)
    fechadas = 0
    for tabela in _tabelas():
        if db.scalar(text("SELECT to_regclass(:nome)"), {"nome": f'"{tabela}"'}) is None:
            continue
        db.execute(text(f'ALTER TABLE "{tabela}" ENABLE ROW LEVEL SECURITY'))
        db.execute(text(f'REVOKE ALL ON TABLE "{tabela}" FROM {lista}'))
        sequencia = db.scalar(text("SELECT pg_get_serial_sequence(:nome, 'id')"), {"nome": f'"{tabela}"'}) if tabela != "alembic_version" else None
        if sequencia:
            db.execute(text(f"REVOKE ALL ON SEQUENCE {sequencia} FROM {lista}"))
        fechadas += 1
    db.commit()
    return f"Supabase: {fechadas} tabelas fechadas para a API de dados (RLS ligado, sem permissão para {lista})."
