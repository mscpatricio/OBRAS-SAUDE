# Compras, contratos e fornecedores — Cutias (AP), IBGE 1600212

Extração: **2026-12-17**. Só dados abertos e APIs públicas, sem login e sem captcha.
Os scripts que geraram tudo estão em `scripts/`. Os brutos ficam em `raw/` e as tabelas limpas, em `*.csv`, nesta pasta.

## 1. Órgãos (CNPJ) — fonte: PNCP, cadastro de órgãos
`GET https://pncp.gov.br/api/pncp/v1/orgaos/?razaoSocial=CUTIAS&pagina=1`

| CNPJ | Razão social |
|---|---|
| 34.925.198/0001-36 | MUNICIPIO DE CUTIAS (Prefeitura; unidades no PNCP: 00, 2272, 24422, 3294) |
| 12.008.067/0001-51 | FUNDO MUNICIPAL DE SAUDE DE CUTIAS DO ARAGUARI |
| 30.984.402/0001-39 | FUNDO MUNICIPAL DE EDUCACAO DE CUTIAS |
| 15.030.230/0001-70 | FUNDO MUNICIPAL DE ASSISTENCIA SOCIAL DE CUTIAS |
| 34.947.879/0001-03 | CAMARA MUNICIPAL DE CUTIAS |

Nenhum CNPJ próprio da Secretaria Municipal de Saúde aparece no PNCP. As compras da saúde saem no CNPJ do Município.

## 2. Contratações (editais e avisos) — PNCP API de consulta v1
`GET https://pncp.gov.br/api/consulta/v1/contratacoes/publicacao?dataInicial={ano}0101&dataFinal={ano}1231&codigoModalidadeContratacao={1..13}&uf=AP&codigoMunicipioIbge=1600212&tamanhoPagina=50&pagina=N`
- Anos de 2023 a 2026 e modalidades de 1 a 13 → `raw/pncp_contratacoes_cutias_2023_2026.json`. São **26 contratações**: 2 em 2023, 1 em 2024, 4 em 2025 e 19 em 2026. Todas estão no CNPJ do Município.
- A mesma consulta com `cnpj=12008067000151` (FMS) devolveu **HTTP 204, sem registros**, em todos os anos e modalidades → `raw/pncp_contratacoes_fms_2023_2026.json` (vazio).
- O filtro usa a data de publicação no PNCP.

**Itens e resultados**
`GET https://pncp.gov.br/api/pncp/v1/orgaos/{cnpj}/compras/{ano}/{seq}/itens?pagina=1&tamanhoPagina=500` e `.../itens/{numeroItem}/resultados`
→ `raw/itens/{cnpj}_{ano}_{seq}.json`. Os resultados ficam embutidos no campo `_resultados`.

**Atas de registro de preço**
`GET https://pncp.gov.br/api/consulta/v1/atas?dataInicial=..&dataFinal=..&cnpj={cnpj}` e `GET https://pncp.gov.br/api/pncp/v1/orgaos/{cnpj}/compras/{ano}/{seq}/atas`
→ **1 ata**: a 001/2026, da compra 000006/2025 (abertura e manutenção de ramais). Não é da saúde. Para o FMS não há ata.

**Contratos**
`GET https://pncp.gov.br/api/consulta/v1/contratos?dataInicial=..&dataFinal=..&cnpjOrgao={cnpj}` devolveu **HTTP 204 para os dois CNPJs em 2023, 2024, 2025 e 2026**. O teste direto em `/api/pncp/v1/orgaos/{cnpj}/contratos/{ano}/{1..3}` deu 404.
**Conclusão: Cutias não publica contratos no PNCP.** Por isso a tabela "contratos" é substituída por `vencedores_por_compra_cutias.csv`, montada a partir dos resultados homologados por item (veja as ressalvas).

## 3. Tabelas limpas
| Arquivo | Conteúdo |
|---|---|
| `contratacoes_cutias_pncp.csv` | As 26 contratações: modalidade, SRP, situação, objeto, valor estimado e homologado, datas, link PNCP, link do sistema de origem (Licitanet/Portal de Compras Públicas) e `relacionado_saude` |
| `itens_cutias_pncp.csv` | 875 linhas, uma por item × resultado: descrição, unidade, quantidade, valor unitário estimado, valor unitário e total homologado, fornecedor e desconto sobre o estimado |
| `vencedores_por_compra_cutias.csv` | 21 linhas de compra × fornecedor vencedor, com o valor homologado somado (substitui os contratos) |
| `fornecedores_resumo_cutias.csv` | 20 fornecedores: nº de compras, nº de itens, total homologado e total em compras marcadas como saúde |
| `atas_registro_preco_cutias.csv` | A ata publicada |
| `precos_referencia_medicamentos.csv` | 12 medicamentos do pregão de Cutias com o preço de referência da região Norte |
| `precos_referencia_medicamentos_amostras.csv` | As 1.041 amostras de preço usadas na referência |
| `precos_praticado_vs_referencia_equipamentos.csv` | 4 equipamentos de saúde: preço homologado em Cutias × mediana nacional e do Norte |

`relacionado_saude` é uma heurística. Vale "sim (objeto)" quando o objeto cita SAÚDE, SEMSA, MEDICAMENTO, HOSPITAL ou ODONTO. Vale "sim (itens…)" quando há 3 ou mais itens de equipamento médico. Compras compartilhadas entre várias secretarias, como higiene e limpeza ou material de expediente, entram como "sim (objeto)" mesmo que só parte seja da SEMSA.

## 4. Preços de referência — Compras.gov.br, dados abertos, módulo de pesquisa de preço
`GET https://dadosabertos.compras.gov.br/modulo-pesquisa-preco/1_consultarMaterial?tipo=codigoItemCatalogo&codigo={CATMAT}&estado={UF}&dataCompraInicio=2025-01-01&dataCompraFim=2026-12-17&tamanhoPagina=500`
- UFs da região Norte: AP, PA, AM, RR, AC, RO e TO → `raw/precos_referencia/catmat_{codigo}_norte_2025_2026.json`.
- O CATMAT foi identificado por `modulo-material/3_consultarPdmMaterial?codigoClasse=6505` (PDM) e `4_consultarItemMaterial?codigoPdm=..` → `raw/catmat/`. Os itens de Cutias não trazem código de catálogo, então a correspondência foi feita manualmente pelo princípio ativo e pela dose do item simples. Códigos usados: AAS 100 mg 267502; ácido fólico 5 mg 267503; albendazol 400 mg 267506; amoxicilina 500 mg 271089; azitromicina 500 mg 267140; captopril 25 mg 267613; metformina 850 mg 267691; dipirona 500 mg 267203; losartana 50 mg 268856; omeprazol 20 mg 267712; paracetamol 500 mg 267778; hidroclorotiazida 25 mg 267674.
- **Método**:
  1. Mantêm-se só os registros com unidade de fornecimento COMPR ou CAPS, capacidade 0 (preço por unidade) e preço maior que 0.
  2. Os outliers são removidos pela regra de Tukey: ficam fora os valores abaixo de Q1 − 1,5·IQR ou acima de Q3 + 1,5·IQR.
  3. Calculam-se a mediana, o P25 e o P75. A mediana só do AP é informada à parte, mas tem n = 1 a 3.
- **Ressalva importante**: o pregão de medicamentos de Cutias (PE 02/2025, `34925198000136-1-000005/2025`, 350 itens) está **"Suspenso"**. O orçamento é sigiloso e **não há preço homologado publicado**. A tabela compara a **quantidade de Cutias** com a referência regional e dá um *valor esperado* (quantidade × mediana ou × P75). Não é uma comparação com preço praticado.
- **Equipamentos**: busca por PDM em todo o Brasil (`tipo=codigoPdm&codigo=6960` para esfigmomanômetro e `12670` para termômetro clínico), de 2025-01-01 a 2026-12-17, com filtro textual descrito na coluna `filtro_referencia`. Compara com o preço homologado em Cutias no PE `34925198000136-1-000010/2026`. As especificações de Cutias podem ser diferentes das do catálogo. Trate o resultado como **indício para análise**, não como prova de sobrepreço.

## 5. O que não deu certo
- **Busca textual do PNCP** (`https://pncp.gov.br/api/search/`): "Empty reply from server" pelo proxy. Não foi usada.
- **Contratos e atas do FMS**: nada no PNCP. As compras do FMS, se existirem, não estão publicadas lá.
- **Pregões de 2023 e 2024** (equipamentos, combustíveis, merenda): estão "Em andamento" e sem resultados no PNCP.
- **CEIS/CNEP**: a API do Portal da Transparência (`api.portaldatransparencia.gov.br`) exige uma chave gratuita (`chave-api-dados`). Não foi consultada.
- **Dados pessoais**: todos os fornecedores com resultado são PJ, então nenhum CPF foi gravado. Os scripts mascaram CPF (`***.xxx.xxx-**`) se aparecer algum PF. Alguns CNPJs de empresário individual têm nome de pessoa na razão social, como DARKLE R ARAUJO. Esse dado é público, de CNPJ.
