# SIM – Mortalidade, residentes em Cutias (AP)

- **Fonte:** MS/SVSA/CGIAE – Sistema de Informações sobre Mortalidade (SIM), via DATASUS TabNet.
- **Data de extração:** 2026-12-17. Período: 2010–2026 (`Arquivos` de 2010 a 2026).
- **Filtro:** `SMunicípio=6` (= "160021 CUTIAS"), `Incremento=Óbitos_p/Residênc` (município de **residência**), `formato=prn`. O corpo POST exato está em cada `raw_*.params.txt`.

| Arquivo limpo | .def (form GET: deftohtm.exe?… / POST: tabcgi.exe?…) | Linha × Coluna | Bruto |
|---|---|---|---|
| obitos_resumo_anual.csv | combinação das tabelas abaixo + SINASC | – | – |
| obitos_por_capitulo_cid10.csv | sim/cnv/obt10ap.def | Capítulo_CID-10 × Ano_do_Óbito | raw_obitos_capcid_ano.* |
| obitos_por_faixa_etaria.csv | sim/cnv/obt10ap.def | Ano_do_Óbito × Faixa_Etária | raw_obitos_ano_faixaetaria.* |
| obitos_por_sexo.csv | sim/cnv/obt10ap.def | Ano_do_Óbito × Sexo | raw_obitos_ano_sexo.* |
| obitos_infantis_por_componente.csv | sim/cnv/inf10ap.def | Ano_do_Óbito × Faixa_etária_1 (0–6 d, 7–27 d, 28–364 d) | raw_obitos_infantis_ano_faixa.* |
| obitos_infantis_por_capitulo_cid10.csv | sim/cnv/inf10ap.def | Capítulo_CID-10 × Ano_do_Óbito | raw_obitos_infantis_capcid_ano.* |
| obitos_maternos_e_mulheres_idade_fertil.csv | sim/cnv/mat10ap.def | Ano_do_Óbito; Incremento = Óbitos maternos, Óbitos maternos tardios, Óbitos mulheres idade fértil | raw_obitos_maternos_mif_ano.* |
| obitos_fetais.csv | sim/cnv/fet10ap.def | Ano_do_Óbito | raw_obitos_fetais_ano.* |

URLs de exemplo: https://tabnet.datasus.gov.br/cgi/deftohtm.exe?sim/cnv/obt10ap.def → POST https://tabnet.datasus.gov.br/cgi/tabcgi.exe?sim/cnv/obt10ap.def

## Ressalvas
- Nota do TabNet: "Dados finais disponíveis até 2025 e extraídos em 12/11/2026. Dados de 2026 – 2ª prévia – data de extração 01/09/2026." **2026 é parcial/preliminar.**
- Anos que não aparecem no TabNet (nenhum registro) foram preenchidos com 0 nos CSVs limpos (ex.: nenhum óbito infantil em 2013, 2015, 2022 e 2025).
- A `taxa_mortalidade_infantil_por_1000_nv` em obitos_resumo_anual.csv foi **calculada** por nós (óbitos infantis SIM ÷ nascidos vivos SINASC × 1000). Não é um indicador oficial publicado. Com cerca de 100 nascimentos/ano, 1 óbito equivale a cerca de 10‰, então o número é muito instável. Para apresentar, prefira a média de 3 a 5 anos.
- Óbitos maternos: 3 em 2010–2026 (2013, 2018, 2020). Não calculamos razão de mortalidade materna, porque o denominador é pequeno demais.
