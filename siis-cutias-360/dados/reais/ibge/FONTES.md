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
- **Coordenadas da sede**: NÃO encontradas em fonte IBGE via API (atualização 2026-12-17: encontradas na Base de Localidades 2022 — lat 0,972366, lon −50,799587; ver `localidades_ibge_cutias.csv` abaixo). O `centroide_poligono` (lat 1.0356, lon -50.4871) é o centro geométrico do território, não a sede urbana. Como referência aproximada da sede, a UBS Américo Coelho Pereira (bairro Centro) tem coordenadas no CNES: lat 0.97149, lon -50.80089 (ver `../cnes/`).
- **IDHM**: NÃO disponível — o indicador 30255 (IDH, pesquisa 37) retornou vazio na API do IBGE Cidades para o município. O IDHM oficial é do PNUD/Atlas Brasil (2010), não consultado aqui.
- **Indicador 78192 (IDEB, rede pública)**: a API devolve apenas "Pública"; a etapa (anos iniciais/finais) não foi confirmada.
- **Mortalidade infantil (30279)**: em município pequeno a taxa oscila muito por poucos óbitos; "-" = sem dado.
- PIB per capita 2023 = R$ 25.859,56 (série revisada, IBGE).

---

## Dados georreferenciados (extração 2026-12-17)

Todos os arquivos abaixo foram baixados em **2026-12-17**, de servidores públicos do IBGE, sem login. Sistema de coordenadas dos arquivos limpos: **WGS 84 (EPSG:4326)**, reprojetado a partir de SIRGAS 2000 (EPSG:4674; diferença < 1 m, desprezível para mapa).

### Brutos adicionados em `raw/`

| Arquivo | URL exata | Tamanho | Conteúdo |
|---|---|---|---|
| `raw/AP_setores_CD2022.zip` | https://geoftp.ibge.gov.br/organizacao_do_territorio/malhas_territoriais/malhas_de_setores_censitarios__divisoes_intramunicipais/censo_2022/setores/shp/UF/AP_setores_CD2022.zip | 2,7 MB | Malha de setores censitários do Censo 2022, UF Amapá (shapefile, SIRGAS 2000), arquivo de 2024-11-12 |
| `raw/Agregados_por_setores_basico_BR_20260520.zip` | https://ftp.ibge.gov.br/Censos/Censo_Demografico_2022/Agregados_por_Setores_Censitarios/Agregados_por_Setor_csv/Agregados_por_setores_basico_BR_20260520.zip | 15 MB | Agregados por setores – tema Básico, Brasil (CSV `;`, decimal `,`, Latin-1), versão 2026-05-20 |
| `raw/Localidades_Brasil_shp.zip` | https://geoftp.ibge.gov.br/organizacao_do_territorio/estrutura_territorial/localidades/Localidades_do_Brasil/2022/Localidades_Brasil_shp.zip | 4,3 MB | Base de Localidades do Brasil 2022 (pontos; shapefile SIRGAS 2000), arquivo de 2025-11-19 |

Dicionários consultados (não salvos): https://ftp.ibge.gov.br/Censos/Censo_Demografico_2022/Agregados_por_Setores_Censitarios/dicionario_de_dados_agregados_por_setores_censitarios_20261113.xlsx (variáveis V0001–V0009) e https://geoftp.ibge.gov.br/organizacao_do_territorio/malhas_territoriais/malhas_de_setores_censitarios__divisoes_intramunicipais/censo_2022/Dicionario_de_dados_malha_agregados.xlsx (códigos de situação e tipo do setor).

### `setores_cutias_2022.geojson` (≈ 22 KB, 10 polígonos)

- **Origem**: geometria de `raw/AP_setores_CD2022.zip` filtrada por `CD_MUN = 1600212`; atributos do tema Básico (`raw/Agregados_por_setores_basico_BR_20260520.zip`) filtrados por `CD_MUN = 1600212` e unidos por `CD_SETOR` (junção 1:1, 10 ↔ 10, sem órfãos). O recorte tabular de Cutias também foi salvo como `censo2022_agregados_basico_setores_cutias.csv` (UTF-8, valores como no original).
- **Processamento**: reprojeção EPSG:4674 → EPSG:4326; `simplify(0.0005°, preserve_topology=True)` (shapely 2); coordenadas com 6 casas decimais. Todas as geometrias válidas após simplificação (642 vértices no total).
- **Propriedades**:
  - `cd_setor` – código do setor (15 dígitos)
  - `situacao` – Urbana / Rural (campo `SITUACAO`)
  - `cd_sit`, `situacao_detalhada` – 1 = área urbana de alta densidade de edificações; 5 = aglomerado rural – povoado; 8 = área rural (exclusive aglomerados)
  - `cd_tipo`, `tipo` – 0 = não especial; 1 = Favela e Comunidade Urbana
  - `nm_aglomerado` (povoado do setor), `nm_fcu` (nome da Favela e Comunidade Urbana)
  - `populacao` = V0001 (total de pessoas, moradores 2022)
  - `domicilios` = V0002 (total de domicílios, inclui vagos, de uso ocasional e coletivos)
  - `domicilios_particulares_ocupados` = V0007 (DPPO + DPIO); `media_moradores_dpo` = V0005; `domicilios_uso_ocasional` = V0008; `domicilios_vagos` = V0009
  - `area_km2` = `AREA_KM2` oficial do IBGE; `densidade_hab_km2` = populacao / area_km2 (calculada aqui)
  - `area_km2_calc_sirgas_policonica` – área recalculada na geometria original (EPSG:5880), só para conferência
- **Checagens**:
  - Soma de `populacao` dos 10 setores = **4.461** = população do Censo 2022 (SIDRA 4709). Nenhum setor com sigilo/valor suprimido no tema Básico.
  - Soma de `area_km2` = 2.179,11 km² = área municipal (metadados da malha).
  - `domicilios_particulares_ocupados` soma 1.159; a tabela SIDRA 4712 traz 1.156 DPPO — a diferença de 3 corresponde aos domicílios improvisados ocupados (DPIO), incluídos em V0007.
  - Os códigos de setor pulam 000002 e 000007: esses números não existem na malha nem nos agregados de 2022 (numeração não contínua; nada foi descartado).
  - Área recalculada difere < 0,3 % da oficial.

### `localidades_ibge_cutias.csv` (10 pontos)

- **Origem**: `raw/Localidades_Brasil_shp.zip` (`BR_localidades_2022.shp`), filtrado por `CD_MUN = 1600212`.
- **Colunas**: `cd_localidade`, `nome`, `tipo` (Cidade / Povoado / Outras Localidades), `subtipo`, `lat`, `lon` (da geometria do ponto, 6 casas), `cd_setor_contem` e `situacao_setor` (junção espacial ponto-em-polígono com a malha de setores original), `fonte`.
- **Conteúdo**: sede municipal (Cutias, lat 0,972366, lon −50,799587 — **coordenada oficial IBGE da sede**, que antes constava como “não encontrada”), 3 povoados (Gurupora, Livramento, São Raimundo — os mesmos aglomerados rurais dos setores 000003, 000008, 000010) e 6 “outras localidades” (São Sebastião, Bom Destino, Creio em Deus, Pracuúba do Araguari, Alta Floresta, Sagrado Coração de Maria).
- **Checagens**: todos os 10 pontos caem dentro de algum setor de Cutias; cada povoado cai no setor cujo `nm_aglomerado` tem o mesmo nome. A base de Localidades não traz população por localidade (população só por setor).
- **Localidades indígenas e quilombolas 2022**: verificadas e **não há registro para Cutias** (0 linhas com CD_MUNIC 1600212) em https://geoftp.ibge.gov.br/organizacao_do_territorio/estrutura_territorial/localidades/localidades_quilombolas_2022/Arquivos_vetoriais/csv/BR/BR_LQs_CD2022.csv e https://geoftp.ibge.gov.br/organizacao_do_territorio/estrutura_territorial/localidades/localidades_indigenas_2022/Arquivos_vetoriais/LI/csv/BR/BR_LIs_CD2022_20250919.csv.

### `hidrografia_massas_dagua_cutias_bc250.geojson` (≈ 17 KB, 5 polígonos)

- **Origem**: IBGE, Base Cartográfica Contínua 1:250.000 (BC250), versão 2025, camada `hid_massa_dagua_a`, de https://geoftp.ibge.gov.br/cartas_e_mapas/bases_cartograficas_continuas/bc250/versao2025/shapefiles/bc_250_shapefiles_2026_03_03.zip (761 MB — **bruto não gravado**; só os arquivos da camada foram lidos do zip remoto por requisições HTTP Range).
- **Processamento**: recorte pelo limite municipal com **buffer de 0,05° (~5,5 km)** — o rio Araguari é limite do município e seria quase todo cortado por um recorte estrito; reprojeção para EPSG:4326; `simplify(0.0005°, preserve_topology=True)`; 5 casas decimais.
- **Propriedades**: `nome`, `tipo` (Rio, Lago/Lagoa, Desconhecido), `regime`, `salgada`, `intersecta_municipio` (True se toca o território de Cutias).
- **Conteúdo**: Rio Araguari (2 polígonos), Rio Urucurituba, uma lagoa sem nome e Rio Gurijuba (fora do município, dentro do buffer).

### `hidrografia_rios_cutias_bc250.geojson` (≈ 21 KB, 10 feições lineares)

- **Origem**: IBGE BC250 versão 2025, camada `hid_trecho_drenagem_l`, do mesmo zip acima (bruto de 567 MB **não gravado**; camada lida do zip remoto por HTTP Range).
- **Processamento**: seleção dos trechos na caixa do município + buffer de 0,05° (1.686 trechos); mantidos **apenas os trechos com nome** (rios e igarapés principais; os 1.423 trechos sem nome foram descartados para manter o arquivo leve); recorte pelo limite com buffer de 0,05°; dissolução por nome; reprojeção para EPSG:4326; `simplify(0.0005°, preserve_topology=True)`; 5 casas decimais.
- **Propriedades**: `nome`, `tipotrecho`, `navegavel`, `regime`, `intersecta_municipio`.
- **Conteúdo**: tocam Cutias: Rio Araguari, Furo do Araguari, Rio Urucurituba, Rio Gurijuba, Igarapé Terra Firme. No entorno (buffer, fora do município): Rio Aporema, Rio Jupati, Rio Piririm, Rio Tabaco, Igarapé Grande.
- **Ressalva**: escala 1:250.000 — traçado adequado para mapa de contexto, não para medir distâncias finas. Base ANA (SNIRH) não foi consultada porque a BC250 bastou.

### Não encontrado / não utilizado

- **Grade estatística do Censo 2022**: não localizada como produto publicado do Censo 2022 no geoftp (tentado https://geoftp.ibge.gov.br/organizacao_do_territorio/malhas_territoriais/malhas_de_setores_censitarios__divisoes_intramunicipais/censo_2022/ e https://ftp.ibge.gov.br/Censos/Censo_Demografico_2022/Agregados_por_Setores_Censitarios/). O setor censitário é a menor unidade usada aqui.
- **População por localidade/povoado**: a Base de Localidades 2022 não traz população; use a do setor do aglomerado (Gurupora = setor 000003, Livramento = 000008, São Raimundo = 000010).
- **Localidades indígenas e quilombolas 2022**: nenhuma em Cutias (URLs acima).
