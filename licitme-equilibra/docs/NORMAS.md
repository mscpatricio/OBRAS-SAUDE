# NORMAS — base curada (M8)

**Regra inegociável 2: a IA nunca inventa norma.** Toda citação legal, de acórdão ou de índice que
aparece num dossiê vem das tabelas `normas`, `indices`, `ccts`, `aliquotas_tributarias`,
`faixas_jornada` e `parametros_legais`. O redator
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

Para a demonstração com a **IA simulada**, os textos fixos citam códigos que precisam estar
cadastrados e conferidos. P2: `CF-ART-37-XXI`, `L14133-ART-6-LIX`, `L14133-ART-92-V`,
`L14133-ART-131-PU`, `L14133-ART-135` e `IN05-2017`. P3 e P4 (Fase 6) usam também
`L14133-ART-124-II-D`, `L14133-ART-134`, `EC-141-2026` e `LC214-2025-ART-373-377`. O P5 (reajuste)
usa `CF-ART-37-XXI`, `L14133-ART-131-PU`, `L14133-ART-6-LVIII`, `L14133-ART-25-P7`,
`L14133-ART-136-I` e `L10192-2001-ART-3`. São só **códigos de demonstração**: o teor de cada
dispositivo é de quem cadastra e confere.

**Atenção:** `L14133-ART-136-I` (registro do reajuste por apostila) e `L10192-2001-ART-3`
(periodicidade anual do reajuste) **não constam da lista de seeds do roteiro**. Foram usados nos
textos de demonstração do P5 porque a minuta de apostilamento precisa de fundamento; a decisão de
cadastrá-los, e a conferência da existência e do teor na fonte oficial, são do responsável técnico.
Se não forem cadastrados, a redação real simplesmente não os cita (a IA só recebe a lista permitida).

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

## Parâmetros numéricos dos módulos 6x1 e tributário (Fase 6)

Além das normas, o motor lê da base curada os números abaixo. Vale a mesma regra: **o sistema
não traz nenhum valor pronto**; cadastra-se com a fonte, só entra em cálculo depois de
**conferido** (quem e quando), e qualquer alteração desfaz a conferência. Todos consultam;
admin e analista cadastram e conferem. Cada operação fica no log.

| Tela | Tabela | O que guarda | Quem usa |
|---|---|---|---|
| **Base curada → Alíquotas** | `aliquotas_tributarias` | Alíquota (%) por tributo (ISS, PIS, Cofins, CBS, IBS), ano e, se for o caso, município | P4 |
| **Base curada → Jornada e parâmetros legais** | `faixas_jornada` | Por data de início: jornada máxima semanal e dias de trabalho por semana (inclusive a faixa anterior à mudança) | P3 |
| idem | `parametros_legais` | Data de promulgação da mudança de jornada; carência dos terceirizados, em meses; limite semanal de horas extras; prazo de decisão do pedido tributário, em dias | P3 e acompanhamento do P4 |

**Nenhum desses valores foi conferido por quem escreveu o sistema**, e os testes usam números
fictícios. O que o roteiro afirma sobre a EC 141/2026 e a LC 214/2025 (datas, jornadas, prazos,
alíquotas) precisa ser lido na fonte oficial por alguém da equipe antes de entrar aqui.

Um cálculo guarda a impressão digital dos parâmetros que usou: se um deles for alterado ou
desconferido depois, o cálculo tem de ser refeito e a auditoria reprova o dossiê até lá.
