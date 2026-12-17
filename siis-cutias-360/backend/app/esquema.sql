-- SIIS Cutias 360 – banco operacional do MVP (SQLite).
-- Dados reais e públicos NÃO ficam aqui: são lidos de dados/reais/ (somente leitura).
-- Tabelas demo_* = dados FICTÍCIOS de demonstração (regra 12), nunca misturados aos reais.
-- Em produção, demo_* é substituído pelas tabelas prata_* alimentadas pelo conector do PEC.

CREATE TABLE IF NOT EXISTS demo_microarea (id INTEGER PRIMARY KEY, codigo TEXT, nome TEXT, equipe_ine TEXT, equipe_nome TEXT, acs TEXT, lat REAL, lon REAL);
CREATE TABLE IF NOT EXISTS demo_cidadao (
  id INTEGER PRIMARY KEY, cns TEXT, cpf_hash TEXT, nome TEXT, data_nasc TEXT, sexo TEXT, nome_mae TEXT,
  microarea_id INTEGER, equipe_ine TEXT, ultima_atualizacao TEXT,
  fonte TEXT DEFAULT 'SINTETICO', data_extracao TEXT, hash_linha TEXT);
CREATE TABLE IF NOT EXISTS demo_gestante (id INTEGER PRIMARY KEY, cidadao_id INTEGER, dum TEXT, consultas INTEGER, primeira_consulta_sem INTEGER, ultima_consulta TEXT, exames_sifilis_hiv INTEGER, odonto INTEGER, alto_risco INTEGER, us_obstetrica_fila_dias INTEGER);
CREATE TABLE IF NOT EXISTS demo_vacina_crianca (id INTEGER PRIMARY KEY, cidadao_id INTEGER, vacina TEXT, dose TEXT, data_prevista TEXT, data_aplicada TEXT);
CREATE TABLE IF NOT EXISTS demo_cronico (id INTEGER PRIMARY KEY, cidadao_id INTEGER, condicao TEXT, ultima_consulta TEXT, ultima_pa TEXT, ultima_hba1c TEXT, pa_controlada INTEGER, fumante INTEGER, idade INTEGER);
CREATE TABLE IF NOT EXISTS demo_estoque (id INTEGER PRIMARY KEY, item TEXT, unidade TEXT, saldo INTEGER, estoque_minimo INTEGER, validade_lote_proximo TEXT, qtd_lote_proximo INTEGER, consumo_mensal TEXT, origem TEXT, preco_ref_mediana REAL);

CREATE TABLE IF NOT EXISTS governanca_usuario (id INTEGER PRIMARY KEY, login TEXT UNIQUE, nome TEXT, perfil TEXT, equipe_ine TEXT, senha_hash TEXT);
CREATE TABLE IF NOT EXISTS governanca_licenca (municipio TEXT, modulo TEXT, ativo INTEGER, inicio TEXT, fim TEXT, assinatura TEXT, PRIMARY KEY (municipio, modulo));
CREATE TABLE IF NOT EXISTS governanca_log_acesso (id INTEGER PRIMARY KEY, quando TEXT, usuario TEXT, perfil TEXT, recurso TEXT, motivo TEXT, nominal INTEGER);
CREATE TABLE IF NOT EXISTS governanca_log_ia (id INTEGER PRIMARY KEY, quando TEXT, usuario TEXT, provedor TEXT, finalidade TEXT, dados_enviados TEXT);
CREATE TABLE IF NOT EXISTS governanca_plano_acao (id INTEGER PRIMARY KEY, alerta_codigo TEXT, titulo TEXT, acao TEXT, responsavel TEXT, prazo TEXT, situacao TEXT, indicador_codigo TEXT, valor_inicial REAL, resultado TEXT, criado_em TEXT, periodo_inicial TEXT);
CREATE TABLE IF NOT EXISTS governanca_decisao (id INTEGER PRIMARY KEY, data TEXT, texto TEXT, responsavel TEXT);
CREATE TABLE IF NOT EXISTS governanca_revisao_ligacao (id INTEGER PRIMARY KEY, cidadao_a INTEGER, cidadao_b INTEGER, similaridade REAL, motivo TEXT, situacao TEXT DEFAULT 'pendente');
CREATE TABLE IF NOT EXISTS governanca_execucao_etl (id INTEGER PRIMARY KEY, fonte TEXT, inicio TEXT, fim TEXT, situacao TEXT, registros INTEGER, mensagem TEXT);
-- M5 Custos, Frota e TFD (FICTÍCIO – demonstração)
CREATE TABLE IF NOT EXISTS demo_frota_veiculo (id INTEGER PRIMARY KEY, identificacao TEXT, tipo TEXT, uso TEXT, combustivel TEXT, medida TEXT);
CREATE TABLE IF NOT EXISTS demo_frota_mes (veiculo_id INTEGER, competencia TEXT, litros REAL, uso REAL, PRIMARY KEY (veiculo_id, competencia));
CREATE TABLE IF NOT EXISTS demo_tfd_mes (competencia TEXT, destino TEXT, especialidade TEXT, viagens INTEGER, PRIMARY KEY (competencia, destino, especialidade));
