# CARTEIRA — radar, comercial, acompanhamento, financeiro e Gestão Contínua (Fase 5)

O que acontece **antes** do dossiê (achar o contrato, conversar com o prospect) e **depois** dele
(protocolo, decisão, aditivo, cobrança, vigilância da carteira). Regras do roteiro: M6, M7 (telas
de carteira, comercial, financeiro, base curada e indicadores) e 2.8.

As sete regras inegociáveis continuam valendo aqui. Em especial:

- **A IA não participa de nada nesta fase.** Estimativa, êxito, parcelas, comissões e indicadores
  saem de Python com `Decimal` (regra 1). Não há chamada de IA em radar, comercial ou financeiro.
- **Nenhuma norma, índice, CCT ou premissa vem pronta no sistema.** Uma pessoa cadastra com a
  fonte, outra conferência libera o uso (regra 2). O one-pager só cita norma conferida e vigente.
- **Cada número aponta a origem** (regra 4): a memória do Raio-X e a da cobrança do êxito ficam
  gravadas e aparecem na tela.
- **Conflito de interesse** (regra 5): o caso aberto pela rotina diária passa pela mesma checagem
  de qualquer caso; com impedimento, não abre.
- **Prazo** (regra 6): radar, prospect, carteira, one-pager e relatório mostram a data-limite.
- **LGPD** (regra 7): alertas, one-pager e relatório não levam dado pessoal de empregado.

## 1. Radar do PNCP (`app/radar/pncp.py`, tela **Radar**)

### O que a API permite — e o que isso muda

A API pública de consulta do PNCP (`https://pncp.gov.br/api/consulta`) lista contratos por
**órgão e período**. **Não existe consulta por CNPJ do fornecedor.** O roteiro pede "contratos
por CNPJ do fornecedor e por órgão"; o radar entrega isso assim:

1. na tela Radar, marca-se quais órgãos são **monitorados** (o órgão precisa ter CNPJ);
2. a sincronização baixa os contratos desses órgãos para a tabela `contratos_pncp` — na primeira
   vez, os publicados nos últimos `PNCP_DIAS_INICIAIS` dias (padrão e máximo: 365); depois, os
   atualizados desde a última sincronização, com 3 dias de sobreposição;
3. a busca por CNPJ do fornecedor é feita **nessa cópia local**.

**Consequência:** o radar só enxerga contratos de órgãos monitorados. Um contrato do prospect com
um órgão fora da lista não aparece. Para prospectar um fornecedor é preciso monitorar os órgãos
onde ele atua.

Limites da API conferidos em 11/12/2026: janela de até 365 dias por consulta (acima disso, 422),
página de até 500 registros, resposta 204 quando não há nada e respostas lentas (10 s ou mais).
O cliente tenta 3 vezes em erro de rede, 429 ou 5xx; se a consulta de um órgão falha, **nada daquele
órgão é gravado** e a data da última sincronização não avança.

**Validação com a API real (11/12/2026, dados públicos).** Sincronização completa de um órgão
municipal pequeno: 22 contratos gravados na primeira rodada, nenhum repetido na segunda, busca por
fornecedor com vigência e valor corretos. Leitura de 3.116 contratos de um órgão federal grande em
100 dias: nenhum registro recusado, em cerca de 7 minutos. Nessa mesma janela, a consulta de
*atualizações* devolveu **erro 500** depois de 50 s — com janelas de 10 dias, respondeu. Por isso,
quando uma janela não responde depois das 3 tentativas, o radar **divide a janela ao meio** e tenta
cada metade, até janelas de um dia; só então desiste do órgão. Nenhum registro é repetido na divisão.

### Respostas gravadas (`PNCP_MODO=gravado`)

Para desenvolver e testar sem depender do PNCP, o radar lê arquivos
`tests/fixtures/pncp/contratos_<CNPJ do órgão>.json`. São **dados fictícios no formato real da
API** (órgãos, fornecedores e contratos inventados). A tela avisa "PNCP simulado". Em
`AMBIENTE=producao` o modo gravado é recusado na partida.

A consulta real (`PNCP_MODO=api`) usa o mesmo código, trocando só a fonte. O formato foi conferido
contra a API em 11/12/2026, mas **a sincronização real não faz parte dos testes automatizados** —
ver "Pendências".

### Do publicado à carteira

- **Prospectar:** abre (ou localiza) o prospect do fornecedor. Só pessoa jurídica com CNPJ válido.
- **Importar para a carteira:** disponível quando o fornecedor já é cliente. Copia número, objeto,
  vigência e o identificador do PNCP (`contratos.id_pncp`); categoria, esfera e valor mensal são
  informados por quem importa. O PNCP **não publica o valor mensal**: a tela propõe valor global ÷
  meses de vigência só como ponto de partida. O órgão é localizado pelo CNPJ (ou criado).
- Registro defeituoso na resposta (sem fornecedor, sem número de controle) é ignorado e contado.

## 2. Comercial (`app/servicos/comercial.py`, tela **Comercial**)

Funil: `prospectado → Raio-X enviado → proposta enviada → fechado` (ou `perdido`, com motivo; um
perdido pode ser reaberto). "Raio-X enviado" exige um Raio-X gerado. **Fechar** cadastra o cliente
(ou liga ao já cadastrado pelo CNPJ) e leva à tela dele, onde os contratos publicados aparecem
para importação.

### Raio-X (regra 2.8) e o one-pager

O Raio-X estima, para **um** contrato, a faixa (mínimo, provável, máximo) do acréscimo mensal por
instrumento — repactuação pela CCT nova, revisão pelo fim da escala 6x1 e reajuste por índice. As
fórmulas estão em `docs/METODO.md` (2.8).

- **Premissas são dados, com dono.** Participação da mão de obra, variação esperada da CCT,
  jornada e dias depois do fim da 6x1, variação esperada do índice: **o sistema não traz nenhuma
  pronta**. Só admin ou analista definem, com justificativa; o comercial usa, não altera. Sem as
  premissas de um instrumento, ele fica fora do Raio-X; sem nenhuma, o Raio-X não é gerado.
- Alterar uma premissa não muda os Raios-X já gerados: cada um guarda a entrada, as premissas
  usadas (com quem definiu) e a memória de cálculo.
- O 6x1 só é estimado se o comercial informar os grupos de postos (função, escala, postos,
  trabalhadores por posto, cobertura). Postos em 12x36 ou 5x2 entram sem impacto.
- **O one-pager sempre sai rotulado como ESTIMATIVA**, cabe em uma página (se não couber, é
  recusado em vez de cortado), traz a data-limite de protocolo e lista as premissas usadas.
  Referência legal só aparece se a norma estiver na base curada, conferida e vigente
  (repactuação → `L14133-ART-135`; 6x1 → `L14133-ART-124-II-D`; reajuste → `L14133-ART-25-P7` e
  `L14133-ART-92-V`; prazo → `L14133-ART-131-PU`). Com a base vazia, o one-pager não cita lei.
- Cada download do one-pager fica no log.

## 3. Depois da entrega (`app/servicos/acompanhamento.py`, página do caso)

| Passo | De → para | Quem | O que se registra |
|---|---|---|---|
| Protocolo | Entregue → Protocolado | admin, analista | data e número; se a data passa da data-limite, o sistema registra e avisa |
| Diligência | Protocolado ⇄ Em diligência | admin, analista | ida e volta |
| Decisão | Protocolado → Deferido / Deferido em parte / Indeferido | admin, analista | data, acréscimo mensal concedido, retroativo |
| Aditivo | Deferido (ou em parte) → Aditivo publicado | admin, analista | data do aditivo, valores do aditivo → **gera a cobrança do êxito** |
| Confirmação | Aditivo publicado → Êxito cobrado | admin, financeiro | o financeiro confirma que a cobrança foi enviada |

Decisões de interpretação:

1. **Deferido** concede exatamente o valor pedido; se o órgão concedeu menos, é **deferido em
   parte** (valor menor que o pedido). Indeferido não tem valor.
2. O aditivo pode trazer valores diferentes dos da decisão: o que vale para a cobrança é o
   que consta do **aditivo**, e o sistema não limita esse valor ao pedido.
3. Datas futuras são recusadas; a decisão não pode ser anterior ao protocolo, nem o aditivo
   anterior à decisão.
4. **Êxito cobrado** significa "cobrança enviada ao cliente", não "paga". É o fim do caso; os
   pagamentos seguem na tela do financeiro.

## 4. Financeiro (`app/servicos/financeiro.py`, `app/motor/honorarios.py`, tela **Financeiro**)

### Condições de cobrança

Registradas no caso por admin, comercial ou financeiro: valor fixo, percentual de êxito, número de
parcelas, comercial e sua comissão, advogado parceiro e sua comissão. Sem registro, valem os
padrões do roteiro, que são configuração (`EXITO_PERCENTUAL=8`, `EXITO_PARCELAS_MAX=3`,
`COMISSAO_COMERCIAL_PCT=5`, `COMISSAO_ADVOGADO_PCT=15`) — e, nesse caso, não há parte fixa.
Depois de gerada a cobrança do êxito, as condições não mudam mais.

### O que é cobrado, e quando

| Cobrança | Fato gerador | Valor | Vencimento |
|---|---|---|---|
| Parte fixa | aprovação do dossiê (`ENTREGUE`) | valor fixo contratado, se houver | entrega + `COBRANCA_DIAS_VENCIMENTO` (10) dias |
| Êxito | registro do aditivo publicado | percentual × acréscimo mensal concedido × 12 **+** percentual × retroativo | 1ª parcela: registro + 10 dias; as demais, de mês em mês |
| Mensalidade | rotina mensal, para cada Gestão Contínua vigente no mês | mensalidade contratada, cheia | dia de vencimento combinado, no mês da competência |

Decisões de interpretação do êxito (o roteiro diz "8% × acréscimo mensal concedido × 12, parcelado
em até 3 vezes, mais o mesmo percentual sobre o retroativo"):

1. O que se parcela é o êxito sobre os 12 meses. Os centavos que sobram da divisão vão para a
   **primeira parcela**, para a soma das parcelas ser exatamente o total.
2. O êxito sobre o **retroativo** não é parcelado: entra inteiro na primeira parcela (o cliente
   recebe o retroativo de uma vez).
3. Arredondamento a centavos só na saída, meio para cima, como no resto do motor.
4. Uma cobrança de êxito por caso: registrar o aditivo de novo não gera outra.

Exemplo conferido nos testes: acréscimo de R$ 3.043,20, retroativo de R$ 1.521,60, 8% em 3×
→ 8% × 36.518,40 = 2.921,47; 8% × 1.521,60 = 121,73; total R$ 3.043,20; parcelas de
R$ 1.095,56 (973,83 + 121,73), R$ 973,82 e R$ 973,82.

A tela da cobrança mostra a memória de cálculo linha a linha (`EX_ACRESCIMO_MENSAL`,
`EX_BASE_ANUAL`, `EX_PARCELA_1`…), com a origem de cada número.

### Pagamentos e comissões

- O financeiro registra o pagamento de cada parcela (com data), pode desfazer um lançamento
  errado e pode cancelar uma cobrança sem parcela paga, com motivo. Tudo fica no histórico.
- **Comissão do comercial:** percentual sobre tudo o que ele trouxe — parte fixa, êxito e
  mensalidade. **Comissão do advogado parceiro:** percentual só sobre o êxito.
- A tela mostra a comissão **prevista** (sobre o valor da cobrança) e a **devida** (sobre as
  parcelas já pagas pelo cliente). O sistema não registra o pagamento da comissão em si.

## 5. Gestão Contínua (`app/servicos/gestao.py`, página do cliente)

Contratada por cliente (admin ou comercial ativam): analista responsável, início, mensalidade,
dia de vencimento (1 a 28) e, se houver, comercial e comissão. Uma gestão vigente por cliente.

### Rotina diária — `python -m app.cli gestao-diaria`

1. sincroniza o radar (órgãos monitorados);
2. para cada cliente com gestão vigente, recalcula as datas-limite dos contratos;
3. **prazo:** avisa o analista quando a data-limite entra nos marcos de 90, 60 e 30 dias — uma
   vez por marco e por contrato;
4. **CCT nova:** convenção **conferida** na base curada, do mesmo sindicato laboral do contrato,
   com data-base posterior à que o contrato registra e dentro da vigência → abre caso de
   **repactuação (P2) em `RASCUNHO`** e avisa;
5. **índice novo:** chegou o aniversário de 12 meses da data-base do reajuste (data do orçamento
   ou, na falta, da assinatura) e a base tem o índice do contrato **conferido** para o mês
   anterior ao aniversário (ou mais recente) → abre caso de **reajuste (P5) em `RASCUNHO`**, que
   segue pela produção do Reajuste Expresso (`docs/PRODUCAO.md`, seção 10).

Travas: se já existe caso não encerrado do mesmo produto para o contrato, só avisa; se há
impedimento com o órgão ou o analista responsável está inativo, o caso **não abre** e sai um
alerta "caso não aberto". O caso nasce vazio — nada é calculado pela rotina.

A rotina pode rodar várias vezes no dia: cada alerta tem uma chave e não se repete.

### Alertas (`app/radar/alertas.py`, tela **Alertas**)

Todo alerta é gravado e aparece no painel e na página do cliente. Com `SMTP_HOST` configurado, vai
também por e-mail; com `WHATSAPP_URL`, por WhatsApp (o número fica no cadastro do usuário, na tela
Equipe). A falha de um canal é registrada e não impede os outros. O adaptador de WhatsApp é
genérico (POST JSON com token): precisa ser ajustado ao provedor que a LICITME contratar.

### Rotina mensal — `python -m app.cli gestao-mensal`

Gera a **mensalidade** do mês corrente e o **relatório** do mês anterior de cada gestão. O
relatório (PDF por cliente) traz contratos vigentes e prazos, pedidos em andamento com o que
andou no mês, valor concedido e alertas. É uma fotografia: uma vez gerado, **não é refeito**.
Também pode ser gerado à mão na página do cliente (admin, analista ou comercial).

Exemplo de agendamento em `app/cli.py`.

## 6. Base curada: índices e CCTs (telas **Base curada → Índices / Convenções**)

Como nas normas: cadastro com **fonte**, e uso só depois de **conferido em** (quem e quando).
Alterar um registro derruba a conferência. A Gestão Contínua ignora índice e CCT não conferidos.
Todos consultam; admin e analista cadastram e conferem. As telas de **alíquotas** e de **jornada
e parâmetros legais** vieram na Fase 6 (ver `docs/NORMAS.md`).

## 7. Indicadores (`app/servicos/indicadores.py`, tela **Indicadores**)

Dossiês entregues por mês (12 meses), tempo médio por etapa (dias corridos entre entrar e sair de
cada status, só etapas concluídas), taxa de deferimento (deferidos no todo ou em parte ÷ pedidos
decididos), valor concedido e receita por linha de produto (faturado e recebido; cobranças
canceladas ficam de fora). Tudo contado do log de eventos, dos casos e das cobranças — nada é
digitado. As contas são feitas em Python com `Decimal`, fora do `app/motor/` porque são contagens
e médias, não valores de pedido.

## 8. Quem pode o quê

| Operação | admin | analista | comercial | financeiro |
|---|:-:|:-:|:-:|:-:|
| Ver o radar, monitorar órgão, sincronizar, prospectar, funil, gerar Raio-X | ✓ | ✓ | ✓ | |
| Definir premissas do Raio-X | ✓ | ✓ | | |
| Importar contrato publicado para a carteira | ✓ | ✓ | ✓ | |
| Registrar protocolo, diligência, decisão e aditivo | ✓ | ✓ | | |
| Definir condições de cobrança do caso | ✓ | | ✓ | ✓ |
| Ver o financeiro, registrar pagamento, cancelar cobrança, confirmar êxito | ✓ | | | ✓ |
| Ativar e encerrar a Gestão Contínua | ✓ | | ✓ | |
| Gerar relatório mensal | ✓ | ✓ | ✓ | |
| Baixar relatório mensal; ver alertas e indicadores | ✓ | ✓ | ✓ | ✓ |
| Cadastrar e conferir índices e CCTs | ✓ | ✓ | | |

## 9. Pendências e riscos

- **Sincronização real do PNCP não validada de ponta a ponta.** Testes e demonstração usam
  respostas gravadas (fictícias). Falta rodar `PNCP_MODO=api` no servidor da LICITME com um órgão
  real e conferir volume, tempo e campos.
- **"Sincronizar agora" roda dentro da requisição.** A primeira sincronização de um órgão grande
  pode levar minutos e estourar o tempo do navegador ou do proxy. Para a carga inicial, use
  `python -m app.cli radar-sincronizar`; a rotina diária cuida do resto.
- **O radar só cobre órgãos monitorados** (limite da API, não do sistema).
- **Premissas do Raio-X começam vazias** e são responsabilidade técnica da LICITME. As dos testes
  são fictícias.
- **Parcelamento do êxito, base das comissões, vencimentos e a regra deferido × deferido em
  parte** são interpretações do roteiro (acima). Confirmar com a direção.
- **Aniversário do reajuste** conta 12 meses da data do orçamento (ou da assinatura). Contratos
  com outra regra de anualidade precisam de olho do analista.
- **Mensalidade** é cheia mesmo no mês em que a gestão começa ou termina, e vence no dia
  combinado **dentro do mês**. Se a rotina mensal rodar depois desse dia (ou a gestão for
  contratada depois dele), a cobrança já nasce vencida.
- **Sem tabela de feriados**: vencimentos e prazos contam dias corridos.
- **Aditivo é registrado à mão.** O PNCP tem consulta de termos de contrato; detectar o aditivo
  automaticamente por ela é evolução possível, não implementada.
- **P6 não é caso:** a Gestão Contínua é um cadastro próprio do cliente. A opção antiga de abrir
  um "caso de carteira" P6 foi retirada na Fase 6; casos P6 já abertos continuam no banco.
- **WhatsApp:** adaptador genérico, sem provedor homologado. E-mail e WhatsApp foram testados com
  servidor simulado, não com envio real.
- **Sem emissão de nota fiscal nem boleto**: o financeiro controla o que cobrar e o que entrou.
