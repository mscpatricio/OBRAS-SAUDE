# Malária – Cutias (AP)

## O que foi obtido
1. **Lista oficial MS de municípios das áreas de risco/endêmicas para malária – ano de referência 2024** (atualizada em 02/09/2025; fonte Sivep-Malária/SVSA/MS)
   - URL: https://www.gov.br/saude/pt-br/assuntos/saude-de-a-a-z/m/malaria/situacao-epidemiologica-da-malaria/indicadores/lista-de-municipios-pertencentes-as-areas-de-risco-04-11-2024
   - Bruto: `raw_ms_lista_municipios_area_risco_malaria_ref2024.pdf` (+ texto extraído `raw_ms_lista_area_risco_ref2024.txt`)
   - Contém os casos **autóctones** por **município provável de infecção** em 2022, 2023 e 2024, além do IPA 2024. **Cutias NÃO consta da lista.** Pela definição do documento, "Municípios não constantes da lista não registraram casos autóctones de malária nos últimos 3 anos". Logo, há 0 casos autóctones em 2022–2024 (valor inferido da ausência e sinalizado no CSV).
2. **Mesma lista – ano de referência 2019** (atualizada em 27/10/2020)
   - URL: https://www.gov.br/saude/pt-br/assuntos/saude-de-a-a-z/m/malaria/situacao-epidemiologica-da-malaria/indicadores/lista-de-municipios-de-risco-2019-final.pdf/view
   - Bruto: `raw_ms_lista_municipios_area_risco_malaria_ref2019.pdf` / `.txt`
   - Cutias (160021): **2017 = 4, 2018 = 14, 2019 = 7** casos autóctones. Média de 8,3. IPA 2019 = 1,2 por 1.000 hab (pop. 5.983).
3. Internações SIH de residentes com malária (Lista Morb CID-10): 1 internação em 2024 (ver ../sih_sia/sih_internacoes_por_lista_morbidade_cid10.csv).

## Arquivos limpos
- `malaria_cutias_casos_autoctones_anual.csv`: série de Cutias, com uma coluna de observação (publicado / inferido / não disponível).
- `malaria_amapa_casos_autoctones_por_municipio_infeccao.csv`: todos os municípios do AP nas duas listas, para comparação regional (Calçoene 2.444 casos em 2024, Oiapoque 1.131, Macapá 819…).

Data de extração: 2026-12-17.

## O que NÃO foi obtido, e por quê
- **Série mensal e por espécie parasitária (P. vivax / P. falciparum) de Cutias:** não está disponível em fonte aberta e legal acessível daqui.
  - O Sivep-Malária não é publicado no TabNet (só a malária notificada fora da região amazônica, via Sinan).
  - O CKAN do OpenDataSUS redirecionou (HTTP 302) e o dados.gov.br exigiu autenticação (401).
  - A Nota Informativa nº 10/2026-CGEMA/DEDT/SVSA/MS descreve o **fluxo formal de solicitação de dados** do Sivep-Malária. Esse é o caminho oficial para obter a série mensal e por espécie: https://www.gov.br/saude/pt-br/assuntos/saude-de-a-a-z/m/malaria/notas-tecnicas-e-informativas/nota-informativa-no-10-2026-cgema-dedt-svsa-ms
  - Existe um espelho não oficial de microdados do Sivep-Malária 2004–2024 no Zenodo (https://zenodo.org/records/20706957, ~1,4 GB). Não foi usado: não é fonte governamental e contém registros individuais.
- **2020 e 2021:** não constam das duas listas obtidas. As listas de referência 2020–2023 não foram localizadas no gov.br.

## Ressalvas
- Os números da lista são por **município provável de infecção** (autóctones), não por residência.
- Mensagem para a demo: Cutias tem baixa transmissão (IPA 1,2 em 2019) e não teve caso autóctone em 2022–2024, embora seja vizinha de municípios de alta transmissão. É área endêmica por definição (todo o Amapá).
