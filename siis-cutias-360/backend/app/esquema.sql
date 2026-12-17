-- SIIS Cutias 360 – modelo único da saúde (MVP em SQLite)
-- Prefixos: bronze_ (cópia fiel da origem), prata_ (limpo), ouro_ (indicadores), governanca_

-- BRONZE: toda carga guarda a origem (regra 5 – rastreabilidade)
CREATE TABLE IF NOT EXISTS bronze_carga (
  id INTEGER PRIMARY KEY, fonte TEXT, arquivo_origem TEXT, data_extracao TEXT,
  hash_linha TEXT UNIQUE, conteudo TEXT);

-- PRATA: território, rede e pessoas
CREATE TABLE IF NOT EXISTS prata_unidade (id INTEGER PRIMARY KEY, cnes TEXT, nome TEXT, tipo TEXT, localidade TEXT, lat REAL, lon REAL);
CREATE TABLE IF NOT EXISTS prata_equipe (id INTEGER PRIMARY KEY, ine TEXT, nome TEXT, tipo TEXT, perfil TEXT, unidade_id INTEGER REFERENCES prata_unidade(id));
CREATE TABLE IF NOT EXISTS prata_microarea (id INTEGER PRIMARY KEY, codigo TEXT, nome TEXT, localidade TEXT, equipe_id INTEGER REFERENCES prata_equipe(id), acs_nome TEXT, lat REAL, lon REAL, geojson TEXT);
CREATE TABLE IF NOT EXISTS prata_profissional (id INTEGER PRIMARY KEY, cns TEXT, nome TEXT, cbo TEXT, cbo_desc TEXT, equipe_id INTEGER, carga_horaria INTEGER, salario REAL);
CREATE TABLE IF NOT EXISTS prata_domicilio (id INTEGER PRIMARY KEY, microarea_id INTEGER, lat REAL, lon REAL, tipo TEXT);
CREATE TABLE IF NOT EXISTS prata_cidadao (
  id INTEGER PRIMARY KEY, cns TEXT, cpf_hash TEXT, nome TEXT, data_nasc TEXT, sexo TEXT, nome_mae TEXT,
  raca_cor TEXT, microarea_id INTEGER, equipe_id INTEGER, domicilio_id INTEGER, situacao_cadastro TEXT,
  ultima_atualizacao TEXT, fonte TEXT, data_extracao TEXT, hash_linha TEXT);
CREATE INDEX IF NOT EXISTS ix_cid_eq ON prata_cidadao(equipe_id);

-- PRATA: cuidado
CREATE TABLE IF NOT EXISTS prata_atendimento (id INTEGER PRIMARY KEY, cidadao_id INTEGER, data TEXT, equipe_id INTEGER, profissional_id INTEGER, tipo TEXT, ciap TEXT, pa_aferida INTEGER DEFAULT 0, hba1c INTEGER DEFAULT 0, fonte TEXT DEFAULT 'PEC');
CREATE INDEX IF NOT EXISTS ix_at_data ON prata_atendimento(data);
CREATE INDEX IF NOT EXISTS ix_at_cid ON prata_atendimento(cidadao_id);
CREATE TABLE IF NOT EXISTS prata_vacinacao (id INTEGER PRIMARY KEY, cidadao_id INTEGER, vacina TEXT, dose INTEGER, data TEXT, equipe_id INTEGER, microarea_id INTEGER);
CREATE TABLE IF NOT EXISTS prata_visita_domiciliar (id INTEGER PRIMARY KEY, domicilio_id INTEGER, microarea_id INTEGER, equipe_id INTEGER, data TEXT, motivo TEXT);
CREATE INDEX IF NOT EXISTS ix_vis_data ON prata_visita_domiciliar(data);
CREATE TABLE IF NOT EXISTS prata_condicao_cronica (id INTEGER PRIMARY KEY, cidadao_id INTEGER, condicao TEXT, data_diag TEXT);
CREATE TABLE IF NOT EXISTS prata_gestacao (id INTEGER PRIMARY KEY, cidadao_id INTEGER, equipe_id INTEGER, dum TEXT, dpp TEXT, situacao TEXT, exames_sifilis_hiv INTEGER, risco TEXT);

-- PRATA: vigilância
CREATE TABLE IF NOT EXISTS prata_malaria_notificacao (id INTEGER PRIMARY KEY, data_notif TEXT, cidadao_id INTEGER, localidade TEXT, microarea_id INTEGER, especie TEXT, lat REAL, lon REAL, fonte TEXT DEFAULT 'SIVEP-Malaria');
CREATE TABLE IF NOT EXISTS prata_notificacao (id INTEGER PRIMARY KEY, agravo TEXT, data TEXT, microarea_id INTEGER, cidadao_id INTEGER, fonte TEXT DEFAULT 'SINAN');
CREATE TABLE IF NOT EXISTS prata_obito (id INTEGER PRIMARY KEY, data TEXT, idade_anos REAL, causa_grupo TEXT, evitavel INTEGER, microarea_id INTEGER, fonte TEXT DEFAULT 'SIM');
CREATE TABLE IF NOT EXISTS prata_nascido_vivo (id INTEGER PRIMARY KEY, data TEXT, consultas_prenatal INTEGER, peso INTEGER, microarea_id INTEGER, fonte TEXT DEFAULT 'SINASC');

-- PRATA: rede e regulação
CREATE TABLE IF NOT EXISTS prata_regulacao_fila (id INTEGER PRIMARY KEY, cidadao_id INTEGER, especialidade TEXT, data_solicitacao TEXT, prioridade TEXT, situacao TEXT, data_agendamento TEXT, gestante INTEGER DEFAULT 0, fonte TEXT DEFAULT 'SISREG');

-- PRATA: farmácia e logística
CREATE TABLE IF NOT EXISTS prata_medicamento (id INTEGER PRIMARY KEY, codigo TEXT, nome TEXT, unidade TEXT, classe TEXT, estoque_minimo INTEGER, modalidade_compra TEXT);
CREATE TABLE IF NOT EXISTS prata_estoque_lote (id INTEGER PRIMARY KEY, medicamento_id INTEGER, lote TEXT, quantidade INTEGER, validade TEXT);
CREATE TABLE IF NOT EXISTS prata_estoque_movimento (id INTEGER PRIMARY KEY, medicamento_id INTEGER, data TEXT, tipo TEXT, quantidade INTEGER);

-- PRATA: recursos, pessoas, frota, contratos
CREATE TABLE IF NOT EXISTS prata_receita_despesa (id INTEGER PRIMARY KEY, competencia TEXT, tipo TEXT, categoria TEXT, bloco TEXT, valor REAL);
CREATE TABLE IF NOT EXISTS prata_repasse (id INTEGER PRIMARY KEY, competencia TEXT, programa TEXT, valor_esperado REAL, valor_recebido REAL);
CREATE TABLE IF NOT EXISTS prata_conta_fms (id INTEGER PRIMARY KEY, conta TEXT, bloco TEXT, saldo REAL, ultima_movimentacao TEXT);
CREATE TABLE IF NOT EXISTS prata_folha (id INTEGER PRIMARY KEY, profissional_id INTEGER, competencia TEXT, valor REAL, horas_extras REAL);
CREATE TABLE IF NOT EXISTS prata_frota_veiculo (id INTEGER PRIMARY KEY, placa TEXT, modelo TEXT, tipo TEXT);
CREATE TABLE IF NOT EXISTS prata_frota_abastecimento (id INTEGER PRIMARY KEY, veiculo_id INTEGER, data TEXT, litros REAL, valor REAL, km_percorrido REAL);
CREATE TABLE IF NOT EXISTS prata_fornecedor (id INTEGER PRIMARY KEY, cnpj TEXT, razao_social TEXT, uf TEXT, sancionado INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS prata_contrato (id INTEGER PRIMARY KEY, numero TEXT, tipo TEXT, fornecedor_id INTEGER, objeto TEXT, modalidade TEXT, inicio TEXT, fim TEXT, valor_total REAL, saldo REAL);
CREATE TABLE IF NOT EXISTS prata_compra_item (id INTEGER PRIMARY KEY, contrato_id INTEGER, fornecedor_id INTEGER, medicamento_id INTEGER, descricao TEXT, unidade TEXT, preco_unit REAL, quantidade INTEGER, data_pedido TEXT, data_prevista TEXT, data_entrega TEXT, quantidade_entregue INTEGER, ocorrencia TEXT);
CREATE TABLE IF NOT EXISTS ref_preco (id INTEGER PRIMARY KEY, descricao TEXT, unidade TEXT, mediana REAL, fonte TEXT, periodo TEXT);
CREATE TABLE IF NOT EXISTS prata_instrumento_planejamento (id INTEGER PRIMARY KEY, instrumento TEXT, codigo TEXT, descricao TEXT, area TEXT, indicador_codigo TEXT, meta REAL, resultado REAL, unidade TEXT, ano INTEGER, polaridade TEXT DEFAULT 'maior_melhor');

-- OURO: indicadores prontos
CREATE TABLE IF NOT EXISTS ouro_indicador (codigo TEXT, periodo TEXT, nivel TEXT, chave TEXT, numerador REAL, denominador REAL, valor REAL, calculado_em TEXT,
  PRIMARY KEY (codigo, periodo, nivel, chave));

-- GOVERNANÇA
CREATE TABLE IF NOT EXISTS governanca_usuario (id INTEGER PRIMARY KEY, login TEXT UNIQUE, nome TEXT, perfil TEXT, equipe_id INTEGER, senha_hash TEXT);
CREATE TABLE IF NOT EXISTS governanca_licenca (municipio TEXT, modulo TEXT, ativo INTEGER, inicio TEXT, fim TEXT, assinatura TEXT, PRIMARY KEY (municipio, modulo));
CREATE TABLE IF NOT EXISTS governanca_log_acesso (id INTEGER PRIMARY KEY, quando TEXT, usuario TEXT, perfil TEXT, recurso TEXT, motivo TEXT, nominal INTEGER);
CREATE TABLE IF NOT EXISTS governanca_log_ia (id INTEGER PRIMARY KEY, quando TEXT, usuario TEXT, provedor TEXT, finalidade TEXT, dados_enviados TEXT);
CREATE TABLE IF NOT EXISTS governanca_alerta (id INTEGER PRIMARY KEY, codigo TEXT, cruzamento TEXT, titulo TEXT, descricao TEXT, prioridade INTEGER, modulos TEXT, territorio TEXT, criado_em TEXT, situacao TEXT DEFAULT 'novo', dados TEXT);
CREATE TABLE IF NOT EXISTS governanca_recomendacao (id INTEGER PRIMARY KEY, alerta_id INTEGER, situacao TEXT, se_nada_for_feito TEXT, opcoes TEXT, recomendada INTEGER, fontes TEXT);
CREATE TABLE IF NOT EXISTS governanca_plano_acao (id INTEGER PRIMARY KEY, alerta_id INTEGER, titulo TEXT, acao TEXT, responsavel TEXT, prazo TEXT, situacao TEXT, indicador_codigo TEXT, valor_inicial REAL, valor_atual REAL, resultado TEXT, criado_em TEXT);
CREATE TABLE IF NOT EXISTS governanca_decisao (id INTEGER PRIMARY KEY, reuniao TEXT, data TEXT, texto TEXT, responsavel TEXT);
CREATE TABLE IF NOT EXISTS governanca_execucao_etl (id INTEGER PRIMARY KEY, fonte TEXT, inicio TEXT, fim TEXT, situacao TEXT, registros INTEGER, mensagem TEXT);
CREATE TABLE IF NOT EXISTS governanca_revisao_ligacao (id INTEGER PRIMARY KEY, cidadao_a INTEGER, cidadao_b INTEGER, similaridade REAL, motivo TEXT, situacao TEXT DEFAULT 'pendente');
CREATE TABLE IF NOT EXISTS governanca_meta (chave TEXT PRIMARY KEY, valor TEXT);
