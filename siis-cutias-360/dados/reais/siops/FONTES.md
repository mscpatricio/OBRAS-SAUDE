# FONTES — SIOPS (aplicação em saúde), SICONFI e DigiSUS, Cutias (AP)

Data da extração: 2026-12-17. Dados públicos e agregados. Não foi usado login nem captcha.

## 1. SIOPS — Indicadores municipais (site legado público)
Página: http://siops.datasus.gov.br/consindicadores.php ("Indicadores municipais - simulação por fase de receita ou despesa")
GET: `consindicadores.php?S=225&UF=16&Municipio=160021;&TipoIndicador=1;&Ano={ANO}&Periodo={P}&processa=S`
- `TipoIndicador=1` = Receita Realizada / Despesa Liquidada
- `Periodo=2` = 6º bimestre (anual), `Periodo=20` = 5º bimestre
- Raw: `raw/siops_indicadores_{ANO}_per{P}.html`
- Tidy: `siops_indicadores_cutias.csv` (ano × período × indicador 1.1–3.2)

**Indicador 3.2 — % da receita própria aplicada em saúde (EC 29/LC 141, mínimo de 15%), 6º bimestre:**
2013: 21,19 · 2014: 26,91 · 2015: 17,64 · 2016: 21,04 · 2017: 24,31 · 2018: 23,80 · 2019: 15,98 · 2020: 15,43 · 2021: 15,12 · 2022: 15,75 · 2023: 16,14 · 2024: 15,78 · 2025: 23,30
2026, até o 5º bimestre: 15,61.

Despesa total com saúde por habitante (indicador 2.1, R$): 2013: 279,85 · 2014: 368,76 · 2015: 283,18 · 2016: 361,72 · 2017: 445,58. No 5º bimestre: 2018: 448,95 · 2021: 123,66 · 2022: 144,55 · 2023: 184,47 · 2024: 278,88 · 2025: 1.340,51 · 2026: 2.576,79.

**Ressalvas importantes:**
- De 2018 a 2025, no 6º bimestre, a página legada só calcula o indicador 3.2. Os indicadores 1.1 a 3.1 aparecem como 0,00, e **esses zeros são um artefato do sistema legado (mudança de leiaute do RREO), não valores reais**. Eles foram mantidos no CSV com essa observação.
- No 5º bimestre os indicadores aparecem, mas são **acumulados até outubro**, não anuais. Alguns valores são implausíveis: 100% de despesa com pessoal em 2021–2024, e a despesa por habitante oscila muito (2025 e 2026 muito acima dos anos anteriores). Use com cautela.
- 2019 e 2020, 5º bimestre: "Não houve transmissão de dados do(s) Município(s) selecionado(s)".
- Na página "Cálculo do Percentual de Recursos Próprios" o valor de 2019 é 15,97% (veja o item 2); o indicador traz 15,98%.

## 2. SIOPS — Demonstrativo LC 141/2012 (percentual aplicado)
Página: http://siops.datasus.gov.br/rel_perc_LC141.php?e=2, com dados carregados de
`http://siops.datasus.gov.br/carregarDadosLC141.php?valor=160021&ano={ANO}&periodo=2&g=0`
- Raw: `raw/lc141_{2013..2019}_6bim.html`
- Tidy: `siops_lc141_demonstrativo_cutias_2013_2019.csv`
- Em 2018–2019 foram extraídos a receita base (IV), as transferências SUS da União, a despesa total com saúde, a despesa com recursos próprios, o % aplicado e o mínimo de 15%. Exemplo de 2019: base de R$ 5.593.340,26; despesa própria de R$ 893.575,10, que dá **15,97%**; mínimo de R$ 839.001,03.
- **Falhou para 2020 em diante:** o servidor devolve um HTML que não termina (mais de 2 GB, linhas de tabela vazias repetidas). O download foi interrompido e o arquivo descartado. O % de 2020 em diante vem do item 1 (indicador 3.2).

## 3. SICONFI (Tesouro Nacional) — RREO Anexo 02, função Saúde (complementar)
API pública: `https://apidatalake.tesouro.gov.br/ords/siconfi/tt/rreo?an_exercicio={ANO}&nr_periodo={BIM}&co_tipo_demonstrativo=RREO&no_anexo=RREO-Anexo%2002&id_ente=1600212`
e `.../tt/extrato_entregas?id_ente=1600212&an_referencia={ANO}`
- Raw: `raw/siconfi/rreo02_*.json` e `raw/siconfi/extrato_*.json`
- Tidy: `siconfi_rreo_anexo02_funcao_saude_cutias.csv` (dotação atualizada, empenhado e liquidado da função Saúde e das subfunções)
- Despesa liquidada na função Saúde: 2025 (6º bim) = R$ 7.569.111,72, sendo R$ 6.564.815,98 em Atenção Básica. 2026 (até o 5º bim) = R$ 12.170.156,93, sendo R$ 10.937.150,59 em Atenção Básica.
- Ressalvas: o município não entregou o RREO de 2021 e 2023 ao SICONFI, e em 2024 entregou só o 1º bimestre. Em 2020 e 2022 a linha "Saúde" tem apenas a dotação. O **Anexo 12 (saúde/LC 141) não existe** no SICONFI para Cutias (a consulta devolve 0 linhas).

## 4. DigiSUS Gestor — Módulo Planejamento (consulta pública)
`https://digisusgmp.saude.gov.br/v1.5/transparencia/extracao/csv?uf=16` (CSV aberto, mesmo link do botão "Download CSV" do painel público do AP)
- Raw: `raw/digisus/digisus_extracao_uf16_2026-12-17.csv` (todos os municípios do AP)
- Tidy: `digisus_instrumentos_planejamento_cutias.csv` (situação de PMS, PAS, RDQA e RAG por exercício)
- Situação atual: PMS 2026–2029 Aprovado · PAS 2026 Aprovada · RDQAs de 2026 Não Iniciados · RAG 2025 **Não Aprovado** · RDQAs e RAG de 2024 **Não Iniciados** · PAS 2019–2021 Não Aprovadas e a maior parte dos RDQAs de 2019–2021 Não Iniciados.

## O que não foi possível
- Novo portal do SIOPS (https://siops.saude.gov.br): os relatórios exigem login (gov.br/SCPA, rota com `canActivate`). Não foi acessado.
- TabNet do SIOPS (`siops-asp.datasus.gov.br`): HTTP 502 / timeout.
- OpenDataSUS (`opendatasus.saude.gov.br`, que redireciona para `dadosabertos.saude.gov.br`): o handshake TLS não completa por este proxy (timeout). Não foi possível buscar o conjunto aberto do SIOPS.
