# FONTES — Atenção Primária (SISAB e e-Gestor/Relatórios Públicos da APS), Cutias (AP)

Data da extração: 2026-12-17. Município: Cutias, AP. IBGE 1600212 (código de 6 dígitos 160021).
Todos os dados são públicos e agregados (por município ou por equipe/INE). Não foi usado login nem captcha.
Os formulários JSF do SISAB foram reproduzidos com o mesmo POST que o navegador envia (ViewState de uma sessão anônima).

---
## 1. e-Gestor AB → "Relatórios Públicos da APS"
`https://egestorab.saude.gov.br` redireciona para `egestoraps.saude.gov.br`. Os relatórios públicos ficam em
https://relatorioaps.saude.gov.br, um front-end Angular. A API pública e sem autenticação é `https://relatorioaps-prd.saude.gov.br`.

| Endpoint (GET) | Raw | Tidy |
|---|---|---|
| `/cobertura/aps?unidadeGeografica=MUNICIPIO&coUf=16&coMunicipio=160021&nuCompInicio=202001&nuCompFim=202612` | `raw/egestor/cobertura_aps.json` | `egestor_cobertura_aps_cutias.csv` (01/2021–09/2026, metodologia nova) |
| `/cobertura/ab?...&nuCompInicio=200701&nuCompFim=202612` | `raw/egestor/cobertura_ab.json` | `egestor_cobertura_ab_cutias.csv` (2007–12/2020, metodologia antiga AB/ESF) |
| `/cobertura/acs?...` | `raw/egestor/cobertura_acs.json` | `egestor_cobertura_acs_cutias.csv` (2007–09/2026) |
| `/cobertura/sb/v1?...` | `raw/egestor/cobertura_sb_v1.json` | `egestor_cobertura_sb_v1_cutias.csv` (saúde bucal, metodologia antiga, até 12/2024) |
| `/cobertura/sb/v2?...` | `raw/egestor/cobertura_sb_v2.json` | `egestor_cobertura_sb_v2_cutias.csv` (saúde bucal, 2023–09/2026) |
| `/cobertura/pns?...` | `raw/egestor/cobertura_pns.json` | `egestor_cobertura_pns_cutias.csv` (cobertura pelo cadastro pago/PNS, 12/2020–08/2021) |
| `/financiamento/pagamento?unidadeGeografica=MUNICIPIO&coUf=16&coMunicipio=160021&nuParcelaInicio={ANO}01&nuParcelaFim={ANO}12&tipoRelatorio=COMPLETO` (2024, 2025, 2026) | `raw/egestor/pag_{ANO}.json` | `egestor_financiamento_aps_por_plano_orcamentario_cutias.csv` (por parcela × plano orçamentário: integral, ajuste, desconto, efetivo repasse) e `egestor_financiamento_aps_detalhe_componentes_cutias.csv` (por parcela: classificação de vínculo e qualidade da eSF/eAP, quantidade de equipes credenciadas/homologadas/pagas, valores fixo/vínculo/qualidade, ACS, eSB, per capita etc.; só ficaram as colunas com algum valor diferente de zero) |
| `/financiamento/homologacao/equipes?coUf=16&coMunicipio=160021` | `raw/egestor/homolog_equipes.json` | `egestor_equipes_homologadas_cutias.csv` |
| `/financiamento/homologacao/estabelecimentos?...` | `raw/egestor/homolog_estab.json` (lista vazia) | — |

Destaques:
- Cobertura APS em 09/2026: **148,21%**. São 2 eSF, com capacidade de 7.000 pessoas, para uma população de 4.723 (DOU 2025). A cobertura de ACS é 100% (19 ACS) e a de saúde bucal é 100% (2 eSB 40h).
- Equipes homologadas: 2 eSF (INE 0000033774 e 0000033782, Portaria SAPS 49/2019) e 2 eSB 40h (INE 0002141825 e 0002145456, Portaria SAPS 1/2021).
- Novo cofinanciamento (Portaria GM/MS 3.493/2024), parcelas de 05/2024 a 12/2026: a classificação de **vínculo e de qualidade da eSF/eAP é "BOM"** em todas as parcelas. Desde 08/2024 o valor mensal por equipe é: fixo R$ 32.000, vínculo R$ 12.000 (R$ 16.000 a partir de 11/2026) e qualidade R$ 12.000, para o total das 2 eSF.
- Soma do "vlEfetivoRepasse" do relatório de pagamento APS: 2024 = R$ 1.098.470,06 (as parcelas 01–04/2024 aparecem zeradas neste relatório); 2025 = R$ 1.645.313,44; 2026 (até a parcela 12/2026) = R$ 1.678.307,17.

Ressalvas: o relatório de pagamento traz apenas os componentes do financiamento federal da APS. Os totais não coincidem com o grupo "Atenção Primária" do FNS, que inclui também investimento, emendas, piso de enfermagem e outras ações. Os relatórios de pagamento anteriores a 2024 (Previne Brasil) aparecem no site como "relatórios anteriores" e não foram extraídos.

---
## 2. SISAB — Painel de indicadores Previne Brasil (por município)
Página: https://sisab.saude.gov.br/paginas/acessoRestrito/relatorio/federal/indicadores/indicadorPainel.xhtml
O caminho contém "acessoRestrito", mas a página é pública e abre sem login.
POST com: `selectLinha=ibge`, `estadoMunicipio=16`, `municipios=160021`, `coIndicador={10..70}`, `quadrimestre=` (todos), `visaoEquipe=` (todas as equipes), e o botão de exportação CSV (`j_idt87`).
- Raw: `raw/sisab_indicadores/ind_{10,20,30,40,50,60,70}.csv`, em ISO-8859-1 e com separador `;`
- Tidy: `sisab_indicadores_previne_cutias.csv` (indicador × quadrimestre, de 2022-Q1 a 2025-Q1)
- ISF (Indicador Sintético Final, `coIndicador=-1`, `visaoEquipe=|HM|NC|`, um quadrimestre por vez): `raw/sisab_indicadores/isf_{AAAAMM}.csv`. Tidy em `sisab_isf_previne_cutias.csv`, com resultado, meta, nota, peso, ISF e % do recurso. **Só há ISF de 2022-Q1 a 2023-Q3.** De 2024-Q1 em diante o CSV vem vazio.

Valores (%) — ordem: 22Q1, 22Q2, 22Q3, 23Q1, 23Q2, 23Q3, 24Q1, 24Q2, 24Q3, 25Q1
- Pré-natal ≥6 consultas (1ª até a 12ª semana): 10, 5, 11, 11, 40, 33, 49, 47, 22, 26
- Gestantes com exame de sífilis e HIV: 37, 32, 52, 78, 83, 84, 56, 38, 35, 61
- Gestantes com atendimento odontológico: 71, 76, 83, 69, 76, 82, 36, 38, 43, 42
- Citopatológico: 7, 10, 15, 15, 58, 58, 44, 43, 43, 44
- Vacinação de crianças de 1 ano (pólio/penta): 48, 31, 46, 43, 77, 87, 63, 66, 82, 79
- Hipertensão com PA aferida: 22, 18, 15, 20, 53, 47, 17, 16, 14, 12
- Diabetes com HbA1c: 16, 15, 30, 10, 48, 18, 5, 4, 2, 6
- ISF: 5,22 · 4,57 · 5,65 · 5,53 · 9,47 · 8,81 (de 22Q1 a 23Q3)

Ressalvas: o SISAB marca 2024-Q2, 2024-Q3 e 2025-Q1 como "DESCONTINUADO" e os dados como "preliminares / sujeitos a alteração". **Os indicadores do novo modelo de cofinanciamento (Portaria 3.493/2024) não foram encontrados em nenhuma página pública por município.** A única informação pública do novo modelo é a classificação "BOM" de qualidade e vínculo, que está no relatório de pagamento do item 1.
O painel não oferece nível por equipe (INE).

---
## 3. SISAB — Cadastro individual (população cadastrada)
Página: https://sisab.saude.gov.br/paginas/acessoRestrito/relatorio/federal/indicadores/indicadorCadastro.xhtml (pública)
POST: `selectLinha=ibge` (município) ou `selectLinha=ine` (por equipe), `estadoMunicipio=16`, `municipios=160021`, todas as 61 competências (`competencia=201804…202504`), `opacao-capitacao=` (todas as equipes), exportação CSV (`j_idt85`).
- Raw: `raw/sisab_cadastro/cadastro_municipio.csv` e `raw/sisab_cadastro/cadastro_por_equipe_ine.csv`
- Tidy: `sisab_cadastro_individual_municipio_cutias.csv` e `sisab_cadastro_individual_por_equipe_cutias.csv`
- Última competência disponível, ABR/2025: **5.476 cadastros**. Por equipe: eSF INE 0000033774 = 3.566 e eSF INE 0000033782 = 1.910. O pico foi 5.622 em JUL/2023. A população estimada pelo IBGE (2022) que aparece no relatório é 4.461.
- Ressalva: a série termina em ABR/2025. As competências de MAI/2024 em diante estão marcadas como "DESCONTINUADO". O número de cadastros é maior que a população IBGE, o que é comum quando há cadastros duplicados ou desatualizados. Esse ponto é útil para a demo.

---
## 4. SISAB — Relatório de produção
Página: https://sisab.saude.gov.br/paginas/acessoRestrito/relatorio/federal/saude/RelSauProducao.xhtml (pública)
POST: `unidGeo=municipio`, `estadoMunicipio=16`, `municipios=160021`, `j_idt76={AAAAMM}` (no máximo 12 competências por requisição, por isso uma requisição por ano), `selectLinha=NU_COMPETENCIA`, `selectcoluna=…`, exportação CSV (`j_idt192`). Cada requisição usou uma sessão nova.
- `selectcoluna=CO_TIPO_FICHA_ATENDIMENTO`, `tpProducao=` (todos), 01/2019–10/2026: raw `raw/sisab_producao/producao_tipo_{ANO}.csv` → `sisab_producao_mensal_por_tipo_cutias.csv` (atendimento individual, atendimento odontológico, procedimento, visita domiciliar)
- `selectcoluna=CO_CATEGORIA_PROFISSIONAL`, `tpProducao=4` (atendimento individual) e todas as categorias, 2023–10/2026: `atend_indiv_categoria_{ANO}.csv` → `sisab_atend_individual_mensal_por_categoria_cutias.csv`
- `selectcoluna=PCA` (problema ou condição avaliada), `tpProducao=4` e todas as condições, 2023–10/2026: `atend_indiv_condicao_{ANO}.csv` → `sisab_atend_individual_mensal_por_condicao_avaliada_cutias.csv`

Totais anuais (atendimento individual / odontológico / visita domiciliar): 2023 = 10.067 / 1.043 / 41.340; 2024 = 8.379 / 788 / 49.546; 2025 = 7.910 / 1.068 / 52.801; 2026 (até out) = 6.346 / 1.162 / 35.896.
Ressalvas: dados sujeitos a alteração por reenvio, principalmente nos meses mais recentes. O separador de milhar "." foi removido na versão tidy. Na versão long, meses sem produção aparecem com 0.
