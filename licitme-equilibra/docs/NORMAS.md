# NORMAS — base curada (M8)

**Regra inegociável 2: a IA nunca inventa norma.** Toda citação legal, de acórdão ou de índice que
aparece num dossiê vem das tabelas `normas`, `indices`, `ccts` e `aliquotas_tributarias`. O redator
recebe a lista permitida; o auditor reprova qualquer citação fora dela.

## Como um item entra na base (tela **Normas**, desde a Fase 4)

1. Uma pessoa da equipe (admin ou analista) localiza o texto na **fonte oficial** (Planalto, DOU,
   portal do TCU, IBGE, FGV, Mediador/MTE, legislação municipal).
2. Cadastra a norma: código (ex.: `L14133-ART-135`), dispositivo como deve aparecer no dossiê,
   resumo do teor, início de vigência (e fim, se houver) e o endereço oficial.
3. Depois de ler o dispositivo na fonte, clica em **Conferir**: ficam gravados quem conferiu e
   quando. Norma sem conferência **não pode ser usada** pelo redator.
4. **Qualquer alteração desfaz a conferência** — é preciso conferir de novo. Também dá para
   retirar a conferência à mão.

O sistema **não traz nenhuma norma pronta**. A tela lista as sugestões do roteiro só pelo nome
do dispositivo, com um atalho para cadastrar; teor, vigência e endereço são de quem cadastra.

No dossiê, a norma entra pelo marcador `{{norma:CODIGO}}`, que vira o texto do campo
"dispositivo". A auditoria reprova norma fora da base, não conferida ou fora de vigência na data
da auditoria. O PDF traz a seção "Normas citadas" com o endereço oficial e a data de conferência.

Para a demonstração com a **IA simulada**, os textos fixos citam seis códigos, que precisam
estar cadastrados e conferidos: `CF-ART-37-XXI`, `L14133-ART-6-LIX`, `L14133-ART-92-V`,
`L14133-ART-131-PU`, `L14133-ART-135` e `IN05-2017`.

## Seeds iniciais a conferir

Lista da seção 5 (M8) do roteiro. **Nenhum item abaixo foi conferido ainda** — nem a existência, nem
a numeração, nem o teor dos dispositivos. A conferência é humana e acontece antes do uso: sem ela,
nenhum dossiê real passa da redação.

| Item | Fonte oficial (URL) | Conferido em | Por |
|---|---|---|---|
| Constituição Federal, art. 37, XXI | | | |
| Lei 14.133/2021, art. 6º, LVIII e LIX | | | |
| Lei 14.133/2021, art. 25, § 7º | | | |
| Lei 14.133/2021, art. 92, V | | | |
| Lei 14.133/2021, art. 124, II, "d" | | | |
| Lei 14.133/2021, art. 131 e parágrafo único | | | |
| Lei 14.133/2021, art. 135 | | | |
| EC 141/2026 (fim da escala 6x1), inclusive o art. 9º e as regras de transição | | | |
| LC 214/2025, arts. 373 a 377 | | | |
| IN SEGES/ME 05/2017 (anexos de planilha de custos) | | | |
| Orientações do TCU: pedido antes da prorrogação | | | |
| Orientações do TCU: desconto da variação já coberta por índice | | | |
| Índices: IPCA, INPC, IGP-M (séries históricas) | | | |
| CCTs do Amapá: asseio e conservação, vigilância, apoio administrativo, saúde | | | |

Parâmetros que o motor vai ler daqui (Fase 2 em diante): jornada máxima semanal por período de
transição e suas datas; prazo dos terceirizados do poder público; alíquotas de ISS, PIS, Cofins,
CBS e IBS por ano e município; prazo de decisão dos pedidos tributários.
