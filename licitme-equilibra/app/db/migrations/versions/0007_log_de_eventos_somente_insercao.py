"""log de eventos somente inserção também no banco

Revisão: 0007
Anterior: 0006

Até aqui o log de eventos era imutável só pela aplicação (o ORM recusa alterar e excluir).
Esta migração põe a mesma regra no banco: gatilhos recusam UPDATE e DELETE na tabela
`eventos` (e TRUNCATE, no PostgreSQL), venha o comando de onde vier.

Não muda nenhuma coluna. Quem administra o banco ainda consegue desligar um gatilho — isso
é permissão de administrador, que fica fora do sistema; o usuário do banco usado pela
aplicação não deve ser superusuário.

Se uma migração futura precisar recriar a tabela `eventos` no SQLite (operação em lote do
Alembic), ela deve remover estes gatilhos antes e recriá-los depois.
"""

from __future__ import annotations

from alembic import op

revision = '0007'
down_revision = '0006'
branch_labels = None
depends_on = None

MENSAGEM = "O log de eventos é somente inserção: não pode ser alterado nem excluído."


def upgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        op.execute(
            f"""
            CREATE FUNCTION eventos_somente_insercao() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN
                RAISE EXCEPTION '{MENSAGEM}';
            END;
            $$
            """
        )
        op.execute(
            "CREATE TRIGGER eventos_sem_alteracao BEFORE UPDATE OR DELETE ON eventos "
            "FOR EACH ROW EXECUTE FUNCTION eventos_somente_insercao()"
        )
        op.execute(
            "CREATE TRIGGER eventos_sem_truncate BEFORE TRUNCATE ON eventos "
            "FOR EACH STATEMENT EXECUTE FUNCTION eventos_somente_insercao()"
        )
    else:  # SQLite (desenvolvimento)
        op.execute(f"CREATE TRIGGER eventos_sem_alteracao BEFORE UPDATE ON eventos BEGIN SELECT RAISE(ABORT, '{MENSAGEM}'); END")
        op.execute(f"CREATE TRIGGER eventos_sem_exclusao BEFORE DELETE ON eventos BEGIN SELECT RAISE(ABORT, '{MENSAGEM}'); END")


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        op.execute("DROP TRIGGER IF EXISTS eventos_sem_truncate ON eventos")
        op.execute("DROP TRIGGER IF EXISTS eventos_sem_alteracao ON eventos")
        op.execute("DROP FUNCTION IF EXISTS eventos_somente_insercao()")
    else:
        op.execute("DROP TRIGGER IF EXISTS eventos_sem_exclusao")
        op.execute("DROP TRIGGER IF EXISTS eventos_sem_alteracao")
