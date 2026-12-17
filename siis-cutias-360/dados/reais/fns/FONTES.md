# FONTES — Repasses fundo a fundo do FNS para Cutias (AP)

Data da extração: 2026-12-17. Dados públicos e agregados. Não foi usado login nem captcha.

## Fonte
Portal "Consulta FNS" (Fundo Nacional de Saúde), consulta consolidada por ente:
https://consultafns.saude.gov.br/#/consolidada

A página usa uma API REST pública e sem autenticação (a mesma chamada que o navegador faz):

1. Entidade e total do ano
   `GET https://consultafns.saude.gov.br/recursos/consulta-consolidada/entidades?count=50&page=1&ano={ANO}&sgUf=AP&coMunicipioIbge=160021`
   -> `raw/fns_ent_{ANO}.json` (2019 a 2026)
2. Detalhe por bloco, grupo, componente e ação, com valores mês a mês
   `GET https://consultafns.saude.gov.br/recursos/consulta-consolidada/detalhe-entidade/?sgUf=AP&coMunicipioIbge=160021&ano={ANO}&cpfCnpj=12008067000151&esferaAdministrativa=MUNICIPAL&municipio=CUTIAS`
   -> `raw/fns_detalhe_{ANO}.json`
3. População usada pelo portal: `GET https://consultafns.saude.gov.br/recursos/populacaoCenso/160021` -> 4.723 (ano 2025)

## Entidade beneficiária
- **FUNDO MUNICIPAL DE SAUDE DE CUTIAS DO ARAGUARI — CNPJ 12.008.067/0001-51**
- É a única entidade de Cutias que aparece na consulta consolidada.

## Arquivos limpos (tidy)
| Arquivo | Conteúdo |
|---|---|
| `fns_repasses_cutias_total_anual.csv` | Total repassado por ano, 2019–2026 (fonte: `entidades`) |
| `fns_repasses_cutias_anual_por_bloco_grupo.csv` | Total por ano × bloco (Manutenção / Estruturação) × grupo (Atenção Primária, MAC, Vigilância, Assist. Farmacêutica, Gestão do SUS, COVID) |
| `fns_repasses_cutias_anual_por_acao.csv` | Total por ano × bloco × grupo × componente × ação/programa |
| `fns_repasses_cutias_mensal_long.csv` | Formato longo, uma linha por ação × mês com valor diferente de zero (competência AAAA-MM = mês do pagamento) |

Os valores estão em R$ nominais. A soma por ação confere com o total de `entidades` em todos os anos que têm detalhe.

## Totais por ano (R$)
2019: 2.752.519,40 · 2020: 2.981.816,91 · 2021: 2.630.010,31 · 2022: 4.468.499,96 · 2023: 3.668.308,41 · 2024: 4.345.810,42 · 2025: 7.707.530,78 · 2026 (até 17/12/2026): 12.164.850,12

## Ressalvas
- **2022: o detalhamento por bloco NÃO está disponível.** O endpoint `detalhe-entidade` devolve HTTP 500 (NumberFormatException) para 2022, mesmo com todos os parâmetros que o portal envia. O erro foi guardado em `raw/fns_detalhe_2022_ERRO500.html`. Para 2022 só existe o total anual.
- 2026 é parcial: inclui os pagamentos feitos até a data da extração.
- Os valores são do mês do pagamento pelo FNS, não da competência do serviço.
- Os repasses do bloco "Estruturação" (investimento) variam muito de um ano para outro: 2025 = R$ 1.772.457 e 2026 = R$ 2.998.803. Isso explica parte do salto nos totais de 2025 e 2026.
- Há valores negativos ou descontos em algumas ações. Eles foram mantidos como vieram.
