"""produção do dossiê: cálculo, textos, auditoria, aprovação e entrega (Fase 4)

Revisão: 0004
Anterior: 0003

- `casos`: chance estimada (informada pelo analista na aprovação) e o estado do trabalho de IA
  em segundo plano (`tarefa`, `tarefa_iniciada_em`, `tarefa_erro`).
- `calculos.autor_id` e `textos.autor_id`: quem calculou e quem escreveu cada versão
  (texto sem autor = escrito pela IA).
- `auditorias.referencia_json`: qual cálculo e quais versões de texto foram auditados.
- `entregas`: o pacote final cifrado, a aprovação que o liberou e a data de geração.
- `normas.conferido_por_id`: quem conferiu a norma na fonte oficial.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('auditorias', schema=None) as batch_op:
        batch_op.add_column(sa.Column('referencia_json', sa.JSON(), nullable=True))

    with op.batch_alter_table('calculos', schema=None) as batch_op:
        batch_op.add_column(sa.Column('autor_id', sa.Integer(), nullable=True))
        batch_op.create_foreign_key(batch_op.f('fk_calculos_autor_id_usuarios'), 'usuarios', ['autor_id'], ['id'])

    with op.batch_alter_table('casos', schema=None) as batch_op:
        batch_op.add_column(sa.Column('chance_estimada', sa.String(length=10), nullable=True))
        batch_op.add_column(sa.Column('tarefa', sa.String(length=20), nullable=True))
        batch_op.add_column(sa.Column('tarefa_iniciada_em', sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column('tarefa_erro', sa.Text(), nullable=True))

    with op.batch_alter_table('entregas', schema=None) as batch_op:
        batch_op.add_column(sa.Column('pacote_cifrado', sa.LargeBinary(), nullable=True))
        batch_op.add_column(sa.Column('aprovacao_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('criado_em', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')))
        batch_op.create_foreign_key(batch_op.f('fk_entregas_aprovacao_id_aprovacoes'), 'aprovacoes', ['aprovacao_id'], ['id'])

    with op.batch_alter_table('normas', schema=None) as batch_op:
        batch_op.add_column(sa.Column('conferido_por_id', sa.Integer(), nullable=True))
        batch_op.create_foreign_key(batch_op.f('fk_normas_conferido_por_id_usuarios'), 'usuarios', ['conferido_por_id'], ['id'])

    with op.batch_alter_table('textos', schema=None) as batch_op:
        batch_op.add_column(sa.Column('autor_id', sa.Integer(), nullable=True))
        batch_op.create_foreign_key(batch_op.f('fk_textos_autor_id_usuarios'), 'usuarios', ['autor_id'], ['id'])



def downgrade() -> None:
    with op.batch_alter_table('textos', schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f('fk_textos_autor_id_usuarios'), type_='foreignkey')
        batch_op.drop_column('autor_id')

    with op.batch_alter_table('normas', schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f('fk_normas_conferido_por_id_usuarios'), type_='foreignkey')
        batch_op.drop_column('conferido_por_id')

    with op.batch_alter_table('entregas', schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f('fk_entregas_aprovacao_id_aprovacoes'), type_='foreignkey')
        batch_op.drop_column('criado_em')
        batch_op.drop_column('aprovacao_id')
        batch_op.drop_column('pacote_cifrado')

    with op.batch_alter_table('casos', schema=None) as batch_op:
        batch_op.drop_column('tarefa_erro')
        batch_op.drop_column('tarefa_iniciada_em')
        batch_op.drop_column('tarefa')
        batch_op.drop_column('chance_estimada')

    with op.batch_alter_table('calculos', schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f('fk_calculos_autor_id_usuarios'), type_='foreignkey')
        batch_op.drop_column('autor_id')

    with op.batch_alter_table('auditorias', schema=None) as batch_op:
        batch_op.drop_column('referencia_json')

