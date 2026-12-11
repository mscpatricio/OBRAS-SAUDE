"""ingestão: termo de confidencialidade e encerramento do caso; documentos e campos extraídos

Revisão: 0003
Anterior: 0002

- `casos`: termo de confidencialidade do cliente (exigido antes do upload) e `encerrado_em`,
  que marca o início dos 12 meses até a exclusão dos documentos brutos. Casos que já estavam
  em status final recebem a data da última mudança de status (ou a de abertura).
- `documentos`: nome, formato, tamanho, situação, erro, texto lido (cifrado), quem enviou,
  mascaramento e exclusão LGPD. Um mesmo arquivo não entra duas vezes no mesmo caso.
- `campos_extraidos`: grupo, rótulo, formato, ordem, valor original da IA, conferência do
  trecho, marca de dado pessoal e data da validação.

As colunas obrigatórias novas têm valor padrão no banco só para acomodar linhas antigas.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('campos_extraidos', schema=None) as batch_op:
        batch_op.add_column(sa.Column('grupo', sa.String(length=160), nullable=False, server_default=''))
        batch_op.add_column(sa.Column('rotulo', sa.String(length=200), nullable=False, server_default=''))
        batch_op.add_column(sa.Column('tipo_dado', sa.Enum('texto', 'data', 'dinheiro', 'percentual', 'inteiro', 'decimal', name='tipodado', native_enum=False, length=40), nullable=False, server_default='texto'))
        batch_op.add_column(sa.Column('ordem', sa.Integer(), nullable=False, server_default='0'))
        batch_op.add_column(sa.Column('valor_original', sa.Text(), nullable=True))
        batch_op.add_column(sa.Column('trecho_conferido', sa.Boolean(), nullable=False, server_default=sa.false()))
        batch_op.add_column(sa.Column('pessoal', sa.Boolean(), nullable=False, server_default=sa.false()))
        batch_op.add_column(sa.Column('validado_em', sa.DateTime(timezone=True), nullable=True))

    with op.batch_alter_table('casos', schema=None) as batch_op:
        batch_op.add_column(sa.Column('termo_referencia', sa.String(length=200), nullable=True))
        batch_op.add_column(sa.Column('termo_assinado_em', sa.Date(), nullable=True))
        batch_op.add_column(sa.Column('termo_registrado_em', sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column('termo_registrado_por_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('encerrado_em', sa.DateTime(timezone=True), nullable=True))
        batch_op.create_index(batch_op.f('ix_casos_encerrado_em'), ['encerrado_em'], unique=False)
        batch_op.create_foreign_key(batch_op.f('fk_casos_termo_registrado_por_id_usuarios'), 'usuarios', ['termo_registrado_por_id'], ['id'])

    with op.batch_alter_table('documentos', schema=None) as batch_op:
        batch_op.add_column(sa.Column('tipo_confianca', sa.Float(), nullable=True))
        batch_op.add_column(sa.Column('nome_arquivo', sa.String(length=255), nullable=False, server_default='(sem nome)'))
        batch_op.add_column(sa.Column('formato', sa.String(length=10), nullable=False, server_default='pdf'))
        batch_op.add_column(sa.Column('tamanho_bytes', sa.Integer(), nullable=False, server_default='0'))
        batch_op.add_column(sa.Column('texto_cifrado', sa.LargeBinary(), nullable=True))
        batch_op.add_column(sa.Column('status', sa.Enum('na_fila', 'processando', 'aguardando_tipo', 'extraido', 'validado', 'sem_extracao', 'falhou', name='statusdocumento', native_enum=False, length=40), nullable=False, server_default='na_fila'))
        batch_op.add_column(sa.Column('erro', sa.Text(), nullable=True))
        batch_op.add_column(sa.Column('modelo_ia', sa.String(length=60), nullable=True))
        batch_op.add_column(sa.Column('enviado_por_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('processamento_iniciado_em', sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column('mascarado_em', sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column('excluido_em', sa.DateTime(timezone=True), nullable=True))
        batch_op.create_index(batch_op.f('ix_documentos_status'), ['status'], unique=False)
        batch_op.create_unique_constraint(batch_op.f('uq_documentos_caso_id'), ['caso_id', 'hash_sha256'])
        batch_op.create_foreign_key(batch_op.f('fk_documentos_enviado_por_id_usuarios'), 'usuarios', ['enviado_por_id'], ['id'])

    op.execute(
        """
        UPDATE casos SET encerrado_em = COALESCE(
            (SELECT MAX(criado_em) FROM eventos
             WHERE eventos.entidade = 'caso' AND eventos.entidade_id = casos.id
               AND eventos.acao = 'CASO_STATUS_ALTERADO'),
            casos.criado_em)
        WHERE status IN ('INDEFERIDO', 'EXITO_COBRADO')
        """
    )


def downgrade() -> None:
    with op.batch_alter_table('documentos', schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f('fk_documentos_enviado_por_id_usuarios'), type_='foreignkey')
        batch_op.drop_constraint(batch_op.f('uq_documentos_caso_id'), type_='unique')
        batch_op.drop_index(batch_op.f('ix_documentos_status'))
        batch_op.drop_column('excluido_em')
        batch_op.drop_column('mascarado_em')
        batch_op.drop_column('processamento_iniciado_em')
        batch_op.drop_column('enviado_por_id')
        batch_op.drop_column('modelo_ia')
        batch_op.drop_column('erro')
        batch_op.drop_column('status')
        batch_op.drop_column('texto_cifrado')
        batch_op.drop_column('tamanho_bytes')
        batch_op.drop_column('formato')
        batch_op.drop_column('nome_arquivo')
        batch_op.drop_column('tipo_confianca')

    with op.batch_alter_table('casos', schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f('fk_casos_termo_registrado_por_id_usuarios'), type_='foreignkey')
        batch_op.drop_index(batch_op.f('ix_casos_encerrado_em'))
        batch_op.drop_column('encerrado_em')
        batch_op.drop_column('termo_registrado_por_id')
        batch_op.drop_column('termo_registrado_em')
        batch_op.drop_column('termo_assinado_em')
        batch_op.drop_column('termo_referencia')

    with op.batch_alter_table('campos_extraidos', schema=None) as batch_op:
        batch_op.drop_column('validado_em')
        batch_op.drop_column('pessoal')
        batch_op.drop_column('trecho_conferido')
        batch_op.drop_column('valor_original')
        batch_op.drop_column('ordem')
        batch_op.drop_column('tipo_dado')
        batch_op.drop_column('rotulo')
        batch_op.drop_column('grupo')

