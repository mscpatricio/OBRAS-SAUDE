"""radar, comercial, acompanhamento, financeiro e gestão contínua (Fase 5)

Revisão: 0005
Anterior: 0004

- Radar: `orgaos.monitorado_pncp` e `pncp_sincronizado_ate`; `contratos_pncp` (cópia dos
  contratos publicados no PNCP pelos órgãos monitorados).
- Comercial: `prospects`, `premissas_estimativa` e `estimativas` (Raio-X).
- Acompanhamento: `casos.protocolado_em`, `protocolo_numero`, `decidido_em`, `retroativo_concedido`.
- Financeiro: `honorarios` (condições por caso); `cobrancas` passa a pertencer ao cliente
  (`cliente_id`, preenchido a partir do caso nas cobranças que já existirem), com caso
  opcional, `gestao_id`, `competencia` e `detalhes_json`.
- Gestão Contínua: `gestoes_continuas`, `relatorios_mensais`, `alertas`; `usuarios.whatsapp`.
- Base curada: `indices.conferido_por_id` e `ccts.conferido_por_id`.

A volta (downgrade) apaga as mensalidades: uma cobrança sem caso não cabe no modelo anterior.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

import app.db.tipos


revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('contratos_pncp',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('numero_controle', sa.String(length=80), nullable=False),
    sa.Column('orgao_cnpj', sa.String(length=14), nullable=False),
    sa.Column('orgao_nome', sa.String(length=300), nullable=False),
    sa.Column('esfera', sa.String(length=1), nullable=True),
    sa.Column('unidade_nome', sa.String(length=300), nullable=True),
    sa.Column('uf', sa.String(length=2), nullable=True),
    sa.Column('municipio', sa.String(length=120), nullable=True),
    sa.Column('fornecedor_ni', sa.String(length=20), nullable=False),
    sa.Column('fornecedor_nome', sa.String(length=300), nullable=True),
    sa.Column('tipo_pessoa', sa.String(length=2), nullable=True),
    sa.Column('numero', sa.String(length=80), nullable=True),
    sa.Column('ano', sa.Integer(), nullable=True),
    sa.Column('sequencial', sa.Integer(), nullable=True),
    sa.Column('processo', sa.String(length=120), nullable=True),
    sa.Column('objeto', sa.Text(), nullable=True),
    sa.Column('tipo_contrato', sa.String(length=80), nullable=True),
    sa.Column('categoria_processo', sa.String(length=120), nullable=True),
    sa.Column('valor_inicial', app.db.tipos.DecimalExato(precisao=18, escala=4), nullable=True),
    sa.Column('valor_global', app.db.tipos.DecimalExato(precisao=18, escala=4), nullable=True),
    sa.Column('valor_parcela', app.db.tipos.DecimalExato(precisao=18, escala=4), nullable=True),
    sa.Column('numero_parcelas', sa.Integer(), nullable=True),
    sa.Column('data_assinatura', sa.Date(), nullable=True),
    sa.Column('vigencia_inicio', sa.Date(), nullable=True),
    sa.Column('vigencia_fim', sa.Date(), nullable=True),
    sa.Column('publicado_em', sa.Date(), nullable=True),
    sa.Column('consultado_em', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_contratos_pncp')),
    sa.UniqueConstraint('numero_controle', name=op.f('uq_contratos_pncp_numero_controle'))
    )
    with op.batch_alter_table('contratos_pncp', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_contratos_pncp_fornecedor_ni'), ['fornecedor_ni'], unique=False)
        batch_op.create_index(batch_op.f('ix_contratos_pncp_orgao_cnpj'), ['orgao_cnpj'], unique=False)
        batch_op.create_index(batch_op.f('ix_contratos_pncp_vigencia_fim'), ['vigencia_fim'], unique=False)

    op.create_table('gestoes_continuas',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('cliente_id', sa.Integer(), nullable=False),
    sa.Column('analista_id', sa.Integer(), nullable=False),
    sa.Column('inicio', sa.Date(), nullable=False),
    sa.Column('fim', sa.Date(), nullable=True),
    sa.Column('valor_mensalidade', app.db.tipos.DecimalExato(precisao=16, escala=2), nullable=False),
    sa.Column('dia_vencimento', sa.Integer(), nullable=False),
    sa.Column('comercial_id', sa.Integer(), nullable=True),
    sa.Column('comissao_comercial_pct', app.db.tipos.DecimalExato(precisao=9, escala=6), nullable=False),
    sa.Column('criado_em', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['analista_id'], ['usuarios.id'], name=op.f('fk_gestoes_continuas_analista_id_usuarios')),
    sa.ForeignKeyConstraint(['cliente_id'], ['clientes.id'], name=op.f('fk_gestoes_continuas_cliente_id_clientes')),
    sa.ForeignKeyConstraint(['comercial_id'], ['usuarios.id'], name=op.f('fk_gestoes_continuas_comercial_id_usuarios')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_gestoes_continuas'))
    )
    with op.batch_alter_table('gestoes_continuas', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_gestoes_continuas_cliente_id'), ['cliente_id'], unique=False)

    op.create_table('premissas_estimativa',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('chave', sa.String(length=40), nullable=False),
    sa.Column('minimo', app.db.tipos.DecimalExato(precisao=12, escala=4), nullable=False),
    sa.Column('provavel', app.db.tipos.DecimalExato(precisao=12, escala=4), nullable=False),
    sa.Column('maximo', app.db.tipos.DecimalExato(precisao=12, escala=4), nullable=False),
    sa.Column('justificativa', sa.Text(), nullable=False),
    sa.Column('atualizado_por_id', sa.Integer(), nullable=True),
    sa.Column('atualizado_em', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['atualizado_por_id'], ['usuarios.id'], name=op.f('fk_premissas_estimativa_atualizado_por_id_usuarios')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_premissas_estimativa')),
    sa.UniqueConstraint('chave', name=op.f('uq_premissas_estimativa_chave'))
    )
    op.create_table('prospects',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('cnpj', sa.String(length=14), nullable=False),
    sa.Column('razao_social', sa.String(length=200), nullable=False),
    sa.Column('contato', sa.String(length=120), nullable=True),
    sa.Column('whatsapp', sa.String(length=30), nullable=True),
    sa.Column('email', sa.String(length=254), nullable=True),
    sa.Column('etapa', sa.Enum('prospectado', 'raio_x_enviado', 'proposta_enviada', 'fechado', 'perdido', name='etapafunil', native_enum=False, length=40), nullable=False),
    sa.Column('responsavel_id', sa.Integer(), nullable=True),
    sa.Column('observacoes', sa.Text(), nullable=True),
    sa.Column('raio_x_enviado_em', sa.Date(), nullable=True),
    sa.Column('proposta_enviada_em', sa.Date(), nullable=True),
    sa.Column('encerrado_em', sa.Date(), nullable=True),
    sa.Column('motivo_perda', sa.String(length=300), nullable=True),
    sa.Column('cliente_id', sa.Integer(), nullable=True),
    sa.Column('criado_em', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['cliente_id'], ['clientes.id'], name=op.f('fk_prospects_cliente_id_clientes')),
    sa.ForeignKeyConstraint(['responsavel_id'], ['usuarios.id'], name=op.f('fk_prospects_responsavel_id_usuarios')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_prospects')),
    sa.UniqueConstraint('cnpj', name=op.f('uq_prospects_cnpj'))
    )
    with op.batch_alter_table('prospects', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_prospects_etapa'), ['etapa'], unique=False)

    op.create_table('relatorios_mensais',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('cliente_id', sa.Integer(), nullable=False),
    sa.Column('competencia', sa.Date(), nullable=False),
    sa.Column('dados_json', sa.JSON(), nullable=False),
    sa.Column('gerado_por_id', sa.Integer(), nullable=True),
    sa.Column('criado_em', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['cliente_id'], ['clientes.id'], name=op.f('fk_relatorios_mensais_cliente_id_clientes')),
    sa.ForeignKeyConstraint(['gerado_por_id'], ['usuarios.id'], name=op.f('fk_relatorios_mensais_gerado_por_id_usuarios')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_relatorios_mensais')),
    sa.UniqueConstraint('cliente_id', 'competencia', name=op.f('uq_relatorios_mensais_cliente_id'))
    )
    with op.batch_alter_table('relatorios_mensais', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_relatorios_mensais_cliente_id'), ['cliente_id'], unique=False)

    op.create_table('estimativas',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('prospect_id', sa.Integer(), nullable=True),
    sa.Column('contrato_pncp_id', sa.Integer(), nullable=True),
    sa.Column('entrada_json', sa.JSON(), nullable=False),
    sa.Column('saida_json', sa.JSON(), nullable=False),
    sa.Column('versao_motor', sa.String(length=20), nullable=False),
    sa.Column('autor_id', sa.Integer(), nullable=True),
    sa.Column('criado_em', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['autor_id'], ['usuarios.id'], name=op.f('fk_estimativas_autor_id_usuarios')),
    sa.ForeignKeyConstraint(['contrato_pncp_id'], ['contratos_pncp.id'], name=op.f('fk_estimativas_contrato_pncp_id_contratos_pncp')),
    sa.ForeignKeyConstraint(['prospect_id'], ['prospects.id'], name=op.f('fk_estimativas_prospect_id_prospects')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_estimativas'))
    )
    with op.batch_alter_table('estimativas', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_estimativas_prospect_id'), ['prospect_id'], unique=False)

    op.create_table('alertas',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('chave', sa.String(length=120), nullable=False),
    sa.Column('tipo', sa.Enum('prazo', 'cct_nova', 'indice_novo', 'caso_nao_aberto', name='tipoalerta', native_enum=False, length=40), nullable=False),
    sa.Column('cliente_id', sa.Integer(), nullable=True),
    sa.Column('contrato_id', sa.Integer(), nullable=True),
    sa.Column('caso_id', sa.Integer(), nullable=True),
    sa.Column('destinatario_id', sa.Integer(), nullable=True),
    sa.Column('assunto', sa.String(length=200), nullable=False),
    sa.Column('mensagem', sa.Text(), nullable=False),
    sa.Column('status', sa.Enum('registrado', 'enviado', 'falhou', name='statusalerta', native_enum=False, length=40), nullable=False),
    sa.Column('canais', sa.String(length=60), nullable=True),
    sa.Column('erro', sa.Text(), nullable=True),
    sa.Column('criado_em', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['caso_id'], ['casos.id'], name=op.f('fk_alertas_caso_id_casos')),
    sa.ForeignKeyConstraint(['cliente_id'], ['clientes.id'], name=op.f('fk_alertas_cliente_id_clientes')),
    sa.ForeignKeyConstraint(['contrato_id'], ['contratos.id'], name=op.f('fk_alertas_contrato_id_contratos')),
    sa.ForeignKeyConstraint(['destinatario_id'], ['usuarios.id'], name=op.f('fk_alertas_destinatario_id_usuarios')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_alertas')),
    sa.UniqueConstraint('chave', name=op.f('uq_alertas_chave'))
    )
    with op.batch_alter_table('alertas', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_alertas_cliente_id'), ['cliente_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_alertas_criado_em'), ['criado_em'], unique=False)
        batch_op.create_index(batch_op.f('ix_alertas_destinatario_id'), ['destinatario_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_alertas_tipo'), ['tipo'], unique=False)

    op.create_table('honorarios',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('caso_id', sa.Integer(), nullable=False),
    sa.Column('valor_fixo', app.db.tipos.DecimalExato(precisao=16, escala=2), nullable=True),
    sa.Column('percentual_exito', app.db.tipos.DecimalExato(precisao=9, escala=6), nullable=False),
    sa.Column('parcelas_exito', sa.Integer(), nullable=False),
    sa.Column('comercial_id', sa.Integer(), nullable=True),
    sa.Column('comissao_comercial_pct', app.db.tipos.DecimalExato(precisao=9, escala=6), nullable=False),
    sa.Column('advogado_parceiro', sa.String(length=120), nullable=True),
    sa.Column('comissao_advogado_pct', app.db.tipos.DecimalExato(precisao=9, escala=6), nullable=False),
    sa.Column('atualizado_por_id', sa.Integer(), nullable=True),
    sa.Column('atualizado_em', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['atualizado_por_id'], ['usuarios.id'], name=op.f('fk_honorarios_atualizado_por_id_usuarios')),
    sa.ForeignKeyConstraint(['caso_id'], ['casos.id'], name=op.f('fk_honorarios_caso_id_casos')),
    sa.ForeignKeyConstraint(['comercial_id'], ['usuarios.id'], name=op.f('fk_honorarios_comercial_id_usuarios')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_honorarios')),
    sa.UniqueConstraint('caso_id', name=op.f('uq_honorarios_caso_id'))
    )
    with op.batch_alter_table('casos', schema=None) as batch_op:
        batch_op.add_column(sa.Column('protocolado_em', sa.Date(), nullable=True))
        batch_op.add_column(sa.Column('protocolo_numero', sa.String(length=80), nullable=True))
        batch_op.add_column(sa.Column('decidido_em', sa.Date(), nullable=True))
        batch_op.add_column(sa.Column('retroativo_concedido', app.db.tipos.DecimalExato(precisao=16, escala=2), nullable=True))

    with op.batch_alter_table('ccts', schema=None) as batch_op:
        batch_op.add_column(sa.Column('conferido_por_id', sa.Integer(), nullable=True))
        batch_op.create_foreign_key(batch_op.f('fk_ccts_conferido_por_id_usuarios'), 'usuarios', ['conferido_por_id'], ['id'])

    with op.batch_alter_table('cobrancas', schema=None) as batch_op:
        batch_op.add_column(sa.Column('cliente_id', sa.Integer(), nullable=True))
    op.execute("UPDATE cobrancas SET cliente_id = (SELECT casos.cliente_id FROM casos WHERE casos.id = cobrancas.caso_id)")

    with op.batch_alter_table('cobrancas', schema=None) as batch_op:
        batch_op.alter_column('cliente_id', existing_type=sa.INTEGER(), nullable=False)
        batch_op.add_column(sa.Column('gestao_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('competencia', sa.Date(), nullable=True))
        batch_op.add_column(sa.Column('detalhes_json', sa.JSON(), nullable=True))
        batch_op.alter_column('caso_id',
               existing_type=sa.INTEGER(),
               nullable=True)
        batch_op.create_index(batch_op.f('ix_cobrancas_cliente_id'), ['cliente_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_cobrancas_gestao_id'), ['gestao_id'], unique=False)
        batch_op.create_unique_constraint(batch_op.f('uq_cobrancas_gestao_id'), ['gestao_id', 'competencia'])
        batch_op.create_foreign_key(batch_op.f('fk_cobrancas_gestao_id_gestoes_continuas'), 'gestoes_continuas', ['gestao_id'], ['id'])
        batch_op.create_foreign_key(batch_op.f('fk_cobrancas_cliente_id_clientes'), 'clientes', ['cliente_id'], ['id'])

    with op.batch_alter_table('indices', schema=None) as batch_op:
        batch_op.add_column(sa.Column('conferido_por_id', sa.Integer(), nullable=True))
        batch_op.create_foreign_key(batch_op.f('fk_indices_conferido_por_id_usuarios'), 'usuarios', ['conferido_por_id'], ['id'])

    with op.batch_alter_table('orgaos', schema=None) as batch_op:
        batch_op.add_column(sa.Column('monitorado_pncp', sa.Boolean(), nullable=False, server_default=sa.false()))
        batch_op.add_column(sa.Column('pncp_sincronizado_ate', sa.Date(), nullable=True))

    with op.batch_alter_table('usuarios', schema=None) as batch_op:
        batch_op.add_column(sa.Column('whatsapp', sa.String(length=30), nullable=True))



def downgrade() -> None:
    with op.batch_alter_table('usuarios', schema=None) as batch_op:
        batch_op.drop_column('whatsapp')

    with op.batch_alter_table('orgaos', schema=None) as batch_op:
        batch_op.drop_column('pncp_sincronizado_ate')
        batch_op.drop_column('monitorado_pncp')

    with op.batch_alter_table('indices', schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f('fk_indices_conferido_por_id_usuarios'), type_='foreignkey')
        batch_op.drop_column('conferido_por_id')

    op.execute("DELETE FROM cobrancas WHERE caso_id IS NULL")
    with op.batch_alter_table('cobrancas', schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f('fk_cobrancas_cliente_id_clientes'), type_='foreignkey')
        batch_op.drop_constraint(batch_op.f('fk_cobrancas_gestao_id_gestoes_continuas'), type_='foreignkey')
        batch_op.drop_constraint(batch_op.f('uq_cobrancas_gestao_id'), type_='unique')
        batch_op.drop_index(batch_op.f('ix_cobrancas_gestao_id'))
        batch_op.drop_index(batch_op.f('ix_cobrancas_cliente_id'))
        batch_op.alter_column('caso_id',
               existing_type=sa.INTEGER(),
               nullable=False)
        batch_op.drop_column('detalhes_json')
        batch_op.drop_column('competencia')
        batch_op.drop_column('gestao_id')
        batch_op.drop_column('cliente_id')

    with op.batch_alter_table('ccts', schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f('fk_ccts_conferido_por_id_usuarios'), type_='foreignkey')
        batch_op.drop_column('conferido_por_id')

    with op.batch_alter_table('casos', schema=None) as batch_op:
        batch_op.drop_column('retroativo_concedido')
        batch_op.drop_column('decidido_em')
        batch_op.drop_column('protocolo_numero')
        batch_op.drop_column('protocolado_em')

    op.drop_table('honorarios')
    with op.batch_alter_table('alertas', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_alertas_tipo'))
        batch_op.drop_index(batch_op.f('ix_alertas_destinatario_id'))
        batch_op.drop_index(batch_op.f('ix_alertas_criado_em'))
        batch_op.drop_index(batch_op.f('ix_alertas_cliente_id'))

    op.drop_table('alertas')
    with op.batch_alter_table('estimativas', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_estimativas_prospect_id'))

    op.drop_table('estimativas')
    with op.batch_alter_table('relatorios_mensais', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_relatorios_mensais_cliente_id'))

    op.drop_table('relatorios_mensais')
    with op.batch_alter_table('prospects', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_prospects_etapa'))

    op.drop_table('prospects')
    op.drop_table('premissas_estimativa')
    with op.batch_alter_table('gestoes_continuas', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_gestoes_continuas_cliente_id'))

    op.drop_table('gestoes_continuas')
    with op.batch_alter_table('contratos_pncp', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_contratos_pncp_vigencia_fim'))
        batch_op.drop_index(batch_op.f('ix_contratos_pncp_orgao_cnpj'))
        batch_op.drop_index(batch_op.f('ix_contratos_pncp_fornecedor_ni'))

    op.drop_table('contratos_pncp')
