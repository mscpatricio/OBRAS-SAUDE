# Dados reais e públicos de Cutias (AP) – levantamento para a demonstração

Extração: 17/12/2026. Só dados abertos e agregados, sem login, sem captcha, sem dados nominais.
Arquivos em `dados/reais/<fonte>/`, cada pasta com `FONTES.md` (URL, parâmetros, ressalvas) e os brutos em `raw/`.

## Identificação
| Item | Valor | Fonte |
|---|---|---|
| Código IBGE / DATASUS | 1600212 / 160021 | IBGE |
| CNPJ Prefeitura | 34.925.198/0001-36 | PNCP |
| CNPJ Fundo Municipal de Saúde | 12.008.067/0001-51 | PNCP / FNS |

## O que existe (e serve à apresentação)

### Território e população – `ibge/`
- Censo 2022: **4.461 hab.** (2.291 H / 2.170 M); urbana 2.833, rural 1.628; **1.156 domicílios** (3,83 morador/dom.).
- Cor/raça: parda 3.480, branca 595, preta 381, amarela 4.
- Estimativas 2024–2026: 4.725 / 4.723 / 4.722. (Estimativas 2011–2021 superestimadas – não usar.)
- Área 2.179,114 km²; densidade 2,05 hab/km²; PIB per capita 2023 R$ 25.859,56.
- Limite municipal em GeoJSON (para o mapa).

### Rede – `cnes/`
- 14 estabelecimentos (12 ativos), todos de gestão municipal: 3 UBS (Américo Coelho Pereira, Gurupora, Livramento do Pacuí), postos ribeirinhos, odonto móvel, CAF, Vigilância, Academia da Saúde. 13 com coordenadas.
- 6 equipes: 2 eSF, 2 eSB, 2 eMulti. 159 profissionais (20 ACS, 8 ACE, 4 médicos, 12 enfermeiros, 4 dentistas, 46 téc./aux. enfermagem). Sem leitos.
- Achado de qualidade: cada eMulti tem só 1 profissional (atendente de farmácia) no CNES.

### APS – `aps/`
- Cadastro individual (abr/2025, última competência pública): **5.476** (eSF I 3.566; eSF II 1.910) – acima da população oficial (possíveis duplicidades/desatualização).
- Cobertura APS 09/2026: 148,21%; ACS 100% (19); saúde bucal 100%.
- Novo cofinanciamento (vínculo e qualidade): classificação **"BOM"** em todas as parcelas 05/2024–12/2026.
- Previne 2023-Q3 (último com ISF 8,81): pré-natal 33%, sífilis/HIV 84%, odonto gestante 82%, citopatológico 58%, vacinação 87%, hipertensão 47%, diabetes 18%.
- Produção mensal por tipo 2019–10/2026; por categoria e condição avaliada 2023–2026.

### Financiamento – `fns/`, `siops/`
- Repasses FNS (R$): 2019 2,75 mi · 2020 2,98 mi · 2021 2,63 mi · 2022 4,47 mi · 2023 3,67 mi · 2024 4,35 mi · 2025 7,71 mi · 2026 (até 17/12) 12,16 mi. Por bloco/ação e mensal.
- % receita própria aplicada em saúde (mín. 15%): 2019 15,98 · 2020 15,43 · 2021 15,12 · 2022 15,75 · 2023 16,14 · 2024 15,78 · 2025 23,30 · 2026 (5º bim) 15,61. → margem estreita sobre o mínimo legal em vários anos.
- DigiSUS: PMS 2026–2029 aprovado; **RAG 2025 "Não Aprovado"; RDQAs e RAG 2024 "Não Iniciados"** → alerta forte de prestação de contas.

### Nascimentos, óbitos, vigilância – `sinasc/`, `sim/`, `sinan/`, `malaria/`, `vacinacao/`, `sih_sia/`
- Nascidos vivos: 117 (2021) · 101 · 114 · 99 · 86 (2025) · 54 (2026 parcial). Mães adolescentes 22/86 em 2025.
- Óbitos: 10 (2021) → 23 (2025); 8 por causas externas em 2025. Óbitos infantis 0–3/ano. Maternos: 2013, 2018, 2020.
- **Vacinação – queda forte 2021→2022** (último ano no TabNet): Penta 106%→45%, BCG 91%→70%, Pólio 43%, Febre amarela 43%.
- SINAN: dengue 10 prováveis (2024); TB 1–3/ano; hanseníase 5 no total; sífilis em gestante 13 e congênita 6 no total; animais peçonhentos 20–42/ano.
- Malária: autóctones 4 (2017), 14 (2018), 7 (2019); fora da lista de risco 2024 (inferência: zero em 2022–2024). Comparação AP: Calçoene 2.444, Oiapoque 1.131 (2024).
- Internações (SIH, residentes): 113–164/ano; ~metade gravidez/parto.
- Produção ambulatorial (SIA): 10.350 (2015) → 3.410 (2025); **sem registro 2018–2020** (lacuna de dado).

### Compras – `compras/`
- PNCP: 26 compras publicadas (2023–2026), 1 ata, **nenhum contrato publicado**; FMS sem nenhuma publicação.
- Preço pago × mediana nacional (PE 10/2026, equipamentos de UBS): termômetro infravermelho +180%, esfigmomanômetro infantil +181%, obeso +126%, adulto +43%. **Apresentar como indício para análise** (especificações podem diferir), nunca como sobrepreço comprovado.
- Medicamentos: pregão 2025 suspenso, sem preço; referência Norte (mediana, P25–P75) para 12 itens.

## O que NÃO é público (fica sintético e marcado "DEMONSTRAÇÃO")
- Listas nominais (gestantes, crônicos, faltosos), microáreas e domicílios → só no PEC do município.
- Malária por mês/espécie (só por pedido formal – Nota Informativa nº 10/2026-CGEMA).
- Cobertura vacinal 2023+ (só painel interativo do MS).
- Indicadores do novo cofinanciamento por indicador/equipe; cadastro após abr/2025.
- Estoque da farmácia, folha, frota, contabilidade detalhada, contratos (não publicados no PNCP).
- CEIS/CNEP (exige chave gratuita do Portal da Transparência).

## Ressalvas gerais
Dados de 2026 são preliminares/parciais. SIH/SIA por ano de processamento. Coberturas >100% por denominador pequeno. Indicadores do SIOPS 2018–2025 (6º bim.) com falhas do sistema antigo – usar o 3.2.
