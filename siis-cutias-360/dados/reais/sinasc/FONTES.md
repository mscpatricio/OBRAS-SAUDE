# SINASC – Nascidos vivos, residentes em Cutias (AP)

- **Fonte:** MS/SVSA/CGIAE – Sistema de Informações sobre Nascidos Vivos (SINASC), via DATASUS TabNet.
- **Formulário (GET):** https://tabnet.datasus.gov.br/cgi/deftohtm.exe?sinasc/cnv/nvap.def
- **Consulta (POST):** https://tabnet.datasus.gov.br/cgi/tabcgi.exe?sinasc/cnv/nvap.def
- **Parâmetros comuns:** `Linha=Ano_do_nascimento`, `Incremento=Nascim_p/resid.mãe` (município de **residência** da mãe), `SMunicípio=6` (= "160021 CUTIAS"), `Arquivos=nvap15.dbf … nvap26.dbf` (2015–2026), demais filtros `TODAS_AS_CATEGORIAS__`, `formato=prn`, `mostre=Mostra`. A `Coluna` muda em cada tabela (ver abaixo). Cada `raw_*.params.txt` traz o corpo POST exato (URL-encoded em latin-1).
- **Data de extração:** 2026-12-17.

| Arquivo limpo | Coluna TabNet | Bruto |
|---|---|---|
| nascidos_vivos_total_ano.csv | (Total da tabela de consultas) | raw_nv_ano_consprenat.* |
| nascidos_vivos_por_consultas_prenatal.csv | Consult_pré-natal | raw_nv_ano_consprenat.* |
| nascidos_vivos_por_adequacao_prenatal.csv | Adeq_quant_pré-natal* (Kotelchuck) | raw_nv_ano_adeqprenatal_kotelchuck.* |
| nascidos_vivos_por_peso_ao_nascer.csv | Peso_ao_nascer (baixo peso = soma das faixas < 2500 g) | raw_nv_ano_peso.* |
| nascidos_vivos_por_idade_mae.csv | Idade_da_mãe (adolescentes = 10–14 + 15–19) | raw_nv_ano_idademae.* |
| nascidos_vivos_por_tipo_parto.csv | Tipo_de_parto | raw_nv_ano_tipoparto.* |
| nascidos_vivos_por_local_ocorrencia.csv | Local_ocorrência (hospital/domicílio/…) | raw_nv_ano_localocorrencia.* |
| nascidos_vivos_por_duracao_gestacao.csv | Duração_gestação | raw_nv_ano_duracaogestacao.* |
| nascidos_vivos_por_mes.csv | Mês_do_nascimento | raw_nv_ano_mes.* |

## Ressalvas
- Nota do TabNet: "Dados finais disponíveis até 2025 e extraídos em 12/11/2026. Dados de 2026 – 2ª prévia – data de extração 01/09/2026." **2026 é parcial/preliminar** (cerca de jan–ago).
- No TabNet "-" significa zero e foi convertido para 0. Categorias que não aparecem em nenhum ano (ex.: "Ignorado" em consultas) foram omitidas pelo próprio TabNet.
- O município de ocorrência (onde o parto aconteceu) não está disponível neste .def; só o tipo de local.
- Município pequeno: oscilações anuais são esperadas.
