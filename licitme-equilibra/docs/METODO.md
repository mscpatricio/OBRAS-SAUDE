# MÉTODO — regras do motor de cálculo (M2)

Este documento é a referência do pacote `app/motor/`. A primeira parte reproduz, sem alteração,
as regras da seção 5 (M2) do roteiro-mestre (`docs/ROTEIRO-MESTRE.md`). A segunda registra o que
já está implementado e as decisões de interpretação tomadas — cada decisão nova entra aqui antes
de entrar no código.

Princípios que valem para todo o motor:

- **A IA nunca calcula.** Todo número sai deste pacote, em Python puro, com `Decimal`, testado.
- **Arredondamento** `ROUND_HALF_UP` com 2 casas, **só na saída**.
- **Rastreabilidade:** cada número aponta para sua origem — documento + página + campo extraído,
  parâmetro da base curada, ou fórmula.
- **Parâmetros legais** (jornadas, alíquotas, índices, prazos) vêm da base curada, com fonte e data
  de conferência. O motor não embute norma.
- O motor não acessa banco, rede nem IA: recebe dados, devolve dados.

---

## Parte 1 — Regras (transcrição da seção 5 · M2 do roteiro)

### M2 · Motor de cálculo (Python puro, `Decimal`, arredondamento ROUND_HALF_UP com 2 casas só na saída)

**2.1 Planilha IN 05/2017** (`planilha_in05.py`)
- Recalcula os módulos 1 a 6 por posto a partir dos parâmetros. Percentuais de encargos, provisões e reposição vêm da planilha original do cliente (manter a proposta), salvo itens alterados por lei ou CCT.
- Saída: custo mensal por empregado, por posto e total do contrato, e a árvore de origem de cada célula.

**2.2 Repactuação** (`repactuacao.py`)
- Entrada: planilha vigente + CCT nova.
- Só variam os itens afetados pela CCT (pisos, benefícios e reflexos). Os demais ficam como na proposta.
- Calcula o acréscimo mensal, o anual e o retroativo desde a data-base da CCT até a data provável do aditivo.
- Verifica o interregno mínimo de 1 ano (da data da proposta ou da última repactuação) e alerta se não foi cumprido.

**2.3 Dimensionamento 6x1 → 5x2** (`dimensionamento_6x1.py`)
- Parâmetros da base curada (editáveis): jornada máxima semanal por período de transição (44 h, 42 h, 40 h e as datas de vigência de cada uma), dias de trabalho por semana (5), regra especial para terceirizados do poder público (prazo de 12 meses após a promulgação).
- Para cada posto: `trabalhadores_necessarios = max(horas_cobertura_semana / jornada_maxima, dias_cobertura_semana / 5)`.
- Acréscimo de força de trabalho = `trabalhadores_necessarios − trabalhadores_atuais`; custo = acréscimo × custo mensal por empregado (2.1).
- Cenário alternativo: cobertura por horas extras (adicional da CCT ou 50%), apenas para comparação. O dossiê adota o cenário de menor custo **que respeite a nova jornada**, e a nota técnica explica a escolha.
- Postos em 12x36 ou em outra escala sem mudança: marcar “sem impacto” e não pedir nada.
- Gera a tabela posto a posto: escala atual, escala nova, trabalhadores antes e depois, custo antes e depois.

**2.4 Tributário IBS/CBS** (`tributario.py`)
- Carga efetiva antes: ISS + PIS + Cofins conforme o regime do cliente e o que consta na planilha da proposta.
- Carga efetiva depois: CBS + IBS do ano de referência da transição (tabela `aliquotas_tributarias`) **menos** os créditos sobre insumos tributados (materiais, equipamentos, serviços de terceiros). Folha de salários não gera crédito.
- Ajuste do preço = diferença de carga efetiva aplicada sobre a base. O resultado pode ser positivo ou negativo: o sistema mostra os dois casos e nunca esconde redução.
- **Todas as alíquotas são parâmetros da base curada, com fonte e data de conferência.** Se o ano de referência não tiver alíquota cadastrada, o cálculo para e pede cadastro.

**2.5 Reajuste por índice** (`reajuste.py`)
- `valor_novo = valor_atual × (indice_final / indice_inicial)`, com data-base vinculada à data do orçamento estimado ou à data prevista no contrato.
- Verifica a anualidade e calcula o retroativo.

**2.6 Desconto do que já foi pago**
- Em revisão por fato extraordinário, desconta a parcela da variação já coberta por reajuste ou repactuação concedidos (sem duplicidade). Mostrar o desconto numa linha própria da memória de cálculo.

**2.7 Prazos** (`prazos.py`)
- Data-limite de protocolo = véspera do fim da vigência ou da assinatura prevista da prorrogação, o que vier antes. Alertas de 90, 60 e 30 dias.
- Prazo de decisão do órgão para pedidos tributários: 90 dias (LC 214/2025, art. 376, § 1º), contado do protocolo.

**2.8 Estimativa do Raio-X** (`estimativa_raiox.py`)
- Com dados mínimos (valor mensal, número e escala de postos, data da CCT, índice), estima faixas (mínimo, provável, máximo) do acréscimo por instrumento. Rotular sempre como **estimativa**.

---

## Parte 2 — Situação da implementação

| Regra | Módulo | Situação |
|---|---|---|
| — Peças comuns | `base.py` | **Implementado** (origem, memória de cálculo, arredondamento, períodos) |
| 2.1 Planilha IN 05/2017 | `planilha_in05.py` | **Implementada** |
| 2.2 Repactuação | `repactuacao.py` | **Implementada** |
| 2.3 Dimensionamento 6x1 → 5x2 | `dimensionamento_6x1.py` | **Implementada**; em produção no P3 (Fase 6) |
| 2.4 Tributário IBS/CBS | `tributario.py` | **Implementada**; em produção no P4 (Fase 6) |
| 2.5 Reajuste por índice | `reajuste.py` | **Implementada** |
| 2.6 Desconto do que já foi pago | `desconto.py` | **Implementada** |
| 2.7 Prazos | `prazos.py` | **Implementada** (Fase 1) |
| 2.8 Estimativa do Raio-X | `estimativa_raiox.py` | **Implementada** (Fase 5) |
| — Honorários (roteiro, M7.5) | `honorarios.py` | **Implementado** (Fase 5): êxito em parcelas e comissões |

Testes em `tests/motor/`, um arquivo por módulo. Cada caso da seção 7 do roteiro tem o resultado
esperado calculado à mão e escrito no comentário do teste. Cobertura de `app/motor/`: 100% de
linhas e desvios (mínimo exigido: 95%).

| Caso da seção 7 | Teste |
|---|---|
| 1. Repactuação simples | `test_repactuacao.py::test_repactuacao_simples_10_serventes` |
| 2. 6x1 → 5x2 | `test_dimensionamento_6x1.py::test_portaria_6x1_com_jornada_de_42_horas` |
| 3. 12x36 sem impacto | `test_dimensionamento_6x1.py::test_posto_12x36_fica_sem_impacto` |
| 4. Tributário com crédito | `test_tributario.py::test_credito_incide_so_sobre_os_insumos_tributados` |
| 5. Reajuste IPCA | `test_reajuste.py::test_reajuste_ipca_anualidade_e_retroativo` |
| 6. Desconto de índice | `test_desconto.py::test_so_o_excedente_e_pedido` |
| 7. Prazos | `test_prazos.py` |
| 8. Arredondamento | `test_planilha_in05.py::test_arredondamento_37_postos_soma_igual_ao_total` |

Para ver uma memória de cálculo completa: `python -m app.motor.demonstracao` (caso fictício).

**Todos os números usados nos testes e na demonstração são fictícios** — percentuais de encargos,
alíquotas de CBS/IBS, jornadas da transição, números-índice. Servem para conferir a aritmética.
Os valores reais entram pela planilha do cliente e pela base curada conferida.

### Como a rastreabilidade funciona (`base.py`)

1. Nenhum número entra no motor "solto". Toda entrada é um `Valor` (número + `Origem`) ou uma
   `Data` (data + `Origem`). `float` é recusado.
2. Há quatro tipos de origem:
   - **documento** — documento do caso, página e campo extraído;
   - **base curada** — tabela, chave, fonte e data de conferência. **Parâmetro sem data de
     conferência é recusado**: o motor não calcula com norma, índice ou alíquota não conferidos;
   - **fórmula** — a expressão e os códigos das linhas da memória que ela usa;
   - **premissa** — dado que o analista assume e que não está em documento nem na base curada
     (ex.: a data provável do aditivo, a data de referência do dimensionamento). O roteiro lista
     as três primeiras; a quarta foi acrescentada porque o retroativo depende de uma data futura
     que nenhum documento traz.
     Na memória ela aparece marcada como "premissa do analista".
3. Cada cálculo devolve a **memória de cálculo**: lista ordenada de linhas (código, descrição,
   valor exato, unidade, origem). Uma fórmula só pode citar linhas anteriores, então a memória é
   sempre uma árvore fechada. `conferir_memoria` prova isso e `origens_primarias(memoria, código)`
   devolve os dados de documento, base curada e premissa de que um número depende.
4. `para_json` converte qualquer resultado para gravação em `calculos.saida_json`, com `Decimal`
   como texto (sem perda). `VERSAO_MOTOR` é gravada junto e muda quando uma regra muda.
5. As contas rodam sempre com 28 algarismos significativos, qualquer que seja a configuração
   decimal do processo (`com_contexto_do_motor`).

### Decisões de interpretação — arredondamento e períodos

1. **Arredondamento só na saída.** Os itens e módulos são mantidos exatos. Arredonda-se o custo
   mensal **por empregado** (2 casas, meio para cima). O custo do posto é esse valor × quantidade
   e o total do contrato é a soma dos postos. Como o total é soma de parcelas já arredondadas, a
   planilha fecha ao centavo (caso 8 da seção 7). Arredondar apenas o total exato daria outro
   número — o teste mostra a diferença.
2. As linhas de item exibidas na planilha são arredondadas uma a uma para leitura; a soma delas
   pode diferir em centavos do custo por empregado, que é o arredondamento do valor exato.
3. **Retroativo** = acréscimo mensal × meses, do início dos efeitos (inclusive) até a data
   provável do aditivo (exclusive). Meses = meses completos + dias restantes ÷ 30 (mês comercial).
   Se o aditivo é anterior ao início dos efeitos, o retroativo é zero.
4. **Anual** = mensal × 12.

### Decisões de interpretação — regra 2.1 (planilha)

1. O motor **não embute percentual nenhum**. Cada item é `parcela fixa + percentual × soma das
   bases`, com os valores lidos da planilha do cliente. As bases são itens ou módulos já
   calculados (`M1`, `M2.1`, `M2.2`, `M2.3`, `M2`, `M3`, `M4.1`, `M4.2`, `M4`, `M5`); um item não
   pode incidir sobre o que vem depois dele.
2. Vale-transporte é `custo − 6% do salário`, com piso zero (`piso_zero`).
3. Custos indiretos e lucro são itens do grupo 6 com as bases que a proposta usar.
4. **Tributos por dentro:** `preço = custo sem tributos ÷ (1 − soma das alíquotas)`.
5. A unidade de preço é o **empregado**: `quantidade` é sempre o número de empregados daquela
   função, mesmo quando o contrato fala em postos (ex.: 2 postos 12x36 com 4 vigilantes cada =
   quantidade 8).
6. Se o valor por empregado do contrato for informado, o motor compara com o recálculo e alerta
   quando não coincidem — sinal de parâmetro lido errado ou de planilha com regra não modelada.

### Base de incidência e regravação do cálculo (`incidencia.py`, `serial.py` — motor 0.3.0)

Peças acrescentadas na Fase 4 para ligar a planilha lida do documento ao motor:

1. **A planilha do cliente não diz sobre o que cada percentual incide.** `incidencia.py` testa as
   bases acumuladas usuais da IN 05/2017 (módulo 1; módulo 1 + submódulo 2.1; e assim por diante,
   na ordem em que os módulos se formam) e propõe a primeira que reproduz o valor impresso, ao
   centavo. É conferência aritmética, não regra legal: a proposta sempre passa pela tela do
   analista.
2. Cada rubrica tem uma **forma**: valor fixo, percentual sobre a base, ou fixo + percentual.
   Rubrica cujo valor nenhuma base reproduz (ex.: vale-transporte líquido do desconto) fica sem
   proposta e o analista informa como ela se calcula.
3. **A planilha recalculada tem de fechar com o valor contratado.** Se a planilha "antes"
   reconstruída não bate com o documento, o cálculo não é concluído — é sinal de base errada
   ou de regra não modelada.
4. `serial.py` grava a entrada e o resultado do cálculo em JSON, com `Decimal` como texto, e os
   lê de volta sem perda. A auditoria usa isso para **refazer o cálculo com a entrada gravada** e
   conferir que o resultado guardado é o que o motor produz.
5. O cálculo guarda a versão do motor (`VERSAO_MOTOR`). Mudou o motor, o cálculo antigo é
   reprovado na auditoria até ser refeito. **A Fase 6 levou o motor a 0.4.0** (`serial.py`
   passou a gravar e ler também os resultados do 6x1 e do tributário): cálculos de P2 gravados
   com a 0.3.0 precisam ser refeitos antes de nova auditoria.

### Decisões de interpretação — regra 2.2 (repactuação)

1. A CCT entra como lista de **alterações** (novo valor ou percentual de um item, identificado
   pela `chave` do item, opcionalmente só para certas funções) e de **inclusões** (benefício novo).
   A origem de cada novo valor é a CCT (documento, página, cláusula).
2. Os reflexos saem do recálculo: os percentuais da proposta continuam incidindo sobre as novas
   bases. O resultado classifica cada item como alterado pela CCT, incluído pela CCT, reflexo ou
   inalterado.
3. Custos indiretos e lucro (grupo 6) não podem ser alterados por CCT; os valores deles mudam só
   como reflexo.
4. Uma alteração que não atinge nenhum item é erro (chave ou função errada), não é ignorada.
5. **Acréscimo por empregado** = diferença entre os custos por empregado já arredondados.
6. **Interregno:** a data-base da CCT nova deve ser igual ou posterior ao marco anterior + 12
   meses. O marco (data da proposta/orçamento ou data-base da última repactuação) é informado pelo
   analista com a origem. Descumprido, o cálculo **sai com alerta** — a regra pede alerta, não
   bloqueio.
7. CCT que reduz custo dá resultado negativo, com alerta.

### Decisões de interpretação — regra 2.3 (6x1 → 5x2)

1. Os parâmetros vêm em **faixas** da base curada: cada faixa tem data de início, jornada máxima
   semanal e dias de trabalho por semana. A faixa anterior à mudança também é cadastrada (ex.: 44 h
   em 6 dias), de modo que um cálculo com data antiga não aponta impacto.
2. **Carência dos terceirizados:** se a base curada trouxer a data de promulgação e o prazo em
   meses, a nova jornada só é exigida a partir de promulgação + prazo. Antes disso, todos os postos
   ficam "sem impacto" com alerta. *É a minha leitura da "regra especial para terceirizados do
   poder público (prazo de 12 meses após a promulgação)". **Continua por confirmar** com o texto
   da norma: na Fase 6 a data e o prazo passaram a ser dados da base curada, cadastrados e
   conferidos pela equipe, mas a leitura da regra não foi validada por ninguém.*
3. O resultado é **fracionário** (0,2 trabalhador por posto), como no exemplo do roteiro. Não há
   arredondamento para cima.
4. Dimensionam-se os postos 6x1 e 5x2 (um 5x2 de 44 h também é atingido pela redução de jornada).
   12x36 e "outra" ficam sem impacto. Posto cujo efetivo atual já atende também fica sem impacto.
5. O motor recebe, por posto, a quantidade de postos e os **trabalhadores atuais por posto** como
   dados separados. Na Fase 6 os dois são informados pelo analista na tela de cálculo (com
   sugestão a partir do cadastro de postos), e o produto é conferido com a quantidade de
   empregados da planilha da proposta.
6. **Cenário de horas extras** (comparação): horas excedentes por semana × semanas por mês × valor
   da hora × (1 + adicional) × fator de custo. Todos são dados de entrada com origem. Ele "respeita
   a nova jornada" só se (a) os dias de cobertura cabem nos dias de trabalho do efetivo atual —
   hora extra não resolve o sexto dia — e (b) as horas extras por trabalhador ficam dentro do
   limite semanal da base curada. Adota-se o menor custo entre os cenários que respeitam; o motivo
   da escolha vai no resultado para a nota técnica.

### Decisões de interpretação — regra 2.4 (tributário)

1. **Base** = valor mensal do contrato. Carga antes = base × (ISS + PIS + Cofins da proposta).
2. **Depois:** débito = base × soma das alíquotas do ano; crédito = (CBS + IBS do ano) × insumos
   tributados; carga depois = débito − crédito; ajuste = carga depois − carga antes.
3. **Exige os cinco tributos cadastrados para o ano** (ISS, PIS, Cofins, CBS, IBS), ainda que com
   alíquota zero. Motivo: na transição, tributos antigos e novos convivem; se o motor somasse só
   CBS + IBS, um ano com ISS ainda vigente apareceria como redução de carga que não existe.
   Faltando qualquer um, o cálculo para (`AliquotaNaoCadastrada`).
4. Cada componente de custo é classificado como folha, insumo tributado ou outro. **Só insumo
   tributado gera crédito.**
5. O ajuste sai com o sinal que tiver. Redução gera alerta e nunca é zerada.
6. **Simplificação ainda não decidida (o P4 da Fase 6 usa a fórmula como está):** a regra manda
   aplicar a diferença de carga "sobre a base", e é isso que o motor faz. Não foram modelados (a) o fato de ISS/PIS/Cofins serem
   calculados por dentro e CBS/IBS por fora, o que muda a base de cada um; (b) créditos de
   PIS/Cofins no regime não cumulativo; (c) regimes específicos e reduções de alíquota. O
   responsável técnico precisa dizer se a simplificação serve ao dossiê P4 ou se a fórmula deve
   ser refinada.

### Decisões de interpretação — regra 2.5 (reajuste)

1. Valor novo = valor atual × (índice final ÷ índice inicial), arredondado a 2 casas.
2. Os números-índice vêm da base curada. O motor exige o mesmo índice nas duas pontas e a
   competência final posterior à inicial; **não** confere se as competências são as que o contrato
   manda usar (isso varia de contrato para contrato e fica com o analista e o auditor).
3. **Anualidade:** o início dos efeitos deve ser igual ou posterior à data-base + 12 meses.
   Descumprida, sai alerta. Variação do índice com menos de 12 meses também gera alerta.
4. Índice em queda dá resultado negativo, com alerta.

A regra 2.5 está em produção no P5 · Reajuste Expresso: `app/servicos/calculo_reajuste.py` monta a
entrada (valor do contrato, números-índice conferidos da base curada, datas) e as telas impedem
concluir o cálculo com anualidade descumprida ou sem acréscimo. Ver `docs/PRODUCAO.md`, seção 10.

### Decisões de interpretação — regra 2.6 (desconto)

1. Entradas: custo mensal original e atual **dos itens atingidos** pelo fato extraordinário e as
   concessões já feitas sobre esses mesmos itens (em percentual ou em valor mensal).
2. Já concedido = custo original × (fator acumulado − 1) + concessões em valor. Percentuais se
   acumulam por multiplicação (4% e depois 3% = 7,12%).
3. Pedido = máx(0, variação apurada − já concedido). Se as concessões cobrem tudo, o pedido é zero
   com alerta; nunca negativo.
4. O desconto tem linha própria na memória (`DESCONTO`).
5. Cabe ao analista garantir que a concessão descontada incidiu sobre os mesmos itens — o motor
   não tem como saber.

### Decisões de interpretação — regra 2.7 (prazos)

1. **Data-limite** = véspera do fim da vigência; se houver assinatura de prorrogação prevista para
   **antes** do fim da vigência, véspera dessa assinatura. Prorrogação prevista para o próprio dia
   do fim ou depois não altera a data-limite ("o que vier antes").
2. A data prevista da prorrogação é um dado do contrato (`contratos.data_prevista_prorrogacao`),
   informado pelo analista. O roteiro não listava esse campo; ele foi acrescentado porque a regra
   o exige.
3. **Alertas 90/60/30** contam os dias corridos entre hoje e a data-limite (não o fim da vigência):
   até 30 dias, vermelho; até 60, laranja; até 90, amarelo; acima disso, verde; data-limite
   passada, vencido. No próprio dia da data-limite ainda é possível protocolar (vermelho, "vence hoje").
4. **"Hoje"** é a data no fuso `FUSO_HORARIO` (padrão `America/Belem`, o de Macapá), não a do servidor.
5. **Casos de carteira** (P1 e P6) usam a menor data-limite entre os contratos vigentes do cliente.
6. **Prazo de decisão tributária:** protocolo + 90 dias corridos (exclui o dia do protocolo, inclui
   o do vencimento). O número de dias é parâmetro; o valor oficial deve vir da base curada conferida.
7. A checagem "a menos de 5 dias úteis" pertence ao auditor (M4, Fase 4) e depende de calendário de
   feriados — ainda não implementada.

### Decisões de interpretação — regra 2.8 (estimativa do Raio-X)

1. **Nenhuma premissa está no código.** Participação da mão de obra no valor mensal, variação
   esperada da CCT, jornada máxima e dias de trabalho por semana (revisão 6x1) e variação esperada
   do índice chegam como dados, cada um com a sua origem, em três valores: mínimo, provável e
   máximo. No sistema, só admin e analista as definem (`docs/CARTEIRA.md`); começam vazias.
2. **Repactuação** = valor mensal × participação da mão de obra × variação da CCT.
3. **Revisão 6x1** = Σ nos postos em 6x1 de [postos × max(necessários − atuais, 0)] × custo por
   trabalhador. "Necessários por posto" segue a regra 2.3 (o maior entre horas de cobertura ÷
   jornada máxima e dias de cobertura ÷ dias de trabalho). Custo por trabalhador = valor mensal ×
   participação da mão de obra ÷ total de trabalhadores do contrato. Postos em outra escala ficam
   sem impacto.
4. **Reajuste** = valor mensal × variação do índice.
5. O cenário mínimo combina as premissas mínimas; o máximo, as máximas. O total soma os
   instrumentos cabíveis. **Anual = 12 × mensal já arredondado**, para a conta fechar com o que
   está impresso.
6. O resultado carrega o rótulo `ESTIMATIVA`, que o one-pager imprime em destaque. O valor de um
   pedido só sai do cálculo feito com os documentos (regras 2.1 a 2.6).

### Decisões de interpretação — honorários (`honorarios.py`)

O roteiro (M7.5) diz "êxito gerado quando o aditivo é publicado, com parcelas". O restante é
interpretação, a confirmar com a direção:

1. **Êxito** = percentual × (acréscimo mensal concedido × 12) + percentual × retroativo concedido.
2. **Parcelas:** a parte anual é dividida em parcelas iguais; os centavos que sobram da divisão
   ficam na primeira, de modo que a soma fecha. O êxito sobre o retroativo entra inteiro na
   primeira parcela. As demais vencem de mês em mês a partir do primeiro vencimento.
3. Percentual, número de parcelas, limite de parcelas e primeiro vencimento são condições
   comerciais: chegam como dados (do caso ou da configuração). Pedido de parcelas acima do limite
   é erro, não é ajustado.
4. **Comissão** = percentual × valor recebido. Quem recebe e sobre o quê está em
   `docs/CARTEIRA.md`.
5. A memória do êxito (`EX_*`) fica gravada com a cobrança e aparece na tela do caso.

### Como as regras 2.3 e 2.4 entram em produção (Fase 6)

1. **Custo do trabalhador adicional (P3)** = "valor mensal por empregado" da planilha da proposta
   do posto. Um grupo de dimensionamento por posto da planilha.
2. **Sem retroativo** no P3 e no P4: o resultado é o acréscimo (ou ajuste) mensal e anual a partir
   da data de referência. O roteiro não define retroativo para esses produtos.
3. **P4: base = valor mensal da planilha da proposta**; ISS, PIS e Cofins "antes" são os da própria
   planilha. Tributos que a regra 2.4 não cita (ex.: CPRB) ficam fora do cálculo, com alerta.
4. **Resultado sem pedido** (P3 sem impacto; P4 com redução ou neutro) é mostrado e gravado, mas
   não vira dossiê.
5. **Novo BDI (P4):** não é recalculado. O roteiro lista "novo BDI" entre os conteúdos do P4 sem
   fórmula; o dossiê traz o novo valor mensal e uma nota dizendo que o BDI não foi recomposto.
6. Os valores "esperados" que a planilha entregue compara com as fórmulas vêm da memória de
   cálculo do motor, sem arredondamento intermediário: o motor arredonda só o resultado final.
