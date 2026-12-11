"""órgãos: cadastro único por CNPJ; contratos e impedimentos passam a apontar para ele

Revisão: 0002
Anterior: 0001

Os órgãos já digitados como texto (em contratos e impedimentos) viram registros de `orgaos`,
um por nome normalizado, **sem CNPJ**: o CNPJ dessas linhas fica pendente e é pedido na
primeira edição. Cadastros novos sempre exigem CNPJ.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "orgaos",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("nome", sa.String(length=200), nullable=False),
        sa.Column("nome_chave", sa.String(length=200), nullable=False),
        sa.Column("sigla", sa.String(length=30), nullable=True),
        sa.Column("cnpj", sa.String(length=14), nullable=True),
        sa.Column("criado_em", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_orgaos")),
        sa.UniqueConstraint("cnpj", name=op.f("uq_orgaos_cnpj")),
        sa.UniqueConstraint("nome_chave", name=op.f("uq_orgaos_nome_chave")),
    )
    op.execute(
        """
        INSERT INTO orgaos (nome, nome_chave, criado_em)
        SELECT MIN(orgao), orgao_chave, CURRENT_TIMESTAMP
        FROM (SELECT orgao, orgao_chave FROM contratos
              UNION ALL
              SELECT orgao, orgao_chave FROM impedimentos) AS nomes
        GROUP BY orgao_chave
        """
    )
    for tabela in ("contratos", "impedimentos"):
        with op.batch_alter_table(tabela) as lote:
            lote.add_column(sa.Column("orgao_id", sa.Integer(), nullable=True))
        op.execute(
            f"UPDATE {tabela} SET orgao_id = "
            f"(SELECT id FROM orgaos WHERE orgaos.nome_chave = {tabela}.orgao_chave)"
        )

    with op.batch_alter_table("contratos") as lote:
        lote.drop_constraint("uq_contratos_cliente_id", type_="unique")
        lote.drop_index("ix_contratos_orgao_chave")
        lote.drop_column("orgao")
        lote.drop_column("orgao_chave")
        lote.add_column(sa.Column("unidade", sa.String(length=200), nullable=True))
        lote.alter_column("orgao_id", existing_type=sa.Integer(), nullable=False)
        lote.create_foreign_key(op.f("fk_contratos_orgao_id_orgaos"), "orgaos", ["orgao_id"], ["id"])
        lote.create_index(op.f("ix_contratos_orgao_id"), ["orgao_id"])
        lote.create_unique_constraint("uq_contratos_cliente_id", ["cliente_id", "orgao_id", "numero"])

    with op.batch_alter_table("impedimentos") as lote:
        lote.drop_index("ix_impedimentos_orgao_chave")
        lote.drop_column("orgao")
        lote.drop_column("orgao_chave")
        lote.alter_column("orgao_id", existing_type=sa.Integer(), nullable=False)
        lote.create_foreign_key(op.f("fk_impedimentos_orgao_id_orgaos"), "orgaos", ["orgao_id"], ["id"])
        lote.create_index(op.f("ix_impedimentos_orgao_id"), ["orgao_id"])


def downgrade() -> None:
    for tabela in ("contratos", "impedimentos"):
        with op.batch_alter_table(tabela) as lote:
            lote.add_column(sa.Column("orgao", sa.String(length=200), nullable=True))
            lote.add_column(sa.Column("orgao_chave", sa.String(length=200), nullable=True))
        op.execute(
            f"UPDATE {tabela} SET "
            f"orgao = (SELECT nome FROM orgaos WHERE orgaos.id = {tabela}.orgao_id), "
            f"orgao_chave = (SELECT nome_chave FROM orgaos WHERE orgaos.id = {tabela}.orgao_id)"
        )

    with op.batch_alter_table("contratos") as lote:
        lote.drop_constraint("uq_contratos_cliente_id", type_="unique")
        lote.drop_constraint(op.f("fk_contratos_orgao_id_orgaos"), type_="foreignkey")
        lote.drop_index(op.f("ix_contratos_orgao_id"))
        lote.drop_column("orgao_id")
        lote.drop_column("unidade")
        lote.alter_column("orgao", existing_type=sa.String(length=200), nullable=False)
        lote.alter_column("orgao_chave", existing_type=sa.String(length=200), nullable=False)
        lote.create_index("ix_contratos_orgao_chave", ["orgao_chave"])
        lote.create_unique_constraint("uq_contratos_cliente_id", ["cliente_id", "orgao_chave", "numero"])

    with op.batch_alter_table("impedimentos") as lote:
        lote.drop_constraint(op.f("fk_impedimentos_orgao_id_orgaos"), type_="foreignkey")
        lote.drop_index(op.f("ix_impedimentos_orgao_id"))
        lote.drop_column("orgao_id")
        lote.alter_column("orgao", existing_type=sa.String(length=200), nullable=False)
        lote.alter_column("orgao_chave", existing_type=sa.String(length=200), nullable=False)
        lote.create_index("ix_impedimentos_orgao_chave", ["orgao_chave"])

    op.drop_table("orgaos")
