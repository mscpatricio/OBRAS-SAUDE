# Fontes IBGE – Cutias (AP)

Município: Cutias – AP. Código IBGE 1600212 (código DATASUS 6 dígitos: 160021).
Data de extração de todos os arquivos: **2026-12-17**. Dados públicos e agregados; nenhum dado pessoal.

## Arquivos brutos (`raw/`)

| Arquivo | URL exata | Conteúdo |
|---|---|---|
| `raw/localidade.json` | https://servicodados.ibge.gov.br/api/v1/localidades/municipios/1600212 | Nome, micro/mesorregião, região imediata/intermediária |
| `raw/malha_maxima.geojson` | https://servicodados.ibge.gov.br/api/v3/malhas/municipios/1600212?formato=application/vnd.geo+json&qualidade=maxima | Limite municipal (polígono), qualidade máxima. Idêntico byte a byte à chamada sem `qualidade` (o padrão da API já é máxima) |
| `raw/malha_intermediaria.geojson` | https://servicodados.ibge.gov.br/api/v3/malhas/municipios/1600212?formato=application/vnd.geo+json&qualidade=intermediaria | Limite simplificado (mais leve para web) |
| `raw/malha_metadados.json` | https://servicodados.ibge.gov.br/api/v3/malhas/municipios/1600212/metadados | Centroide do polígono, bounding box, área (2.179,114 km²) |
| `raw/sidra_4709_pop_total.json` | https://apisidra.ibge.gov.br/values/t/4709/n6/1600212/v/all/p/all | Censo 2022: população residente, variação absoluta 2010–2022, taxa de crescimento geométrico |
| `raw/sidra_9514_sexo_idade.json` | https://apisidra.ibge.gov.br/values/t/9514/n6/1600212/v/93/p/2022/c2/all/c287/100362,93070,93084,93085,93086,93087,93088,93089,93090,93091,93092,93093,93094,93095,93096,93097,93098,49108,49109,60040,60041,6653/c286/113635 | Censo 2022: população por sexo e faixa etária quinquenal (0–4 … 100+) |
| `raw/sidra_9606_cor_raca_sexo.json` | https://apisidra.ibge.gov.br/values/t/9606/n6/1600212/v/93/p/2022/c86/all/c2/all/c287/100362 | Censo 2022: população por cor ou raça e sexo (todas as idades) |
| `raw/sidra_9923_situacao_domicilio.json` | https://apisidra.ibge.gov.br/values/t/9923/n6/1600212/v/93/p/2022/c1/all | Censo 2022: população urbana / rural |
| `raw/sidra_4712_domicilios.json` | https://apisidra.ibge.gov.br/values/t/4712/n6/1600212/v/all/p/2022 | Censo 2022: domicílios particulares permanentes ocupados, moradores, média de moradores |
| `raw/sidra_4714_pop_area_densidade.json` | https://apisidra.ibge.gov.br/values/t/4714/n6/1600212/v/all/p/2022 | Censo 2022: população, área, densidade demográfica |
| `raw/sidra_6579_estimativas.json` | https://apisidra.ibge.gov.br/values/t/6579/n6/1600212/v/9324/p/all | Estimativas populacionais 2001–2026 |
| `raw/cidades_indicadores.json` | https://servicodados.ibge.gov.br/api/v1/pesquisas/indicadores/47001%7C30255%7C60037%7C60029%7C60030%7C30279%7C60032%7C78192%7C60048%7C29765/resultados/1600212 | Indicadores do painel IBGE Cidades (PIB per capita, mortalidade infantil, esgotamento, arborização, salário médio etc.) |
| `raw/cidades_indicadores_meta.json` | https://servicodados.ibge.gov.br/api/v1/pesquisas/indicadores/47001%7C30255%7C60037%7C60029%7C60030%7C30279%7C60032%7C78192%7C60048%7C29765 | Nomes/unidades desses indicadores |

Metadados das tabelas SIDRA consultados em `https://servicodados.ibge.gov.br/api/v3/agregados/<tabela>/metadados` (não salvos).

## Arquivos limpos

| Arquivo | Origem | Conteúdo |
|---|---|---|
| `municipio_resumo.json` | vários acima | Ficha-resumo: população 2022, sexo, urbano/rural, domicílios, área, densidade, estimativas 2024–2026, centroide |
| `censo2022_populacao_sexo_faixa_etaria.csv` | 9514 | formato longo (sexo × faixa) |
| `censo2022_piramide_etaria.csv` | 9514 | formato largo para pirâmide (homens/mulheres/total por faixa) |
| `censo2022_populacao_cor_raca_sexo.csv` | 9606 | cor/raça × sexo |
| `censo2022_populacao_situacao_domicilio.csv` | 9923 | urbana/rural |
| `censo2022_domicilios.csv` | 4712 | domicílios e média de moradores |
| `estimativas_populacao_2001_2026.csv` | 6579 | série de estimativas |
| `cidades_indicadores.csv` | IBGE Cidades | indicador × ano × valor |
| `cutias_limite_municipal.geojson` | cópia de `raw/malha_maxima.geojson` | limite municipal para mapa |

## Ressalvas

- **Estimativas x Censo**: a série 6579 não tem 2007, 2010 e 2022 (anos de contagem/censo). As estimativas de 2011–2021 (até 6.217 hab.) foram projetadas a partir do Censo 2010 e ficaram muito acima do resultado do Censo 2022 (4.461). As de 2024–2026 (4.725 / 4.723 / 4.722) já partem do Censo 2022. Para indicadores per capita use Censo 2022 ou estimativa 2025/2026, nunca a série antiga.
- **Cor/raça**: "Indígena" aparece como "-" (zero) na tabela 9606; mantido em `valor_original`.
- **Coordenadas da sede**: NÃO encontradas em fonte IBGE via API. O `centroide_poligono` (lat 1.0356, lon -50.4871) é o centro geométrico do território, não a sede urbana. Como referência aproximada da sede, a UBS Américo Coelho Pereira (bairro Centro) tem coordenadas no CNES: lat 0.97149, lon -50.80089 (ver `../cnes/`).
- **IDHM**: NÃO disponível — o indicador 30255 (IDH, pesquisa 37) retornou vazio na API do IBGE Cidades para o município. O IDHM oficial é do PNUD/Atlas Brasil (2010), não consultado aqui.
- **Indicador 78192 (IDEB, rede pública)**: a API devolve apenas "Pública"; a etapa (anos iniciais/finais) não foi confirmada.
- **Mortalidade infantil (30279)**: em município pequeno a taxa oscila muito por poucos óbitos; "-" = sem dado.
- PIB per capita 2023 = R$ 25.859,56 (série revisada, IBGE).
