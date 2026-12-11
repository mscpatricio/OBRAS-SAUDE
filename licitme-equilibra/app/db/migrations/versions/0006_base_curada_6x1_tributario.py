"""base curada dos módulos 6x1 e tributário (Fase 6)

Revisão: 0006
Anterior: 0005

- `aliquotas_tributarias.conferido_por_id`: quem conferiu a alíquota na fonte.
- `faixas_jornada`: jornada máxima semanal e dias de trabalho por semana de cada período
  (regra 2.3 — o motor não traz nenhum desses números embutido).
- `parametros_legais`: parâmetros avulsos, um por chave (promulgação da norma da jornada,
  carência dos terceirizados, limite de horas extras, prazo de decisão do pedido tributário).

As tabelas nascem vazias: quem preenche é a equipe, com fonte e conferência.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

import app.db.tipos


revision = '0006'
down_revision = '0005'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('faixas_jornada',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('vigente_desde', sa.Date(), nullable=False),
    sa.Column('jornada_maxima_semanal', app.db.tipos.DecimalExato(precisao=6, escala=2), nullable=False),
    sa.Column('dias_trabalho_semana', app.db.tipos.DecimalExato(precisao=4, escala=2), nullable=False),
    sa.Column('fonte', sa.String(length=500), nullable=False),
    sa.Column('conferido_em', sa.Date(), nullable=True),
    sa.Column('conferido_por_id', sa.Integer(), nullable=True),
    sa.ForeignKeyConstraint(['conferido_por_id'], ['usuarios.id'], name=op.f('fk_faixas_jornada_conferido_por_id_usuarios')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_faixas_jornada')),
    sa.UniqueConstraint('vigente_desde', name=op.f('uq_faixas_jornada_vigente_desde'))
    )
    op.create_table('parametros_legais',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('chave', sa.Enum('promulgacao_jornada', 'carencia_terceirizados_meses', 'limite_horas_extras_semana', 'prazo_decisao_tributaria_dias', name='parametrolegal', native_enum=False, length=40), nullable=False),
    sa.Column('valor_numero', app.db.tipos.DecimalExato(precisao=12, escala=4), nullable=True),
    sa.Column('valor_data', sa.Date(), nullable=True),
    sa.Column('fonte', sa.String(length=500), nullable=False),
    sa.Column('conferido_em', sa.Date(), nullable=True),
    sa.Column('conferido_por_id', sa.Integer(), nullable=True),
    sa.ForeignKeyConstraint(['conferido_por_id'], ['usuarios.id'], name=op.f('fk_parametros_legais_conferido_por_id_usuarios')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_parametros_legais')),
    sa.UniqueConstraint('chave', name=op.f('uq_parametros_legais_chave'))
    )
    with op.batch_alter_table('aliquotas_tributarias', schema=None) as batch_op:
        batch_op.add_column(sa.Column('conferido_por_id', sa.Integer(), nullable=True))
        batch_op.create_foreign_key(batch_op.f('fk_aliquotas_tributarias_conferido_por_id_usuarios'), 'usuarios', ['conferido_por_id'], ['id'])


def downgrade() -> None:
    with op.batch_alter_table('aliquotas_tributarias', schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f('fk_aliquotas_tributarias_conferido_por_id_usuarios'), type_='foreignkey')
        batch_op.drop_column('conferido_por_id')

    op.drop_table('parametros_legais')
    op.drop_table('faixas_jornada')
