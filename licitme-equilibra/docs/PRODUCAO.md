# PRODUÇÃO — do cálculo ao pacote de entrega (Fase 4 · M2 ligado às telas, M3, M4, M5)

Esta fase cobre o **P2 · Dossiê de Repactuação**. O caminho é sempre o mesmo:

```
Validação de campos → CALCULANDO → REDIGINDO → AUDITANDO → REVISAO_HUMANA → ENTREGUE
                        cálculo      textos     2 auditorias   analista         zip com 4 arquivos
```

Quem faz o quê:

| Etapa | Quem produz | O que a IA faz | O que trava |
|---|---|---|---|
| Cálculo | Motor em Python (`Decimal`) | nada | planilha recalculada tem de fechar com o valor contratado |
| Redação | IA redatora ou o analista | escreve **modelos com marcadores**, sem números | marcador desconhecido, norma fora da base, algarismo solto |
| Auditoria determinística | Python | nada | qualquer achado bloqueante reprova; ninguém dispensa |
| Auditoria de IA | IA auditora | confere coerência do texto com os dados | bloqueante segura o caso até correção ou dispensa justificada |
| Revisão humana | Analista com registro profissional | nada | sem aprovação registrada não há entrega |
| Entrega | Python | nada | o pacote é gerado na aprovação e guardado cifrado |

## 1. Cálculo (`app/servicos/calculo.py`, tela **Cálculo**)

- Entram só **campos validados** do contrato, da planilha da proposta e da CCT nova. A folha de
  pagamento não participa do cálculo da repactuação.
- A planilha do cliente traz percentual e valor, mas não diz sobre o que cada percentual incide.
  O Python (`app/motor/incidencia.py`) testa as bases usuais da IN 05/2017 e **propõe** a que
  reproduz o valor impresso, ao centavo. O analista confere e ajusta na tela; rubrica sem base
  que feche (ex.: vale-transporte) é informada à mão.
- O analista informa, por rubrica alterada pela CCT, o valor novo (piso, benefício), a data
  provável do aditivo e a fonte do interregno.
- O motor recalcula a planilha "antes" e só segue se ela **fechar com o valor contratado**;
  depois calcula a planilha "depois", o acréscimo mensal e anual, o retroativo e a data-limite.
- O cálculo fica gravado com a entrada, o resultado, a memória de cálculo e a versão do motor.
  Cálculo feito com versão antiga do motor é reprovado na auditoria: refaça.
- Diferença entre o valor do contrato no cadastro e o total da planilha vira **alerta** na auditoria.

## 2. Redação (`app/redator/`)

Três textos: **nota técnica**, **requerimento** e **resumo para a diretoria**.

- O texto guardado é um **modelo em Markdown com marcadores**: `{{acrescimo_mensal}}`,
  `{{data_limite}}`, `{{norma:L14133-ART-135}}`. O valor de cada marcador é posto pelo sistema a
  partir do cálculo gravado e do cadastro. A IA nunca vê nem escreve o número final no texto.
- **Nenhum algarismo fora de marcador.** Vale para a IA e para a edição do analista. É a regra
  que faz "adulterar um número no texto" ser pego sempre, sem depender de IA.
- **Norma só por marcador**, e só de norma conferida e em vigor na base curada. O redator
  recebe a lista permitida; fora dela, o texto é recusado.
- A saída da IA é validada pelo mesmo validador da edição humana; se falhar, há uma nova
  tentativa com a mensagem de erro (no máximo 2).
- A **edição do analista é salva mesmo com problema** (é rascunho): a tela mostra o que será
  reprovado e a auditoria determinística é a trava.
- À IA redatora vão: campos validados do contrato, da planilha e da CCT, o catálogo de
  marcadores e a lista de normas permitidas. Não vão folha, CPF nem nomes de empregados.
- Ao concluir o cálculo pela primeira vez, a redação dos três textos começa sozinha.

## 3. Auditoria (`app/auditor/`)

### 3.1 Checagens determinísticas (`checagens.py`) — não se dispensam

| Checagem | Gravidade |
|---|---|
| Marcador desconhecido ou sem valor; algarismo fora de marcador | bloqueante |
| Cálculo gravado diferente do que o motor produz hoje com a mesma entrada; versão antiga do motor | bloqueante |
| Norma citada fora da base, não conferida ou fora de vigência | bloqueante |
| Data-limite de protocolo vencida | bloqueante |
| Data-limite a menos de 5 dias úteis | alerta vermelho |
| Soma dos postos diferente do total; arredondamento divergente em mais de R$ 0,01 | bloqueante |
| Anexo obrigatório faltando (contrato, CCT, planilha da proposta) | bloqueante |
| Impedimento ativo com o órgão | bloqueante |
| Texto faltando; requerimento sem o valor pedido (`{{acrescimo_mensal}}`) | bloqueante |
| Valor do contrato no cadastro diferente do total da planilha | alerta |

Reprovou: o caso **volta sozinho para REDIGINDO** e a IA auditora **nem é chamada**. Corrige-se a
causa e audita-se de novo.

### 3.2 Auditor de IA (`auditor_ia.py`)

Recebe os textos já montados, os dados extraídos validados, os números do motor e a lista de
normas. Não refaz contas: aponta incoerência entre texto e dados. Cada achado traz gravidade
(bloqueante, alerta, sugestão), o trecho e a evidência. Bloqueante segura o caso em AUDITANDO
até o texto ser corrigido ou o analista **dispensar o achado com justificativa escrita**
(20 a 1.000 caracteres), que fica no histórico. Achado determinístico não pode ser dispensado.

## 4. Revisão humana (regra inegociável 3)

- Só **analista com registro profissional** (CRC/Corecon) aprova. O admin não aprova.
- A aprovação exige a **senha de novo**, a chance estimada do pedido (alta, média, baixa — vai
  para o resumo da diretoria) e refaz as checagens determinísticas na hora.
- Ficam gravados nome, registro, data e hora. O caso só vai a ENTREGUE com a aprovação mais
  recente em "aprovado".
- **Devolver** exige dizer o que corrigir (10 a 2.000 caracteres) e leva o caso de volta a
  REDIGINDO, CALCULANDO ou Validação de campos.

## 5. Entregáveis (`app/entregaveis/`)

| Arquivo | Conteúdo |
|---|---|
| `01_Dossie_Protocolo.pdf` | Capa, sumário, requerimento, nota técnica, quadro-resumo do pedido, planilha de custos proposta × repactuada, memória de cálculo, normas citadas, relação de anexos e os anexos (contrato, aditivos, planilha da proposta, CCT), com paginação contínua |
| `02_Planilha_Custos.xlsx` | Abas por posto (proposta e repactuado) **com fórmulas**, Comparativo, Resumo e Memória de Cálculo. Células de entrada destravadas; o resto protegido sem senha, contra alteração acidental |
| `03_Requerimento.docx` | Requerimento editável, para o cliente pôr em papel timbrado e assinar |
| `04_Resumo_Diretoria.pdf` | Uma página: o que se pede, quanto, até quando protocolar, chance estimada |
| `LEIA-ME.txt` | O que é cada arquivo, a data-limite e os resumos sha256 |

- A planilha é conferida de forma independente nos testes: o LibreOffice recalcula as fórmulas e
  o total tem de ser igual ao do motor.
- **Minuta**: antes da aprovação, os quatro arquivos podem ser baixados com a marca "MINUTA",
  gerados na hora. O pacote final só existe depois da aprovação, fica **cifrado no banco** e tem
  o sha256 de cada arquivo registrado.
- A **folha de pagamento nunca vai como anexo**. A capa do dossiê não mostra a data-limite (o PDF
  vai ao órgão); o prazo aparece no resumo da diretoria e no LEIA-ME.
- Só admin e analista baixam minuta e pacote; cada download fica no log.
- O sistema **não envia nada ao cliente**: só registra quando e por qual canal o pacote foi enviado.
- `ENTREGUE` não encerra o caso: ele segue para protocolo e acompanhamento (Fase 5).

## 6. Tarefas em segundo plano

Redação e auditoria rodam fora da requisição (no próprio servidor em desenvolvimento; na fila
RQ em produção). O caso guarda a tarefa em curso, a tela se atualiza sozinha e uma tarefa parada
há mais de 30 minutos é considerada perdida e pode ser refeita. Erro da tarefa aparece na tela.

## 7. Configuração

- `IA_MODELO_REDACAO` (padrão `claude-opus-5-5`) e `IA_MODELO_AUDITORIA` (padrão `claude-sonnet-5-5`).
- Sem `ANTHROPIC_API_KEY`, a **IA simulada** devolve textos fixos escritos para o caso de exemplo
  (`tests/fixtures/respostas_ia/redator.*.json` e `auditor.json`). A tela avisa. Não usar em caso real.
- O PDF usa o WeasyPrint, que precisa de bibliotecas do sistema:
  `apt-get install libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 fonts-dejavu`.
- LibreOffice é opcional: só os testes o usam para recalcular a planilha (pulam se não houver).

## 8. Decisões de interpretação desta fase (a confirmar com o responsável técnico)

1. **Regra do algarismo.** Qualquer dígito fora de marcador reprova. É rígida de propósito:
   número por extenso e nome de norma escrito sem dígitos escapam desta checagem e dependem do
   auditor de IA e da revisão humana.
2. **Menos de 5 dias úteis é alerta, não bloqueio.** O roteiro pede alerta vermelho; bloquear
   impediria justamente o caso mais urgente. Dias úteis contam só sábados e domingos — **não há
   tabela de feriados**.
3. **Dispensa de bloqueante da IA** com justificativa: a IA pode errar; a decisão final é humana
   e fica registrada. Achado determinístico não se dispensa.
4. **Chance estimada** é informada pelo analista na aprovação; o sistema não a calcula.
5. **A base de normas começa vazia.** O sistema lista 13 sugestões do roteiro só pelo nome; teor,
   vigência e endereço oficial são de quem cadastra e confere. Alterar uma norma desfaz a
   conferência. Ver `docs/NORMAS.md`.
6. **Comercial e financeiro não baixam** minuta nem pacote.
7. **Sem volta depois de ENTREGUE** por esta tela: correção posterior ainda não tem fluxo.
8. Não entram nesta fase: logotipo do cliente, modelo de requerimento próprio do órgão, produtos
   além do P2, e o reenvio automático a outro modelo quando a IA recusa a resposta.
