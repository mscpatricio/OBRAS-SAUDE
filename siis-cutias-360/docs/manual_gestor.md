# Manual do gestor

O SIIS Cutias 360 junta, em uma tela só, o que hoje está espalhado pelo e-SUS, pelos sistemas do Ministério da Saúde e pelos controles da Prefeitura. Ele não substitui nenhum desses sistemas e não altera nada neles. Ele **lê**, organiza e avisa.

## Como entrar
- Abra o endereço que a TI informar, no computador ou no celular. No celular, dá para "Adicionar à tela inicial" e usar como aplicativo.
- Entre com seu usuário e senha. Cada pessoa vê só o que o seu perfil permite. Por exemplo, o Conselho de Saúde vê totais, nunca nomes.

## A rotina de uma semana

**1. Segunda-feira: abra o Painel 360.** No alto aparece o resumo da semana em poucas linhas. Logo abaixo ficam as **decisões da semana**: os alertas mais importantes, cada um com:
- o que está acontecendo;
- o que acontece se nada for feito;
- duas a quatro opções, com custo, prazo e efeito esperado.

**2. Escolha e transforme em plano.** Em *Esta semana › Alertas e planos*, abra o alerta e clique em **Criar plano de ação**. Informe o responsável e o prazo. A partir daí o sistema acompanha o indicador ligado ao plano.

**3. Na reunião da equipe, use a Sala de inteligência.** Ela monta a pauta com os alertas, registra as decisões e gera a ata. Tem modo telão para projetar.

**4. Volte aos planos.** Quando sai um dado novo, a coluna *Funcionou?* mostra um destes resultados:

| Resultado | O que quer dizer |
|---|---|
| **Funcionou** | O indicador melhorou depois do plano. Não prova que foi só por causa dele, mas é o sinal esperado |
| **Não funcionou** | O prazo acabou e o indicador não melhorou. Vale rever a ação |
| **Ainda sem melhora** | Ainda está no prazo |
| **Aguardando dado novo** | O indicador ainda não teve período novo desde o início do plano |

## O que tem em cada menu

| Menu | Telas | Para que serve |
|---|---|---|
| **Esta semana** | Painel 360, Alertas e planos, Sala de inteligência | Decidir e acompanhar |
| **Território** | Rede no mapa, Listas de cuidado, Equipes e produtividade | Onde estão as unidades, as salas de vacina e a população; quem precisa de busca ativa; se a produção registrada bate com o número de profissionais |
| **Saúde** | Vigilância, Rede e regulação | Vacinação, nascimentos, óbitos e doenças; internações e produção ambulatorial |
| **Recursos** | Financiamento da APS, Farmácia, Compras e fornecedores, Custos, frota e TFD, Planejamento e contas | Dinheiro que entra, o que precisa ser comprado, preço pago contra referência, combustível, viagens de tratamento, prazos de prestação de contas |
| **Sistema** | Importar dados, Relatórios, Qualidade dos dados, Fichas de indicadores, Módulos, Acessos e cargas | Manutenção e transparência |

Para achar uma tela pelo nome, use a busca no alto (atalho **Ctrl K**).

## Como ler os números
- **Todo número tem fonte.** Clique em "Fonte" embaixo dele para ver de onde veio, o arquivo, a data em que foi lido e a "impressão digital" do arquivo, que prova que ele não foi trocado.
- **Todo indicador tem ficha.** Em *Sistema › Fichas de indicadores* está a fórmula, a fonte e a meta. Quando a meta depende de norma ainda não conferida, aparece `CONFERIR_NORMA`.
- **"DEMONSTRAÇÃO" ou "fictício"** marca dado inventado para a apresentação. Depois da implantação, esses dados vêm dos sistemas do município.
- **"Parcial"** é o mês ou o ano ainda em andamento. Ele aparece no gráfico, mas não entra nas comparações.

### Diagrama de controle
Usado em *Saúde › Vigilância* (doenças e agravos) e em *Custos, frota e TFD* (combustível). A linha vermelha tracejada é o **limite do esperado**, calculado com o histórico anterior. Ponto vermelho quer dizer que naquele período os casos (ou o gasto) passaram do que o histórico permite esperar: vale investigar.

## Como importar um arquivo
Alguns sistemas não deixam o município puxar os dados automaticamente: SINAN, SIVEP-Malária, SISREG, Hórus, a folha da Prefeitura e outros. Para eles:
1. Exporte o relatório no próprio sistema, como sempre fez.
2. Em *Sistema › Importar dados*, arraste o arquivo (CSV, DBF ou XLSX).
3. O SIIS reconhece de que sistema ele é, confere as colunas e as datas e mostra uma **prévia**.
4. Se estiver tudo certo, clique em **Carregar**.

Algumas proteções valem em toda importação:
- Colunas com **nome, CPF, CNS, endereço ou telefone são apagadas** na leitura. Elas não chegam ao banco.
- Se o arquivo já foi carregado antes, o sistema avisa e não carrega de novo.
- Se faltar uma coluna, o sistema diz qual.

A TI também pode configurar a pasta `entrada/`: o que for deixado lá é importado sozinho, de 15 em 15 minutos.

## Relatórios
Em *Sistema › Relatórios* o sistema prepara **minutas em Word**, por exemplo o resumo para o Conselho e o RDQA. São rascunhos: revise, ajuste e assine. O sistema sugere; quem decide e assina é a gestão.

## Dúvidas frequentes

**O sistema mexe no e-SUS?** Não. Ele só lê.

**Alguém de fora vê os nomes dos pacientes?** Não. Os nomes ficam no servidor do município e só aparecem para os perfis autorizados. Cada vez que alguém abre uma lista com nomes, fica registrado quem abriu, quando e por quê. Se a IA externa estiver ligada, ela recebe só totais.

**E se a internet cair?** O que já foi aberto continua disponível no aparelho, e uma faixa avisa que você está sem conexão e de que dia são os dados guardados.

**Quem decide?** A gestão. O sistema mostra opções, custos e prazos; a escolha é sempre de uma pessoa.
