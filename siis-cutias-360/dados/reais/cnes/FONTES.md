# Fontes CNES – Cutias (AP)

Município: Cutias – AP, código DATASUS 160021 (IBGE 1600212).
Data de extração: **2026-12-17**. Fonte: Ministério da Saúde – CNES (consulta pública, sem login).
Campos `dtCarga` dos registros = 12/12/2026; competências disponíveis até 202610.

## Privacidade

- O endpoint de detalhe retorna `cpfDiretorCln` (CPF do diretor clínico): **removido** dos arquivos salvos.
- Os endpoints de profissionais (`estabelecimentos-profissionais/<id>` e `estabelecimentos-equipes/profissionais/<id>`) trazem nome e CNS individuais: as respostas foram processadas **fora do projeto** e só os **agregados** (contagem por CBO / estabelecimento / equipe) foram salvos. Nenhum nome, CNS ou CPF está gravado aqui.
- Telefone salvo é o institucional do estabelecimento.

## Arquivos brutos (`raw/`)

| Arquivo | URL exata | Conteúdo |
|---|---|---|
| `raw/estabelecimentos_lista.json` | https://cnes.datasus.gov.br/services/estabelecimentos?municipio=160021 | Lista dos 14 estabelecimentos cadastrados (inclui 2 desativados) |
| `raw/detalhe/<co_unidade>.json` | https://cnes.datasus.gov.br/services/estabelecimentos/<co_unidade> (ex.: .../1600212021021) | Ficha: tipo, endereço, bairro, CEP, lat/lon, gestão, situação/desativação (sem `cpfDiretorCln`) |
| `raw/equipes/estabelecimentos-equipes_<co_unidade>.json` | https://cnes.datasus.gov.br/services/estabelecimentos-equipes/<co_unidade> | Equipes (INE, tipo, nome, área, população atendida: ribeirinha/quilombola/etc., datas) |
| `raw/leitos_hospitalar/estabelecimentos-hospitalar_<co_unidade>.json` | https://cnes.datasus.gov.br/services/estabelecimentos-hospitalar/<co_unidade> | Leitos – todos retornaram `[]` |
| `raw/tabnet_estabap_tipo_out2026.html` | POST http://tabnet.datasus.gov.br/cgi/tabcgi.exe?cnes/cnv/estabap.def com `Linha=Tipo_de_Estabelecimento&Coluna=--Não-Ativa--&Incremento=Quantidade&Arquivos=stap2610.dbf&SMunicípio=6&formato=table&mostre=Mostra` (form-urlencoded em latin-1; valor 6 = "160021 CUTIAS") | TabNet: estabelecimentos por tipo, Out/2026 (validação cruzada) |

Também consultados (respostas usadas só para agregação, não salvas por conterem dados pessoais ou por serem auxiliares):
`.../services/estabelecimentos-profissionais/<co_unidade>`, `.../services/estabelecimentos-equipes/profissionais/<co_unidade>?coMun=160021&coArea=<area>&coEquipe=<seq>`, `.../services/estabelecimentos-equipamento/<id>`, `.../estabelecimentos-atendimento/<id>`, `.../estabelecimentos-habilitacoes/<id>` (todas vazias), `.../estabelecimentos-classificacao/<id>`.

## Arquivos limpos

| Arquivo | Conteúdo |
|---|---|
| `estabelecimentos_cutias.csv` / `.json` | 14 estabelecimentos: CNES, nome, tipo, gestão/esfera, endereço, bairro, CEP, lat/lon, situação (ATIVO/DESATIVADO), atendimentos, nº de vínculos de profissionais, nº de equipes, data de atualização |
| `equipes_cutias.csv` | 6 equipes: INE, tipo, nome, estabelecimento, área, flags de população atendida, data de ativação, nº de profissionais, nº de ACS, composição por CBO |
| `equipes_composicao_cbo.csv` | equipe × CBO × quantidade |
| `profissionais_por_cbo_total.csv` | vínculos por CBO no município |
| `profissionais_por_estabelecimento_cbo.csv` | vínculos por estabelecimento × CBO |
| `profissionais_resumo_pessoas_distintas.json` | contagem de pessoas distintas (deduplicadas por CNS, sem guardá-lo) por categoria |
| `equipamentos_cutias.csv` | equipamentos por estabelecimento (existentes / em uso / SUS) |

## Ressalvas

- **Vínculos x pessoas**: 165 vínculos correspondem a 159 pessoas distintas (alguns profissionais atuam em mais de um estabelecimento).
- **14 x 12 x 10 estabelecimentos**: a lista do serviço tem 14; 2 estão DESATIVADOS (PS do Jacitara – 7769830, desativado 03/2018; PS Sagrado Coração de Maria antigo – 7769849, desativado 02/2018) → 12 ativos. O TabNet (competência Out/2026) mostra 10: os 2 não contados (8625832 PS Sagrado Coração de Maria e 8625859 PS Creio em Deus) foram atualizados em 11/12/2026, provavelmente cadastrados após a competência de outubro.
- **Tipo**: `tipo_unidade` (dsTpUnidade, tipologia oficial do TabNet) e `tipo_estabelecimento` (nova classificação) podem divergir (ex.: Academia da Saúde = "POLO ACADEMIA DA SAUDE" / "UNIDADE DE REABILITACAO").
- **Lat/lon**: 13 de 14 têm coordenadas (falta só o 7769849, desativado). Coordenadas são informadas pelo gestor e podem ter imprecisão (ex.: UBS Livramento do Pacuí com lat 0.986 arredondada).
- **Microáreas / população cadastrada**: NÃO disponíveis nesses endpoints (o CNES não publica microáreas; dados de cadastro territorial ficam no SISAB/e-SUS).
- **Leitos**: nenhum leito cadastrado em nenhum estabelecimento (todos `[]`). Não há hospital no município.
- **ACS**: somados os CBOs 515105 (Agente Comunitário de Saúde) e 322255 (Técnico em ACS) = 20 pessoas.
- `apidadosabertos.saude.gov.br` foi tentado uma vez e não respondeu (conexão falhou); não usado.

---

## Complemento 2026-12-17: salas de vacina, serviços, instalações e geografia

Extração em **2026-12-17**. Endpoints descobertos no JavaScript público da ficha do estabelecimento
(`https://cnes.datasus.gov.br/angular/estabelecimento/infraestruturaController.js`, `infGeraisController.js`,
`classEstabelecimentoController.js`; textos dos campos em `https://cnes.datasus.gov.br/pages/estabelecimentos/ficha/infGerais.jsp`).
Todos sem login. O servidor devolve `503 "Your connection was refused"` se as requisições forem rápidas demais. Foi usado o cabeçalho
`Referer: https://cnes.datasus.gov.br/`, com 2 s entre as chamadas e novas tentativas em caso de falha. Nenhum desses endpoints traz dados de pessoas.

### Brutos novos (`raw/`)

| Arquivo | URL exata (co_unidade = 160021 + CNES) |
|---|---|
| `raw/instalacoes/instalacoes_<co_unidade>.json` | https://cnes.datasus.gov.br/services/estabelecimentos/instalacoes/<co_unidade> |
| `raw/servicos_especializados/servicos-especializados_<co_unidade>.json` | https://cnes.datasus.gov.br/services/estabelecimentos/servicos-especializados/<co_unidade> |
| `raw/servicos_classificacao/servicos-classificacao_<co_unidade>.json` | https://cnes.datasus.gov.br/services/estabelecimentos/servicos-classificacao/<co_unidade> |
| `raw/servicos_apoio/servicos-apoio_<co_unidade>.json` | https://cnes.datasus.gov.br/services/estabelecimentos/servicos-apoio/<co_unidade> (salvo; não convertido em CSV) |
| `raw/atividades_secundarias/secundarias_<co_unidade>.json` | https://cnes.datasus.gov.br/services/estabelecimentos-classificacao/secundarias/<co_unidade> |
| `raw/geo/osm_nominatim_limite_cutias_R331466.json` | https://nominatim.openstreetmap.org/lookup?osm_ids=R331466&format=json&polygon_geojson=1 (limite municipal do OSM, usado no teste de ponto no polígono) |
| `raw/geo/osm_overpass_places_bbox.json` | GET https://overpass.private.coffee/api/interpreter?data=`[out:json][timeout:60];(node(0.79,-50.96,1.34,-50.06)[place];way(0.79,-50.96,1.34,-50.06)[place];nwr(0.79,-50.96,1.34,-50.06)[amenity~"clinic\|hospital\|doctors"];nwr(0.79,-50.96,1.34,-50.06)[healthcare];);out center tags;` (bbox = bbox do município no Nominatim; inclui municípios vizinhos, filtrados depois pelo polígono) |
| `raw/geo/osm_overpass_escolas_bbox.json` | mesmo servidor, `nwr(<mesma bbox>)[amenity~"school\|place_of_worship\|townhall"];out center tags;` |

IBGE (não copiado para o projeto, pois é o arquivo nacional, 23 MB): https://geoftp.ibge.gov.br/organizacao_do_territorio/estrutura_territorial/localidades/Localidades_do_Brasil/2022/Localidades_Brasil_gpkg.zip
→ `BR_localidades_2022.gpkg`, filtro `CD_MUN = '1600212'` (10 localidades).

### Arquivos limpos novos

| Arquivo | Linhas (sem cabeçalho) | Conteúdo / observações |
|---|---|---|
| `salas_vacina_cutias.csv` | 14 | Uma linha por estabelecimento. `tem_sala_vacina`/`qtd_salas` vêm da instalação física **AMBULATORIO / SALA DE IMUNIZACAO** (endpoint `instalacoes`). Colunas extras: `servico_174_imunizacao` (serviço especializado 174 IMUNIZACAO cadastrado), `atividade_secundaria_imunizacao` (atividade secundária "IMUNIZACAO") e `situacao_estab`. Resultado: **3 salas de imunização** (UBS Américo Coelho Pereira 2021021, UBS Gurupora 3902870 e PS Pracuúba do Araguari 7769024, uma em cada). Outras 3 unidades declaram a *atividade* imunização sem ter sala cadastrada: UBS Livramento do Pacuí, PS São Paulo do B. Araguari e PS Sagrado Coração de Maria (8625832). A UBS Américo tem sala, mas não tem o serviço 174 cadastrado. |
| `servicos_cutias.csv` | 29 | Estabelecimento × serviço especializado × classificação. `terceirizado`: S/N/AMBOS (tpCaracteristica 1=N, 2=S, outro=AMBOS, como na ficha); `ambulatorial_sus` etc.: S/N (código 1 = SIM, como na ficha). Os estabelecimentos sem serviço aparecem com "NENHUM SERVICO ESPECIALIZADO CADASTRADO". |
| `instalacoes_cutias.csv` | 45 | Estabelecimento × instalação física (tipo URGENCIA E EMERGENCIA / AMBULATORIO), `qtd` e `leitos` (todos 0). Os sem instalação aparecem com "NENHUMA INSTALACAO CADASTRADA". |
| `atividades_secundarias_cutias.csv` | 35 | Atividades secundárias da classificação do estabelecimento (inclui "IMUNIZACAO"). |
| `localidades_cutias.csv` | 36 | Camada de mapa: 10 localidades do **IBGE Localidades 2022** (sede, povoados e "outras localidades") + 26 lugares do **OpenStreetMap** (`place=*`) dentro do limite municipal, sem repetir os do IBGE (mesmo nome a menos de 2 km). `fonte` indica a origem e `id_fonte` traz o código IBGE ou o nó OSM. As coordenadas do OSM vêm de colaboradores e não são oficiais; as marcadas `source=IBGE` vieram de importação de base IBGE anterior. Beira Rio e Centro são bairros da sede. |
| `coordenadas_validacao.csv` | 14 | Compara a lat/lon do CNES com a localidade do nome ou do endereço. Distância pela fórmula de haversine (R = 6371 km). `situacao`: **coerente** (≤ 3 km), **suspeita** (> 3 km ou coordenada arredondada), **sem_coordenada**. Todos os pontos do CNES estão dentro do limite municipal do OSM. `estabelecimentos_cutias.csv` NÃO foi alterado. |

### Coordenadas suspeitas (detalhes em `coordenadas_validacao.csv`)

- **3902889 UBS Livramento do Pacuí**: 0.986, -50.802. A coordenada é arredondada (3 casas decimais) e fica a 1,5 km da sede. O IBGE 2022 põe o povoado Livramento em 0.8833, -50.7005, a **16 km** desse ponto (o OSM e a E. E. Mário Alves Meira confirmam o local).
- **7769024 PS Pracuúba do Araguari**: o ponto fica a 1,4 km da sede. O IBGE 2022 põe Pracuúba do Araguari em 1.0486, -50.5097, a **34 km** (a E. E. Pracuúba do Araguari, no OSM, está no mesmo ponto). Atenção: é uma das 3 unidades com sala de vacina.
- **3902897 PS São Paulo do Baixo Araguari**: o ponto fica a 2,8 km da sede. Não há "São Paulo" no IBGE 2022. A referência é o OSM "São Paulo" (source=IBGE), em 1.2272, -50.2703, a **66 km**. Que "São Paulo" e "São Paulo do Baixo Araguari" sejam a mesma comunidade é inferência pelo nome.
- **8625859 PS Creio em Deus**: o ponto do CNES (1.1837, -50.4029) não está na sede, mas fica a **37 km** de Creio em Deus do IBGE 2022 (1.0494, -50.7040), perto dos lugarejos OSM Nova Zelândia e Ilha Nova. A divergência existe, mas não dá para dizer qual fonte está certa.
- **7769830 PS do Jacitara** (desativado): o ponto fica a 2 km da sede; o OSM põe Jacitara a 56 km.
- **7769849** (desativado): sem coordenada.
- Coerentes (≤ 1 km): as 6 unidades da sede, a UBS Gurupora (0,24 km) e o PS Sagrado Coração de Maria 8625832 (0,56 km).

### Não encontrado / não acessível

- **Cadastro de salas de vacina do SI-PNI / OpenDataSUS**: não acessado. `https://opendatasus.saude.gov.br/api/3/action/package_search?q=vacina` redireciona (302) para `https://dadosabertos.saude.gov.br/`, que não respondeu (conexão falhou); `https://dadosabertos.saude.gov.br/api/3/action/package_search?q=sala%20de%20vacina` também falhou.
- **apidadosabertos.saude.gov.br**: `https://apidadosabertos.saude.gov.br/cnes/estabelecimentos?codigo_municipio=160021&limit=20` e `.../v1/cnes/estabelecimentos?codigo_municipio=160021`: a conexão foi fechada antes da resposta.
- `https://cnes.datasus.gov.br/services/estabelecimentos-infra/<co_unidade>`: resposta vazia (para infraestrutura, usar `estabelecimentos/instalacoes`).
- Overpass: `https://overpass-api.de/api/interpreter` falhou (conexão fechada) e `https://overpass.kumi.systems/api/interpreter` devolveu erro interno do servidor; foi usado o espelho `overpass.private.coffee`. A consulta por área (`rel(331466);map_to_area`) falhou nesse espelho, por isso foi usada a bbox com filtro local pelo polígono.
- Nominatim (`https://nominatim.openstreetmap.org/search?format=json&countrycodes=br&q=...`): sem resultado para "Creio em Deus, Amapá", "Creio em Deus, Cutias", "Livramento do Pacuí" e "São Paulo do Baixo Araguari". "Pracuúba do Araguari" só aparece como escola.
- IBGE API `https://servicodados.ibge.gov.br/api/v1/localidades/municipios/1600212/distritos`: 1 distrito (Cutias); `/subdistritos`: vazio; a API não traz povoados com coordenadas, por isso foi usado o geoftp.
- "Pracuuba", "Creio em Deus", "Livramento" e "São Paulo" não constam no IBGE 2022 com variantes de nome além das citadas; nenhuma comunidade "Jacitara" no IBGE 2022.
