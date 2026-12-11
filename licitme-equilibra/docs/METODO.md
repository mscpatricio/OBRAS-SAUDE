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
| 2.1 Planilha IN 05/2017 | `planilha_in05.py` | Fase 2 |
| 2.2 Repactuação | `repactuacao.py` | Fase 2 |
| 2.3 Dimensionamento 6x1 → 5x2 | `dimensionamento_6x1.py` | Fase 2 |
| 2.4 Tributário IBS/CBS | `tributario.py` | Fase 2 |
| 2.5 Reajuste por índice | `reajuste.py` | Fase 2 |
| 2.6 Desconto do que já foi pago | (em 2.2/2.5) | Fase 2 |
| 2.7 Prazos | `prazos.py` | **Implementada na Fase 1** (a fila de produção depende dela) |
| 2.8 Estimativa do Raio-X | `estimativa_raiox.py` | Fase 2/5 |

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
