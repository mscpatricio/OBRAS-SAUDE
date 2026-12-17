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
