# EQUILIBRA·IA — Manual de uso

Passo a passo para a equipe da LICITME ADMTEC: do primeiro acesso à cobrança do êxito.

Este manual descreve o painel como ele está hoje. Os nomes de telas, campos e botões aparecem
**em negrito**, escritos como estão na tela.

> **Sobre as imagens.** Todas as telas deste manual foram tiradas de um banco de demonstração com
> **dados fictícios** (empresas, órgãos, pessoas e valores inventados). As faixas amarelas “IA
> simulada” e “PNCP simulado” que aparecem em algumas imagens só existem nesse ambiente de
> demonstração; no servidor de produção elas não aparecem.

## Sumário

**Parte I — Visão geral**

1. [O que o sistema faz e o que ele não faz](#1-o-que-o-sistema-faz-e-o-que-ele-não-faz)
2. [Entrar e sair](#2-entrar-e-sair)
3. [Perfis: quem pode o quê](#3-perfis-quem-pode-o-quê)
4. [O menu](#4-o-menu)
5. [Os produtos](#5-os-produtos)
6. [O caminho de um caso](#6-o-caminho-de-um-caso)

**Parte II — Preparação (antes do primeiro dossiê)**

7. [Prontidão: o que falta para produzir](#7-prontidão-o-que-falta-para-produzir)
8. [Equipe](#8-equipe)
9. [Base curada](#9-base-curada)
10. [Impedimentos (conflito de interesse)](#10-impedimentos-conflito-de-interesse)

**Parte III — Cadastros**

11. [Órgãos](#11-órgãos)
12. [Clientes](#12-clientes)
13. [Contratos, postos e a data-limite](#13-contratos-postos-e-a-data-limite)

**Parte IV — Produzir um dossiê**

14. [Abrir o caso](#14-abrir-o-caso)
15. [Termo de confidencialidade e envio dos documentos](#15-termo-de-confidencialidade-e-envio-dos-documentos)
16. [Validar os campos extraídos](#16-validar-os-campos-extraídos)
17. [Cálculo](#17-cálculo)
18. [Redação dos textos](#18-redação-dos-textos)
19. [Auditoria](#19-auditoria)
20. [Revisão humana: aprovar ou devolver](#20-revisão-humana-aprovar-ou-devolver)
21. [Entrega do pacote](#21-entrega-do-pacote)
22. [Depois da entrega: protocolo, decisão e aditivo](#22-depois-da-entrega-protocolo-decisão-e-aditivo)
23. [Encerrar um caso sem protocolo](#23-encerrar-um-caso-sem-protocolo)

**Parte V — Comercial**

24. [Radar do PNCP](#24-radar-do-pncp)
25. [Funil comercial e prospects](#25-funil-comercial-e-prospects)
26. [Raio-X de um contrato](#26-raio-x-de-um-contrato)
27. [Fechar o negócio e trazer os contratos para a carteira](#27-fechar-o-negócio-e-trazer-os-contratos-para-a-carteira)

**Parte VI — Financeiro**

28. [Condições de cobrança do caso](#28-condições-de-cobrança-do-caso)
29. [Painel financeiro, pagamentos e comissões](#29-painel-financeiro-pagamentos-e-comissões)

**Parte VII — Carteira**

30. [Gestão Contínua](#30-gestão-contínua)
31. [Alertas](#31-alertas)
32. [Indicadores](#32-indicadores)

**Parte VIII — Referência**

33. [Rotina sugerida para cada perfil](#33-rotina-sugerida-para-cada-perfil)
34. [LGPD no dia a dia](#34-lgpd-no-dia-a-dia)
35. [Problemas comuns](#35-problemas-comuns)
36. [Glossário](#36-glossário)
37. [Onde está o resto da documentação](#37-onde-está-o-resto-da-documentação)

---

# Parte I — Visão geral

## 1. O que o sistema faz e o que ele não faz

O EQUILIBRA·IA é o sistema interno da LICITME para produzir **dossiês de reequilíbrio
econômico-financeiro** de contratos públicos: recebe os documentos do cliente, extrai os dados,
calcula, redige, audita e monta o pacote que o cliente protocola no órgão. Depois acompanha o
pedido até o aditivo e a cobrança.

Sete regras valem em todas as telas. Conhecê-las explica por que o sistema às vezes “trava”:

| # | Regra | Na prática |
|---|---|---|
| 1 | **A IA nunca calcula.** | Todo número sai do motor de cálculo. A IA só lê documentos, redige e confere coerência. Um algarismo digitado à mão num texto é reprovado na auditoria. |
| 2 | **A IA nunca inventa norma.** | Lei, acórdão e índice só entram se estiverem na **Base curada**, cadastrados com a fonte e **conferidos por uma pessoa**. |
| 3 | **Revisão humana obrigatória.** | Nenhum dossiê é entregue sem a aprovação de um analista com registro profissional (CRC/Corecon), confirmada com a senha. |
| 4 | **Rastreabilidade.** | Cada número aponta de onde veio: documento, página e campo; parâmetro da base curada; ou fórmula. Está na **Memória de cálculo**. |
| 5 | **Conflito de interesse bloqueia.** | Com impedimento ativo de alguém da equipe com o órgão, o caso não abre — e os que estão em andamento ficam suspensos. |
| 6 | **Prazo é o produto.** | O pedido tem de ser protocolado durante a vigência e **antes da prorrogação**. A **data-limite de protocolo** aparece em destaque em todo lugar. |
| 7 | **LGPD.** | Documentos cifrados, acesso por perfil, CPF nunca extraído, nomes da folha mascarados, exclusão automática 12 meses depois do encerramento do caso. |

O sistema **não** envia nada ao cliente nem ao órgão: ele gera os arquivos e registra o que a
equipe fez (envio, protocolo, decisão, pagamento).

## 2. Entrar e sair

![Tela de entrada](manual/01-login.png)

1. Abra o endereço do painel no navegador (o administrador informa qual é).
2. Digite o **E-mail** e a **Senha** e clique em **Entrar**.
3. Para sair, clique em **Sair**, no canto superior direito, ao lado do seu nome e perfil.

Bom saber:

- A sessão dura 8 horas (padrão). Depois disso o painel pede a senha de novo.
- O usuário é criado pelo administrador, na tela **Equipe**, com uma senha inicial de pelo menos
  10 caracteres.
- **Trocar a sua senha:** clique em **Minha senha**, ao lado do seu nome, informe a **Senha
  atual**, a **Nova senha** (duas vezes) e clique em **Trocar senha**. Faça isso no primeiro
  acesso, quando a senha foi definida por outra pessoa.
- **Esqueceu a senha?** Peça a um administrador: na tela **Equipe**, ele clica em **Redefinir
  senha** na sua linha e define uma nova (seção 8). Se o único administrador esqueceu a própria
  senha, quem administra o servidor redefine com
  `python -m app.cli redefinir-senha --email seu@email` — por isso convém ter dois administradores.

## 3. Perfis: quem pode o quê

Cada usuário tem um perfil. O perfil decide o que aparece no menu e que botões a pessoa vê.

| Operação | admin | analista | comercial | financeiro |
|---|:-:|:-:|:-:|:-:|
| Consultar fila, clientes, contratos, casos, impedimentos | ✓ | ✓ | ✓ | ✓ |
| Cadastrar e editar clientes, contratos e postos | ✓ | ✓ | ✓ | |
| Cadastrar órgão contratante | ✓ | ✓ | ✓ | |
| Corrigir órgão já cadastrado (nome, sigla, CNPJ) | ✓ | | | |
| Abrir caso; encerrar caso sem protocolo | ✓ | ✓ | | |
| Registrar termo, enviar, ver, baixar e validar documentos | ✓ | ✓ | | |
| Baixar o original de folha já mascarada | ✓ | | | |
| Cadastrar e encerrar impedimentos | ✓ | | | |
| Gerenciar a equipe | ✓ | | | |
| Cadastrar e conferir a base curada (normas, índices, CCTs, alíquotas, jornada) | ✓ | ✓ | | |
| Calcular, redigir, editar textos, auditar, dispensar achado da IA | ✓ | ✓ | | |
| Baixar minutas e o pacote final | ✓ | ✓ | | |
| **Aprovar ou devolver o dossiê** (exige registro profissional) | | ✓ | | |
| Radar, funil comercial, Raio-X, importar contrato do PNCP | ✓ | ✓ | ✓ | |
| Definir as premissas do Raio-X | ✓ | ✓ | | |
| Registrar protocolo, diligência, decisão e aditivo | ✓ | ✓ | | |
| Definir as condições de cobrança do caso | ✓ | | ✓ | ✓ |
| Financeiro: pagamentos, cancelamentos, confirmar cobrança do êxito | ✓ | | | ✓ |
| Contratar e encerrar a Gestão Contínua | ✓ | | ✓ | |
| Gerar relatório mensal | ✓ | ✓ | ✓ | |
| Ver alertas, indicadores, relatórios e a prontidão | ✓ | ✓ | ✓ | ✓ |

Dois pontos que costumam surpreender:

- **O admin não aprova dossiê.** Só o perfil analista, e só com registro profissional cadastrado.
- **Comercial e financeiro não abrem o conteúdo dos documentos** do cliente: veem a lista (nome,
  tipo, situação), sem o arquivo nem os campos.

## 4. O menu

| Item | Para que serve | Quem vê |
|---|---|---|
| **Fila de produção** | Todos os casos, ordenados pela data-limite de protocolo. É a tela inicial. | todos |
| **Clientes** | Empresas atendidas, seus contratos, a Gestão Contínua e o histórico de casos. | todos |
| **Radar** | Contratos publicados no PNCP pelos órgãos monitorados. | admin, analista, comercial |
| **Comercial** | Funil de prospects, Raio-X e premissas. | admin, analista, comercial |
| **Financeiro** | Cobranças, pagamentos e comissões. | admin, financeiro |
| **Indicadores** | Entregas, tempos, deferimentos e receita. | todos |
| **Alertas** | Avisos da rotina diária (prazo, CCT nova, índice, caso não aberto). | todos |
| **Órgãos** | Cadastro único dos órgãos contratantes. | todos |
| **Impedimentos** | Vínculos da equipe com órgãos (conflito de interesse). | todos (só o admin cadastra) |
| **Base curada** | Normas, índices, convenções coletivas, alíquotas, jornada e parâmetros. | todos (admin e analista alteram) |
| **Equipe** | Usuários e perfis. | admin |
| **Prontidão** | Conferência do servidor, da base curada, da equipe e das rotinas. | todos |

## 5. Os produtos

| Produto | O que é | Onde nasce |
|---|---|---|
| **P1 · Raio-X de Equilíbrio** | Estimativa preliminar, de uma página, do quanto um contrato pode render em cada instrumento. Sempre rotulada ESTIMATIVA. | **Comercial** → prospect → **Gerar Raio-X** (seção 26) |
| **P2 · Dossiê de Repactuação** | Pedido de repactuação pela convenção coletiva nova. | Página do contrato → **Abrir caso** |
| **P3 · Dossiê de Revisão 6x1** | Pedido de revisão pelo impacto do fim da escala 6x1 no dimensionamento dos postos. | Página do contrato → **Abrir caso** |
| **P4 · Dossiê de Revisão Tributária** | Pedido de revisão pela mudança da carga tributária (reforma). | Página do contrato → **Abrir caso** |
| **P5 · Reajuste Expresso** | Reajuste por índice, com ofício e minuta de apostilamento. | Página do contrato → **Abrir caso** (ou aberto sozinho pela Gestão Contínua) |
| **P6 · Gestão Contínua** | Vigilância mensal da carteira do cliente: prazos, CCT nova, índice do aniversário. | Página do cliente → **Contratar a Gestão Contínua** (seção 30) |

Na página do cliente existe também o botão **Abrir caso de carteira**, que abre um caso P1 para
a carteira inteira. Ele serve para registrar o atendimento e guardar documentos; **o cálculo e o
dossiê pelo painel cobrem os produtos P2, P3, P4 e P5**.

## 6. O caminho de um caso

Todo caso percorre as mesmas etapas. O status aparece na fila e no topo da página do caso.

| Status | O que significa | Como sai dele |
|---|---|---|
| **Rascunho** | Caso aberto, sem termo de confidencialidade. | **Registrar termo** |
| **Aguardando documentos** | Termo registrado; nenhum arquivo ainda. | Enviar o primeiro documento |
| **Extraindo** | Documentos na fila de leitura e extração. | Sozinho, quando a fila esvazia |
| **Validação de campos** | Há campos para uma pessoa conferir. | **Concluir validação** |
| **Calculando** | Analista informa os parâmetros; o motor calcula. | **Concluir o cálculo e ir para a redação** |
| **Redigindo** | Textos em redação (IA ou analista). | **Enviar para a auditoria** |
| **Auditando** | Checagens automáticas e auditor de IA. | Sozinho, ou **Seguir para a revisão humana** |
| **Revisão humana** | Aguarda a aprovação do analista. | **Aprovar e gerar os arquivos finais** (ou **Devolver**) |
| **Entregue** | Pacote final gerado. | **Registrar protocolo** |
| **Protocolado** | Pedido protocolado no órgão. | **Registrar decisão** (ou **Registrar diligência**) |
| **Em diligência** | O órgão pediu esclarecimento. | **Diligência respondida** |
| **Deferido / Deferido parcialmente** | O órgão concedeu, no todo ou em parte. | **Registrar aditivo publicado** |
| **Indeferido** | O órgão negou. Caso encerrado, sem êxito. | — |
| **Aditivo publicado** | Aditivo registrado; êxito calculado. | **Confirmar cobrança do êxito** (financeiro) |
| **Êxito cobrado** | Cobrança enviada ao cliente. Caso encerrado. | — |
| **Encerrado sem protocolo** | Caso abandonado, com motivo. | — |

No topo das telas de cálculo e de dossiê há uma trilha com as cinco etapas da produção:
**1. Cálculo → 2. Redação → 3. Auditoria → 4. Revisão humana → 5. Entrega**.

---

# Parte II — Preparação (antes do primeiro dossiê)

O sistema começa vazio de propósito: **nenhuma norma, índice, convenção, alíquota ou premissa vem
pronta**. Antes do primeiro caso real, alguém precisa cadastrar e conferir a base. A tela
**Prontidão** diz o que falta.

## 7. Prontidão: o que falta para produzir

![Tela de prontidão](manual/03-prontidao.png)

Menu **Prontidão**. A tela só confere — não altera nada. Cada linha tem um selo:

- **Ok** — pronto.
- **Atenção** — funciona, mas há algo a resolver antes de um caso real (por exemplo, índice
  aguardando conferência).
- **Falha** — impede o uso (por exemplo, sem chave de cifra ou sem administrador).

Os grupos:

| Grupo | O que confere |
|---|---|
| **Servidor** | Banco de dados, migrações, cifra dos documentos, sessão, fila de processamento, IA, radar, geração de PDF, OCR e canais de alerta. |
| **Base curada** | Normas, índices, convenções coletivas, alíquotas e jornada — com o link **Abrir** para a tela certa. |
| **Produtos** | Se a base curada tem o mínimo para produzir P2, P3, P4 e P5. |
| **Equipe** | Se há administrador ativo e alguém com registro profissional para aprovar. |
| **Rotinas agendadas** | Quando rodaram pela última vez a exclusão da LGPD, a rotina diária e a mensal. |

Os itens do grupo **Servidor** e das **Rotinas** são resolvidos por quem administra o servidor
(ver `docs/IMPLANTACAO.md`). Os demais, pela equipe, nas telas descritas a seguir.

## 8. Equipe

![Tela da equipe](manual/04-equipe.png)

Menu **Equipe** (só o admin).

**Criar um usuário**

1. Em **Novo usuário**, preencha **Nome**, **E-mail** e **Perfil** (Admin, Analista, Comercial
   ou Financeiro).
2. Para analista, preencha o **Registro profissional (CRC/Corecon)** — é obrigatório e é o que
   aparece na aprovação do dossiê.
3. Opcional: **WhatsApp (para os alertas)**. Só é usado se o envio por WhatsApp estiver
   configurado no servidor.
4. Defina a **Senha inicial** (mínimo de 10 caracteres) e clique em **Criar usuário**.

**Outras ações**

- **Desativar / Ativar** — o usuário desativado não entra mais; o histórico dele continua.
- **Salvar** (ao lado do campo de WhatsApp) — atualiza o número para os alertas.
- **Redefinir senha** — para quem esqueceu a senha: clique em **Redefinir senha** na linha da
  pessoa, digite a nova senha (mínimo de 10 caracteres) e clique em **Salvar**. Passe a senha a
  ela por um canal reservado e peça que a troque em **Minha senha**. A sua própria senha se troca
  em **Minha senha**.

## 9. Base curada

Menu **Base curada**. As cinco abas no alto da tela levam a cada cadastro: **Normas**, **Índices
de reajuste**, **Convenções coletivas**, **Alíquotas tributárias** e **Jornada e parâmetros
legais**.

A regra é a mesma em todas:

1. Uma pessoa **cadastra** o registro, com a **fonte** (de onde tirou).
2. Uma pessoa **confere** na fonte oficial e clica em conferir. Ficam gravados quem e quando.
3. **Só o que está conferido é usado** pelo cálculo, pelo redator e pela Gestão Contínua.
4. **Alterar** um registro **desfaz a conferência** — é preciso conferir de novo.

### 9.1 Normas

![Base curada de normas](manual/05-normas.png)

O redator só pode citar normas desta lista, conferidas e em vigor. O auditor reprova qualquer
citação fora dela.

**Cadastrar uma norma**

1. Clique em **Nova norma** (ou em **Cadastrar**, ao lado de uma das **Sugestões do roteiro** no
   fim da página — a sugestão traz só o nome do dispositivo).
2. Preencha:
   - **Código** — maiúsculas, números e hífens (ex.: `L14133-ART-135`). É o que entra no marcador
     do texto.
   - **Dispositivo, como deve aparecer no texto** — ex.: “Lei nº 14.133/2021, art. 135”.
   - **Resumo do teor** — com as suas palavras, lido na fonte.
   - **Endereço oficial (https)** — Planalto, Diário Oficial, portal do TCU ou do órgão.
   - **Em vigor desde** e, se for o caso, **Em vigor até**.
3. Clique em **Salvar**. A norma entra como não conferida.
4. Abra o endereço oficial, leia o dispositivo e, na lista, clique em **Conferi na fonte oficial**.
   A situação passa a **Conferida**, com a data.

**Alterar** reabre o cadastro (e desfaz a conferência). **Retirar conferência** tira a norma de
uso sem apagá-la.

### 9.2 Índices de reajuste

![Base curada de índices](manual/06-indices.png)

Guarda o **número-índice** de cada mês (IPCA, INPC, IGP-M, INCC, IST) — o número da série, não a
variação do mês. O Reajuste Expresso (P5) e a Gestão Contínua só usam número conferido.

**Cadastrar um mês à mão**

1. Em **Cadastrar índice**, escolha o **Índice**, o **Mês de referência**, digite o
   **Número-índice** e a **Fonte** (ex.: “IBGE/SIDRA, tabela 1737, consultada em 05/12/2026”).
2. Clique em **Salvar**.

**Importar uma série (para não digitar mês a mês)**

- **Do IBGE (SIDRA)** — escolha IPCA ou INPC, informe quantos **Últimos meses** e clique em
  **Buscar no IBGE**.
- **De um arquivo CSV** (IGP-M, INCC, IST…) — escolha o arquivo e clique em **Importar arquivo**.
  O cabeçalho é `indice;competencia;numero;fonte`, com a competência em `AAAA-MM` ou `MM/AAAA`.
  Se houver uma linha errada, o arquivo inteiro é recusado e a tela diz qual.

A importação só poupa a digitação: **todo número importado entra como “Aguardando conferência”**,
e um número já cadastrado nunca é alterado (se o importado for diferente, a tela avisa a
divergência).

**Conferir**

- Um mês: compare com a fonte e clique em **Conferi na fonte**.
- Vários: marque as caixas da coluna **Selecionar** e clique em **Conferi na fonte os marcados**.
  Marque só os meses cujo número você de fato comparou.

### 9.3 Convenções coletivas

Uma CCT nova e conferida, do sindicato laboral de um contrato, faz a Gestão Contínua abrir
sozinha o caso de repactuação daquele contrato.

1. Clique em **Nova convenção**.
2. Preencha **Sindicato laboral** (o mesmo nome usado no cadastro dos contratos — maiúsculas,
   acentos e pontuação não importam), **Sindicato patronal**, **Categoria**, **UF**, **Município**
   (se a convenção for municipal), **Data-base**, **Início** e **Fim da vigência**, **Registro no
   Mediador (MTE)** e a **Fonte**.
3. Clique em **Salvar** e, depois de comparar com o registro oficial, em **Conferi na fonte**.

Atenção: este cadastro serve para **avisar** que há convenção nova. Os pisos e benefícios usados
no cálculo continuam vindo do **documento da CCT enviado no caso**.

### 9.4 Alíquotas tributárias

Usadas pela Revisão Tributária (P4). O cálculo exige os **cinco tributos** (ISS, PIS, Cofins, CBS
e IBS) para o ano de referência — com alíquota zero, se o tributo não for devido naquele ano.

1. Em **Cadastrar alíquota**, escolha o **Tributo**, o **Ano**, a **Alíquota (%)** (5 para 5%), o
   **Município** (em branco = vale para qualquer lugar) e a **Fonte**.
2. Clique em **Salvar** e, depois de comparar com a fonte, em **Conferi na fonte**.

Quando houver uma linha do município do contrato, é ela que o cálculo usa.

### 9.5 Jornada e parâmetros legais

![Base curada de jornada e parâmetros](manual/06b-jornada.png)

Usada pela Revisão 6x1 (P3).

- **Faixas de jornada** — **Vale a partir de**, **Jornada máxima semanal (h)**, **Dias de trabalho
  por semana** e **Fonte**. Cadastre também a faixa **anterior** à mudança (a regra que valia
  antes), para que um cálculo com data antiga não aponte impacto indevido.
- **Parâmetros legais** — um valor por parâmetro, cada um com a fonte:
  - Data de promulgação da norma da nova jornada;
  - Carência para terceirizados do poder público (meses);
  - Limite semanal de horas extras por trabalhador (horas);
  - Prazo de decisão do órgão no pedido tributário (dias) — usado no acompanhamento do P4.

Depois de salvar, compare com a norma e clique em **Conferi na fonte**. Salvar de novo um
parâmetro altera o valor e desfaz a conferência.

### 9.6 Premissas do Raio-X

Ficam no menu **Comercial** → **Premissas do Raio-X** (seção 26). Não são parâmetros legais: são
o que a LICITME assume antes de ver os documentos do cliente. Só admin e analista definem.

## 10. Impedimentos (conflito de interesse)

![Tela de impedimentos](manual/07-impedimentos.png)

Menu **Impedimentos**. Todos consultam; só o admin cadastra.

Um impedimento é o vínculo de alguém da equipe (inclusive parceiro externo, como o advogado) com
um órgão público. Enquanto estiver ativo:

- **nenhum caso abre** com aquele órgão (a recusa fica registrada);
- os casos **em andamento** com o órgão ficam **suspensos**;
- a auditoria reprova e a aprovação é recusada.

**Registrar**

1. Em **Registrar impedimento**, informe o **Membro da equipe**, o **Órgão** (se não estiver na
   lista, use o link **Cadastre o órgão**), o **Motivo do vínculo**, o **Início** e, se houver, o
   **Fim** (em branco = prazo indeterminado).
2. Clique em **Registrar impedimento**.

**Encerrar** — na linha do impedimento, informe a data em **Encerrar em** e clique em
**Encerrar**. Os casos suspensos voltam a andar.

---

# Parte III — Cadastros

A ordem natural é: **órgão → cliente → contrato → postos**. Quem veio do radar pula etapas: o
prospect fechado vira cliente e os contratos publicados são importados (seção 27).

## 11. Órgãos

Menu **Órgãos**. É um cadastro único: contratos e impedimentos apontam para ele, e o **CNPJ**
impede que o mesmo órgão seja cadastrado duas vezes com nomes diferentes.

1. Clique em **Novo órgão**.
2. Preencha o **Nome do órgão ou entidade** (completo, como consta no contrato), a **Sigla** e o
   **CNPJ** (está no preâmbulo do contrato e no PNCP).
3. Clique em **Salvar**.

Corrigir um órgão já cadastrado é tarefa do admin. A coluna **Conflito de interesse** mostra se
há impedimento ativo.

## 12. Clientes

![Página de um cliente](manual/08-cliente.png)

Menu **Clientes**.

**Cadastrar**

1. Clique em **Novo cliente**.
2. Preencha **Razão social** e **CNPJ** (com ou sem máscara) e, se souber, **Porte**, **Regime
   tributário**, **Pessoa de contato**, **WhatsApp** e **E-mail**.
3. Clique em **Salvar**.

**A página do cliente** reúne:

- os dados cadastrais (botão **Editar**);
- a **Carteira de contratos**, cada um com a sua data-limite de protocolo;
- **Publicados no PNCP, fora da carteira** — contratos deste CNPJ vistos no radar e ainda não
  cadastrados, com o link **Importar para a carteira**;
- a **Gestão Contínua**, os **Relatórios mensais** e os **Últimos alertas** (seção 30);
- o **Histórico de casos**.

## 13. Contratos, postos e a data-limite

![Página de um contrato](manual/09-contrato.png)

**Cadastrar um contrato**

1. Na página do cliente, clique em **Novo contrato**.
2. Em **Identificação**: escolha o **Órgão contratante** (se não estiver na lista, cadastre o
   órgão **antes** — o que já foi digitado no contrato não é guardado), a **Esfera**, a
   **Unidade do órgão** (opcional), o **Número do contrato**, o **Processo administrativo**, a
   **Categoria** e o **Objeto**.
3. Em **Valores e datas**: **Valor mensal**, **Valor global**, **Assinatura**, **Orçamento
   estimado** (é a data-base do reajuste por índice), **Início** e **Fim da vigência**.
4. Em **Prorrogação**: marque **Contrato prorrogável** e, se já houver previsão, a **Assinatura
   prevista da prorrogação**.
5. Em **Reajuste e repactuação**: **Índice de reajuste**, **Data-base da CCT** e **Sindicato
   laboral** (o mesmo nome usado na base de convenções — é por ele que a Gestão Contínua
   reconhece uma CCT nova).
6. Clique em **Salvar**.

**A data-limite de protocolo**

O quadro amarelo no alto da página do contrato é o dado mais importante do cadastro. O sistema
calcula assim:

- em regra, é a **véspera do fim da vigência**;
- se a **assinatura prevista da prorrogação** for anterior ao fim da vigência, passa a ser a
  **véspera dela** — o pedido tem de ser protocolado antes de assinar a prorrogação.

O selo muda de cor conforme o prazo: verde (mais de 90 dias), amarelo (até 90), laranja (até 60),
vermelho (até 30) e vermelho escuro (vencido). Se a vigência ou a prorrogação mudarem, **edite o
contrato**: a data-limite e a dos casos são recalculadas.

**Postos**

Na página do contrato, em **Incluir posto**, informe **Função**, **CBO**, **Quantidade de
trabalhadores**, **Escala** (6x1, 5x2, 12x36, Outra), **Jornada semanal (h)**, **Dias de
cobertura/semana**, **Horas de cobertura/semana** e **Salário-base**, e clique em **Incluir
posto**. O cadastro de postos é usado como sugestão no cálculo da Revisão 6x1.

---

# Parte IV — Produzir um dossiê

O roteiro abaixo acompanha um **Dossiê de Repactuação (P2)** do começo ao fim. O que muda nos
outros produtos está na seção 17.

Antes de abrir o caso, confira o que cada produto precisa:

| Produto | Documentos obrigatórios | Da base curada |
|---|---|---|
| **P2 · Repactuação** | Contrato, planilha da proposta e a CCT nova | Normas |
| **P3 · Revisão 6x1** | Contrato e planilha da proposta | Faixas de jornada, parâmetros legais, normas |
| **P4 · Revisão Tributária** | Contrato e planilha da proposta | As cinco alíquotas do ano, normas |
| **P5 · Reajuste Expresso** | Contrato (aditivos, se houver) | Números-índice conferidos, normas |

## 14. Abrir o caso

![Abertura de um caso](manual/10-abrir-caso.png)

1. Abra a página do **contrato** (Clientes → cliente → contrato) e clique em **Abrir caso**.
2. A tela mostra duas conferências antes de qualquer coisa:
   - **Conflito de interesse** — se houver impedimento ativo com o órgão, o caso não abre;
   - **Data-limite de protocolo** — quanto tempo há para trabalhar.
3. Escolha o **Produto** (P2, P3, P4 ou P5) e o **Analista responsável**.
4. Clique em **Abrir caso**. Ele nasce em **Rascunho** e aparece na **Fila de produção**.

![Fila de produção](manual/02-fila.png)

A **Fila de produção** é a tela inicial. Os casos vêm ordenados pela menor data-limite; os
filtros **Status** e **Analista** e os contadores por etapa ajudam a achar o que é seu. Clique no
número do caso para abri-lo.

## 15. Termo de confidencialidade e envio dos documentos

![Registro do termo de confidencialidade](manual/11-caso-termo.png)

**Primeiro, o termo.** É exigência da LGPD: o caso só recebe documentos depois que o termo
assinado pelo cliente estiver registrado.

1. Na página do caso, em **Documentos**, preencha **Termo de confidencialidade do cliente** (quem
   assinou e onde o termo está arquivado) e **Assinado em**.
2. Clique em **Registrar termo**. O caso passa a **Aguardando documentos**.

**Depois, os arquivos.**

![Envio e lista de documentos do caso](manual/12-caso-documentos.png)

1. Em **Enviar documentos**, escolha um ou mais arquivos (PDF, PNG ou JPEG, até 25 MB cada).
2. Em **Tipo**, deixe **Detectar automaticamente** — ou escolha o tipo, se preferir (Contrato,
   Termo aditivo, Planilha da proposta, Convenção coletiva (CCT), Folha de pagamento, Escala de
   trabalho, Nota fiscal, Edital, Outro).
3. Clique em **Enviar**.

Cada arquivo é cifrado antes de ser gravado. PDF digitalizado passa por OCR. O CPF é retirado do
texto antes de qualquer coisa: **nunca é guardado nem enviado à IA**. A lista se atualiza sozinha
e mostra a **Situação** de cada documento:

| Situação | Significa | O que fazer |
|---|---|---|
| **Na fila / Processando** | Aguardando ou em leitura. | Esperar. Parado há mais de 10 minutos: abrir o documento e clicar em **Reprocessar**. |
| **Confirmar tipo** | A IA classificou com confiança abaixo de 85%. | Abrir o documento, escolher o tipo e clicar em **Confirmar tipo e extrair**. |
| **Validação pendente** | Há campo esperando uma pessoa. | Clicar em **Validar** (seção 16). |
| **Validado** | Nenhum campo pendente. | Nada — na folha, falta mascarar (seção 16). |
| **Guardado, sem extração** | Tipo sem extração (aditivo, escala, edital, outro). | Nada: fica como anexo. |
| **Falhou** | Leitura, IA ou fila falharam; a mensagem diz o quê. | **Reprocessar**, **Preencher manualmente** ou **Remover o documento**. |

Abaixo da lista, um resumo diz quantos campos foram extraídos, quantos foram **aceitos
automaticamente**, quantos foram validados por pessoa e quantos estão pendentes.

## 16. Validar os campos extraídos

![Validação dos campos de um documento](manual/13-validacao-campos.png)

Clique em **Validar** na linha do documento. A tela tem os **campos à esquerda** e a **página do
documento à direita**.

Cada campo mostra o valor lido, a situação, a confiança da IA e o trecho de onde saiu:

- **Aceito automaticamente** — valor preenchido, confiança de 85% ou mais **e** trecho localizado
  na página citada. Não exige ação, mas pode ser corrigido.
- **Pendente** — confiança baixa, trecho não encontrado ou valor vazio. **Precisa de uma pessoa.**

Para cada campo pendente:

1. Clique em **ver na p. N** para a página aparecer à direita (as setas ← → trocam de página).
2. Compare o valor com o documento.
3. Se estiver certo, clique em **Confirmar**. Se estiver errado, corrija o valor no campo e
   clique em **Confirmar**.
4. Se o dado não existe no documento, clique em **Não consta**.

Tudo fica registrado: o valor original da IA, o valor final, quem validou e quando.

**Ações do documento** (no fim da coluna da esquerda):

- **Trocar o tipo** → **Definir tipo e refazer a extração** — quando a classificação saiu errada;
- **Baixar o arquivo original** — fica registrado no histórico;
- **Refazer a extração** — apaga as validações já feitas neste documento;
- **Remover o documento**.

**Folha de pagamento: vínculo e mascaramento**

![Folha validada, aguardando o mascaramento](manual/14-folha-mascarar.png)

A folha tem um passo a mais. O nome de cada empregado é extraído só para o analista conferir o
**posto** de cada um. Depois de validar os campos:

1. Confira o posto de cada empregado.
2. Clique em **Concluir vínculo e mascarar dados pessoais** e confirme.

Os nomes são trocados pelas iniciais **de forma definitiva**, os campos deixam de ser editáveis e
a imagem da página deixa de ser exibida. O dossiê usa só função, salário e quantidade. Depois de
mascarada, a folha não pode ser reprocessada: se estiver errada, remova e envie outra. A folha
**nunca vai como anexo** do dossiê.

**Concluir a validação**

Quando não houver mais pendência (documento em processamento, tipo a confirmar, falha, campo
pendente ou folha sem mascarar), a página do caso mostra o botão **Concluir validação**. Clique
nele: o caso passa a **Calculando**. Enquanto faltar algo, a tela lista o que falta.

## 17. Cálculo

Na página do caso, a seção **Produção do dossiê** traz os botões **Cálculo** e, mais adiante,
**Dossiê**. Clique em **Cálculo**.

Em todos os produtos vale o mesmo: **o analista informa parâmetros e premissas; quem faz a conta
é o motor**. Nenhum número da tela vem da IA. O resultado traz a **Memória de cálculo**, com a
origem de cada número.

### 17.1 Repactuação (P2)

![Parâmetros do cálculo da repactuação](manual/15-calculo-form.png)

A tela lista, por posto, cada rubrica da planilha da proposta, com o valor, o percentual e a
página de onde saiu.

1. **Como é calculada** — para cada rubrica, o sistema propõe a forma (**Valor fixo**,
   **Percentual sobre a base** ou **Fixo + percentual**) e a **Base do percentual** que reproduz o
   valor impresso ao centavo (marcada com ✓). Confira e ajuste se for preciso.
2. Rubrica com o aviso “**Nenhuma base usual reproduz o valor da planilha**” (caso típico: o
   vale-transporte, que é um valor fixo menos um percentual do salário): escolha **Fixo +
   percentual**, informe a **Parcela fixa**, a base e, se o valor não pode ficar abaixo de zero,
   marque **não fica negativa**.
3. **O que a CCT nova traz** — nas rubricas que a convenção alterou, escolha o campo da CCT que
   traz o valor novo (por exemplo, o piso da função no salário-base; o vale-alimentação). Se o
   valor da CCT é unitário (por dia), informe a **Qtd/mês**. Nas demais, deixe **Não muda**: o
   motor recalcula os reflexos sozinho.
4. Em **Retroativo**, informe a **Data provável do aditivo (premissa)**: o retroativo vai da
   data-base da CCT nova até essa data.
5. Em **Interregno de um ano**, escolha o marco inicial: a data do orçamento estimado lida do
   contrato, ou **Outro marco** (com a data e de onde ela vem).
6. Clique em **Calcular**.

O motor recalcula primeiro a planilha “antes” e **só segue se ela fechar com o valor
contratado**. Se não fechar, a tela diz qual rubrica diverge — volte ao passo 1.

![Resultado do motor de cálculo](manual/16-calculo-resultado.png)

O resultado mostra o **Acréscimo mensal**, o **Acréscimo anual**, o **Retroativo** e o **Novo
valor mensal**; a tabela **Proposta × Repactuado** por rubrica, com a situação (**Alterado pela
CCT**, **Reflexo**, **Inalterado**); e a **Memória de cálculo**, que se abre com um clique.

7. Confira. Para mudar algo, ajuste os parâmetros e clique em **Calcular de novo**.
8. Clique em **Concluir o cálculo e ir para a redação**. (**Voltar para a validação dos campos**
   desfaz o caminho, se um campo estiver errado.)

### 17.2 Revisão 6x1 (P3)

![Cálculo do dimensionamento 6x1](manual/31-calculo-6x1.png)

1. Confira o quadro **Jornada na base curada** — só aparece o que está conferido. Sem faixa de
   jornada conferida, o cálculo não é feito (seção 9.5).
2. Em **Postos da planilha da proposta**, informe por linha: a **Escala atual**, os **Postos de
   trabalho**, os **Trabalhadores por posto**, a **Cobertura (h/semana)** e a **Cobertura
   (dias/semana)**. Cobertura é o que o contrato exige do posto, não a jornada da pessoa. Postos
   × trabalhadores por posto tem de dar a quantidade de empregados da planilha — quem confere é o
   motor.
3. Em **Premissas**, informe **De onde vêm os dados de cobertura dos postos** e a **Data de
   referência do dimensionamento** (ela define qual faixa de jornada vale).
4. Opcional — **Cenário de horas extras**: marque para comparar a contratação com a cobertura por
   horas extras e informe **Hora normal (R$)** por posto, **Adicional (%)**, **Semanas por mês**,
   **Fator de custo** e a origem dos dados. O motor só adota as horas extras se respeitarem a
   nova jornada e o limite da base curada **e** custarem menos.
5. Clique em **Calcular** e confira: **Acréscimo mensal**, **Acréscimo anual**, **Novo custo
   mensal dos postos** e **Trabalhadores a acrescentar**.
6. **Concluir o cálculo e ir para a redação**.

Se a data de referência for anterior à exigência da nova jornada, ou nenhum posto for atingido, o
resultado é **sem impacto**: aparece na tela e o caso **não segue para a redação**.

### 17.3 Revisão Tributária (P4)

![Cálculo da revisão tributária](manual/32-calculo-tributario.png)

1. Confira a **Carga da proposta**: o valor mensal e as alíquotas de ISS, PIS e Cofins lidas da
   planilha.
2. Em **Alíquotas do ano de referência**, escolha o **Ano de referência** e, se houver alíquota
   local cadastrada, o **Município**. O ano precisa ter os cinco tributos conferidos (seção 9.4).
3. Em **Natureza das rubricas**, confirme rubrica por rubrica: **Folha** (sem crédito), **Insumo
   tributado** (gera crédito de CBS e IBS) ou **Outro custo** (sem crédito). O ponto de partida
   segue os módulos da IN 05/2017; a decisão é do analista.
4. Clique em **Calcular**, confira e **Concluir o cálculo e ir para a redação**.

Se o resultado for **redução ou nulo**, ele aparece na tela e o caso **não segue para a redação**:
não há pedido a favor da empresa.

### 17.4 Reajuste Expresso (P5)

![Cálculo do reajuste por índice](manual/33-calculo-reajuste.png)

1. **Valor mensal vigente** — o do contrato, ou **Outro valor, já alterado por aditivo ou
   apostilamento que não está no caso** (informe o valor e de onde vem).
2. **Data-base do reajuste** — a data do orçamento estimado, ou **Outra data** (a que o contrato
   fixar, ou a data-base do último reajuste concedido), com a cláusula ou o termo de origem.
3. **Índice** — a tela sugere o que o contrato diz. Confira o **Índice do reajuste**, o **Mês do
   índice inicial** e o **Mês do índice final**. A proposta é o mês anterior à data-base e o
   mesmo mês doze meses depois; se o contrato fixar outra regra, ajuste.
4. Confira o quadro **Números-índice conferidos**. Se o mês que você precisa está “aguardando
   conferência”, vá a **Base curada → Índices** e confira antes (seção 9.2).
5. **Efeitos e retroativo** — **Início dos efeitos do reajuste** (não pode ser antes de doze
   meses da data-base) e **Data provável do apostilamento (premissa)**.
6. Clique em **Calcular**.

![Resultado do reajuste](manual/33b-reajuste-resultado.png)

7. Confira a apuração (índice inicial e final, variação, valor reajustado, meses retroativos) e
   clique em **Concluir o cálculo e ir para a redação**.

Travas: número-índice não conferido não entra; anualidade não cumprida impede concluir; índice
que não subiu não gera pedido.

## 18. Redação dos textos

![Dossiê em redação](manual/17-dossie-textos.png)

Ao concluir o cálculo pela primeira vez, a redação começa sozinha e o painel abre a tela
**Dossiê**. A IA escreve três textos — **Nota técnica**, **Requerimento** e **Resumo para a
diretoria** (no P5, também a **Minuta do termo de apostilamento**). A tela se atualiza quando
terminam.

**Como os textos funcionam**

Os textos são **modelos com marcadores**. O redator não escreve números: escreve
`{{acrescimo_mensal}}`, e o sistema põe ali o valor que o motor calculou. Norma entra do mesmo
jeito: `{{norma:L14133-ART-135}}`. Na tela você lê o texto já montado, com os valores.

![Marcadores disponíveis](manual/17b-marcadores.png)

O quadro **Marcadores disponíveis e normas permitidas** lista cada marcador, o que ele é, o valor
de hoje e a origem.

**Editar um texto**

1. Abaixo do texto, abra **Editar o modelo**.
2. Altere o modelo, em Markdown. **Duas regras:**
   - **nenhum algarismo fora de marcador** — para citar um valor, uma data ou uma quantidade, use
     o marcador correspondente;
   - **norma só por marcador**, e só de norma conferida e em vigor.
3. Clique em **Salvar nova versão**. A edição é salva mesmo com problema (é rascunho); a tela
   mostra o que será reprovado, e a auditoria é a trava.

**Pedir de novo à IA**

- **Redigir de novo com a IA** (abaixo de cada texto) refaz só aquele texto;
- **Redigir tudo de novo com a IA** refaz todos.

Cada texto guarda as versões, com quem escreveu e quando.

**Seguir adiante**

Clique em **Enviar para a auditoria**. Para corrigir algo anterior, use **Voltar para
calculando** ou **Voltar para validação de campos**.

## 19. Auditoria

![Auditoria, minuta e revisão humana](manual/18-auditoria-revisao.png)

A auditoria tem duas partes e roda sozinha.

**Checagens determinísticas** (feitas pelo sistema, sem IA). Conferem, entre outras coisas:

- marcador desconhecido ou algarismo fora de marcador;
- números do texto iguais aos do motor; somas fechadas; versão do motor;
- norma citada na base, conferida e em vigor;
- anexos obrigatórios presentes;
- data-limite de protocolo (vencida reprova; a menos de 5 dias úteis gera alerta vermelho);
- impedimento ativo com o órgão.

**Achado destas checagens não se dispensa.** Se reprovar, o caso volta sozinho para
**Redigindo** e o auditor de IA nem é chamado: corrija a causa e envie para a auditoria de novo.

**Auditor de IA.** Lê os textos montados e confronta com os dados extraídos, os números do motor
e a lista de normas. Não refaz contas. Cada achado tem uma gravidade:

| Gravidade | Efeito |
|---|---|
| **Bloqueante** | Segura o caso em **Auditando** até o texto ser corrigido ou o achado ser dispensado. |
| **Alerta** | Não segura; merece leitura. |
| **Sugestão** | Melhoria de redação; opcional. |

Diante de um bloqueante da IA, há dois caminhos:

- **Corrigir** — use o botão de voltar e corrigir os textos, edite e envie para a auditoria de
  novo; ou
- **Dispensar** — se o achado não procede (a IA pode errar), escreva a justificativa (de 20 a
  1.000 caracteres) e clique em **Dispensar este achado**. A justificativa fica no histórico.

Sem bloqueante pendente, o caso passa a **Revisão humana** (sozinho, ou pelo botão **Seguir para
a revisão humana**). **Auditar de novo** refaz as duas auditorias.

## 20. Revisão humana: aprovar ou devolver

Só o **analista com registro profissional** vê os botões desta etapa.

**Antes de aprovar, confira as minutas.** Em **Minuta dos arquivos**, baixe os arquivos como eles
vão sair — **Dossiê para protocolo (PDF)**, **Planilha de custos (XLSX)**, **Requerimento
(DOCX)** e **Resumo para a diretoria (PDF)**. Eles são gerados na hora, com a marca “MINUTA”, e
não vão ao cliente.

**Aprovar**

1. Em **Aprovar o dossiê**, marque a **Chance estimada do pedido** (Alta, Média ou Baixa) — ela
   vai para o resumo da diretoria.
2. Opcional: escreva uma **Observação**.
3. Digite a sua senha em **Confirme com a sua senha**.
4. Clique em **Aprovar e gerar os arquivos finais**.

Ao aprovar, você declara que conferiu o cálculo, os textos e os anexos. Ficam registrados o seu
nome, o registro profissional, a data e a hora. O sistema refaz as checagens na hora, gera os
arquivos finais e o caso passa a **Entregue**. Se o caso tem parte fixa contratada, a cobrança
dela nasce neste momento.

**Devolver**

1. Em **Devolver para correção**, escolha para onde (**Redigindo**, **Calculando** ou **Validação
   de campos**).
2. Escreva **O que precisa ser corrigido** (de 10 a 2.000 caracteres).
3. Clique em **Devolver**.

## 21. Entrega do pacote

![Entrega do pacote final](manual/19-entrega.png)

Depois da aprovação, a tela **Dossiê** mostra a seção **Entrega**.

1. Clique em **Baixar o pacote (.zip)**. O download fica registrado.
2. Envie o pacote ao cliente pelo canal combinado — **o sistema não envia nada**.
3. Em **Registrar o envio ao cliente — canal**, escreva por onde foi (e-mail, WhatsApp, em mãos)
   e clique em **Registrar envio**.

O pacote traz:

| Arquivo | Conteúdo |
|---|---|
| `01_Dossie_Protocolo.pdf` | O que vai ao protocolo: capa, sumário, requerimento, nota técnica, quadro-resumo, planilha de custos, memória de cálculo, normas citadas e os anexos, com páginas numeradas. |
| `02_Planilha_Custos.xlsx` | Planilha com fórmulas (proposta × novo valor), resumo e memória de cálculo. |
| `03_Requerimento.docx` | Requerimento editável, para o cliente pôr em papel timbrado, completar local e data e assinar. |
| `04_Resumo_Diretoria.pdf` | Uma página: o que se pede, quanto, até quando protocolar e a chance estimada. |
| `05_Minuta_Apostilamento.docx` | **Só no P5**: minuta do termo de apostilamento, para o órgão adaptar. |
| `LEIA-ME.txt` | O que é cada arquivo, a data-limite e os resumos de integridade (sha256). |

![Páginas do dossiê de exemplo: capa, quadro-resumo e planilha de custos](manual/34-dossie-paginas.png)

Oriente o cliente: o requerimento deve ser assinado pelo representante legal, o protocolo deve
ser feito **até a data-limite** e o comprovante (com data e número) deve ser guardado e enviado à
LICITME.

## 22. Depois da entrega: protocolo, decisão e aditivo

![Acompanhamento depois da entrega](manual/20-pos-entrega.png)

**Entregue** não encerra o caso. Na página do caso, a seção **Depois da entrega** muda conforme o
status.

**1. Protocolo** (caso em *Entregue*)

Informe a **Data do protocolo** e o **Número do protocolo no órgão** e clique em **Registrar
protocolo**. Se a data passar da data-limite, o sistema registra e avisa.

**2. Diligência** (caso em *Protocolado*)

Se o órgão pedir esclarecimento ou documento, clique em **Registrar diligência**. Quando a
resposta for entregue, clique em **Diligência respondida**.

**3. Decisão** (caso em *Protocolado*)

Escolha a **Decisão do órgão**, a **Data da decisão** e, se for o caso, o **Acréscimo mensal
concedido** e o **Retroativo concedido**, e clique em **Registrar decisão**.

- **Deferido** — concedeu exatamente o pedido (o valor pode ficar em branco).
- **Deferido parcialmente** — concedeu menos que o pedido: informe o valor.
- **Indeferido** — caso encerrado, sem êxito a cobrar.

**4. Aditivo** (caso em *Deferido* ou *Deferido parcialmente*)

Quando o termo aditivo ou a apostila for publicado, informe a **Data do aditivo ou apostila**, o
**Acréscimo mensal do aditivo** e o **Retroativo do aditivo** — os valores do termo publicado — e
clique em **Registrar aditivo publicado**. Neste momento o motor **calcula o êxito e gera a
cobrança** (seção 29).

**5. Confirmação do êxito** (caso em *Aditivo publicado*)

O financeiro envia a cobrança ao cliente e clica em **Confirmar cobrança do êxito**. O caso passa
a **Êxito cobrado** e está encerrado; os pagamentos seguem na tela **Financeiro**.

Datas futuras são recusadas; a decisão não pode ser anterior ao protocolo, nem o aditivo anterior
à decisão. No P4, a tela mostra também até quando o órgão tem para decidir, se o prazo estiver
conferido na base curada.

## 23. Encerrar um caso sem protocolo

Para caso que não vai ser protocolado — o cliente desistiu, o prazo foi perdido ou o impedimento
não vai cessar.

1. Na página do caso, em **Encerrar o caso sem protocolo**, escreva o **Motivo do encerramento**.
2. Clique em **Encerrar o caso**.

O encerramento **não tem volta** e dá início aos 12 meses até a exclusão dos documentos brutos.

**Caso suspenso.** Se um impedimento for registrado com o órgão de um caso em andamento, a página
do caso mostra o aviso **Caso suspenso por conflito de interesse**, com o impedimento, e as ações
ficam bloqueadas até ele ser encerrado (seção 10).

---

# Parte V — Comercial

## 24. Radar do PNCP

![Radar do PNCP](manual/21-radar.png)

Menu **Radar**. Mostra os contratos publicados no PNCP pelos **órgãos monitorados**.

> **Limite importante.** O PNCP só permite consultar por órgão e período — não por fornecedor. Por
> isso o radar **só enxerga contratos de órgãos monitorados**. Para prospectar um fornecedor,
> monitore os órgãos onde ele atua.

**Monitorar um órgão**

![Órgãos monitorados](manual/21b-radar-orgaos.png)

1. O órgão precisa estar cadastrado, com CNPJ (seção 11).
2. No fim da tela do radar, em **Órgãos monitorados**, clique em **Monitorar** na linha do órgão.
3. Clique em **Sincronizar agora** para a primeira carga. Ela busca os contratos publicados nos
   últimos 12 meses e pode levar alguns minutos. Para órgãos grandes, peça a quem administra o
   servidor para rodar a carga inicial por lá (`python -m app.cli radar-sincronizar`).

Daí em diante, a rotina diária sincroniza sozinha. **Tirar do radar** interrompe o
acompanhamento do órgão.

**Buscar**

Use **CNPJ do fornecedor** e/ou **Objeto ou nome do fornecedor contém** e clique em **Buscar**.
Marque **Incluir encerrados** para ver contratos fora de vigência. A coluna **Pedir até** é a
data-limite de protocolo de cada contrato.

**O que fazer com um contrato da lista**

- **Prospectar** — o fornecedor ainda não é cliente nem prospect: cria o prospect no funil;
- **Abrir prospect** — o fornecedor já está no funil;
- **Importar para a carteira** — o fornecedor já é cliente (seção 27).

## 25. Funil comercial e prospects

![Funil comercial](manual/22-funil.png)

Menu **Comercial**. As etapas do funil são: **Prospectado → Raio-X enviado → Proposta enviada →
Fechado** (ou **Perdido**). Os botões no alto filtram por etapa.

**Criar um prospect**

- pelo radar, com **Prospectar** (já nasce com o CNPJ e a razão social do PNCP); ou
- à mão, em **Novo prospect**: **CNPJ**, **Razão social**, **Contato**, **WhatsApp**, **E-mail**
  e **Observações** → **Cadastrar prospect**.

**A página do prospect**

![Página de um prospect](manual/23-prospect.png)

- **Funil** — a etapa atual, as datas e os botões para avançar:
  - **Registrar envio do Raio-X** (exige um Raio-X gerado);
  - **Registrar envio da proposta**;
  - **Fechar negócio (vira cliente)**;
  - **Marcar como perdido** — pede o **Motivo da perda** → **Confirmar perda**. Um prospect
    perdido pode ser reaberto com **Reabrir o prospect**.
- **Contato** — dados de contato e observações → **Salvar contato**.
- **Contratos no radar** — os contratos deste CNPJ publicados pelos órgãos monitorados, com
  **Gerar Raio-X** em cada um.
- **Raios-X gerados** — com o link **Baixar one-pager (PDF)**.
- **Histórico**.

## 26. Raio-X de um contrato

O Raio-X é a estimativa preliminar — o P1. Ele estima, para **um** contrato, a faixa (mínimo,
provável, máximo) do acréscimo mensal em cada instrumento: repactuação pela CCT nova, revisão
pelo fim da 6x1 e reajuste por índice. **Sempre sai rotulado como ESTIMATIVA.**

**Primeiro: as premissas** (admin ou analista, uma vez — e sempre que mudarem)

![Premissas do Raio-X](manual/24b-premissas.png)

**Comercial → Premissas do Raio-X.** O sistema não traz premissa pronta. Cada uma tem três
cenários e uma justificativa:

- Participação da mão de obra no valor mensal (%);
- Variação esperada da convenção coletiva (%);
- Jornada máxima semanal depois do fim da escala 6x1 (horas);
- Dias de trabalho por semana depois do fim da escala 6x1;
- Variação esperada do índice de reajuste em 12 meses (%).

Abra **Definir a premissa** (ou **Alterar a premissa**), informe **Mínimo**, **Provável**,
**Máximo** e a **Justificativa: de onde vem o número**, e clique em **Salvar premissa**. Sem as premissas de um
instrumento, ele fica fora do Raio-X; sem nenhuma, o Raio-X não é gerado. Alterar uma premissa
não muda os Raios-X já gerados.

**Gerar o Raio-X** (comercial, analista ou admin)

![Formulário do Raio-X](manual/24-raio-x.png)

1. Na página do prospect, em **Contratos no radar**, clique em **Gerar Raio-X** no contrato.
2. Informe o **Valor mensal do contrato**. O PNCP não publica o valor mensal: a tela sugere o
   valor global ÷ meses de vigência só como referência — **confira antes de usar**.
3. Opcional — **Postos em escala 6x1**: informe os grupos de postos como o prospect descreveu
   (função, escala, postos, trabalhadores por posto, dias e horas de cobertura por semana). Sem
   eles, a revisão 6x1 fica de fora da estimativa.
4. Confira as **Premissas em vigor** e clique em **Gerar o Raio-X**.
5. De volta à página do prospect, em **Raios-X gerados**, clique em **Baixar one-pager (PDF)**.
6. Envie o one-pager ao prospect e clique em **Registrar envio do Raio-X**.

O one-pager cabe em uma página, traz a data-limite de protocolo, lista as premissas usadas e só
cita norma que esteja conferida na base curada.

## 27. Fechar o negócio e trazer os contratos para a carteira

1. Na página do prospect, clique em **Fechar negócio (vira cliente)** e confirme. O prospect vira
   cliente cadastrado (ou é ligado ao cliente que já tem o mesmo CNPJ).
2. O painel abre a página do cliente. (Mais tarde, o botão **Abrir cadastro do cliente**, na
   página do prospect, leva ao mesmo lugar.)
3. Em **Publicados no PNCP, fora da carteira**, clique em **Importar para a carteira** no
   contrato.
4. Na tela **Importar contrato do PNCP**, confira o que o PNCP não informa: **Número do
   contrato**, **Categoria**, **Esfera**, **Início** e **Fim da vigência** e **Valor mensal**.
5. Clique em **Importar para a carteira**. O órgão é localizado pelo CNPJ (ou criado).
6. Complete o cadastro do contrato (índice, sindicato laboral, prorrogação, postos — seção 13) e
   registre as **condições de cobrança** quando o caso for aberto (seção 28).

---

# Parte VI — Financeiro

## 28. Condições de cobrança do caso

![Condições de cobrança do caso](manual/27-honorarios.png)

Na página do caso, a seção **Honorários e cobranças** mostra as condições em vigor. Quem registra
é o admin, o comercial ou o financeiro.

1. Abra **Registrar as condições contratadas** (ou **Alterar as condições contratadas**).
2. Preencha:
   - **Valor fixo (R$), cobrado na entrega** — em branco, se não houver parte fixa;
   - **Êxito (%)** e **Parcelas do êxito**;
   - **Comercial que trouxe o cliente** e **Comissão do comercial (%)**;
   - **Advogado parceiro** e **Comissão do advogado (% do êxito)**.
3. Clique em **Salvar condições**.

Sem registro, valem os padrões da LICITME (a seção mostra “Origem: Padrão da LICITME”) — e, nesse
caso, não há parte fixa. **Registre as condições antes da aprovação do dossiê**, porque a parte
fixa é cobrada na entrega. Depois de gerada a cobrança do êxito, as condições não mudam mais.

## 29. Painel financeiro, pagamentos e comissões

![Painel financeiro](manual/25-financeiro.png)

Menu **Financeiro** (admin e financeiro).

**O que é cobrado, e quando**

| Cobrança | Nasce quando | Valor | Vencimento |
|---|---|---|---|
| **Parte fixa** | o dossiê é aprovado (Entregue) | o valor fixo contratado | 10 dias depois da entrega |
| **Êxito** | o aditivo publicado é registrado | percentual × acréscimo mensal concedido × 12, **mais** o mesmo percentual sobre o retroativo | 1ª parcela 10 dias depois do registro; as demais, de mês em mês |
| **Mensalidade** | a rotina mensal roda, para cada Gestão Contínua vigente | a mensalidade contratada | o dia de vencimento combinado |

O êxito sobre os 12 meses é parcelado; o êxito sobre o retroativo entra inteiro na primeira
parcela.

**A tela**

- No alto: **A receber**, **Vencido**, **Recebido** e **Cobranças em aberto**.
- **Êxito calculado, aguardando o envio da cobrança** — os casos em *Aditivo publicado*. Depois de
  enviar a cobrança ao cliente, clique em **Confirmar cobrança do êxito**.
- **Cobranças** — com os filtros **Em aberto**, **Pagas**, **Canceladas** e **Todas**. Clique no
  número da cobrança para abri-la.
- **Comissões** — a **Prevista** (sobre o valor da cobrança) e a **Devida** (sobre as parcelas já
  pagas pelo cliente). O sistema não registra o pagamento da comissão em si.

**A página da cobrança**

![Página de uma cobrança](manual/26-cobranca.png)

- **Registrar um pagamento** — na linha da parcela, informe a **Data do pagamento** e clique em
  **Registrar pagamento**.
- **Desfazer** — corrige um lançamento errado.
- **Como o valor foi calculado** — a memória de cálculo da cobrança, linha a linha, com a origem
  de cada número.
- **Cancelar a cobrança** — só sem parcela paga; exige o **Motivo do cancelamento**.

---

# Parte VII — Carteira

## 30. Gestão Contínua

![Gestão Contínua na página do cliente](manual/28-gestao.png)

A Gestão Contínua (P6) é contratada **por cliente**, na página dele. Com ela, o sistema vigia a
carteira todos os dias.

**Contratar** (admin ou comercial)

1. Na página do cliente, em **Gestão Contínua**, abra **Contratar a Gestão Contínua**.
2. Informe o **Analista responsável**, o **Início**, a **Mensalidade (R$)**, o **Dia de
   vencimento (1 a 28)**, o **Comercial que trouxe o cliente** e a **Comissão do comercial (%)**.
3. Clique em **Contratar**.

**O que a rotina diária faz** (roda sozinha no servidor)

1. sincroniza o radar;
2. recalcula as datas-limite dos contratos do cliente;
3. **avisa o analista** quando a data-limite entra nos marcos de **90, 60 e 30 dias**;
4. **CCT nova** — havendo convenção conferida na base curada, do mesmo sindicato laboral do
   contrato e com data-base posterior à registrada nele, **abre um caso de repactuação (P2) em
   Rascunho** e avisa;
5. **índice do aniversário** — chegando os 12 meses da data-base do reajuste, com o índice do
   contrato conferido para o mês, **abre um caso de reajuste (P5) em Rascunho** e avisa.

O caso nasce vazio: nada é calculado pela rotina. Se já existe caso do mesmo produto para o
contrato, ela só avisa. Com impedimento com o órgão (ou analista responsável inativo), o caso
**não abre** e sai um alerta “caso não aberto”.

Para a rotina funcionar, mantenha em dia: o **sindicato laboral** e a **data-base da CCT** no
contrato, o **índice de reajuste** e a data do **orçamento estimado**, e a **base curada**
(CCTs e índices conferidos).

**Relatório mensal**

A rotina mensal gera a mensalidade do mês e o **relatório do mês anterior** (PDF por cliente):
contratos vigentes e prazos, pedidos em andamento, valor concedido e alertas. Para gerar à mão:
em **Relatórios mensais**, escolha o **Mês do relatório** e clique em **Gerar relatório**; depois,
**Baixar PDF**. O relatório é uma fotografia: uma vez gerado, não é refeito.

**Encerrar** — na mesma seção, informe o **Último dia da gestão** e clique em **Encerrar**.

## 31. Alertas

![Tela de alertas](manual/29-alertas.png)

Menu **Alertas**. Reúne os avisos da rotina diária: **prazo de protocolo**, **convenção coletiva
nova**, **índice publicado** e **caso que não pôde ser aberto**. O botão **Só os meus** filtra os
alertas dirigidos a você. A coluna **Envio** diz por onde o aviso saiu: só no painel, por e-mail
ou por WhatsApp (os dois últimos dependem de configuração no servidor).

Cada alerta é enviado uma vez. Os últimos alertas de um cliente aparecem também na página dele.

## 32. Indicadores

![Tela de indicadores](manual/30-indicadores.png)

Menu **Indicadores**. Nada é digitado aqui: tudo é contado do histórico dos casos e das
cobranças.

- **Dossiês entregues** (12 meses e por mês);
- **Taxa de deferimento** — deferidos, no todo ou em parte, entre os pedidos já decididos;
- **Acréscimo mensal concedido** e retroativo;
- **Receita faturada** e recebida, por linha de produto;
- **Tempo médio por etapa**, em dias corridos (só etapas já concluídas).

---

# Parte VIII — Referência

## 33. Rotina sugerida para cada perfil

**Analista**

- *Todo dia:* abrir a **Fila de produção** (os primeiros da lista são os mais urgentes) e os
  **Alertas** (**Só os meus**). Abrir os casos em **Rascunho** criados pela Gestão Contínua e
  pedir os documentos ao cliente.
- *Toda semana:* conferir a **Base curada** — índices aguardando conferência, CCTs novas,
  normas alteradas. Acompanhar os casos em **Protocolado** e **Em diligência**.
- *Quando um índice ou convenção sair:* cadastrar/importar e **conferir na fonte**.

**Comercial**

- *Todo dia:* **Radar** (contratos novos dos órgãos monitorados) e **Comercial** (funil).
- *Ao fechar:* importar os contratos para a carteira, completar o cadastro e registrar as
  condições de cobrança.
- *Sempre:* manter contato e observações do prospect atualizados.

**Financeiro**

- *Todo dia:* **Financeiro** — cobranças vencidas e êxitos aguardando envio.
- *Ao receber:* registrar o pagamento da parcela, com a data.
- *Todo mês:* conferir as mensalidades geradas e as comissões devidas.

**Admin**

- *Ao entrar alguém:* criar o usuário; *ao sair:* desativar.
- *Sempre que houver vínculo com órgão:* registrar o impedimento **antes** de qualquer caso.
- *Toda semana:* abrir a **Prontidão** e resolver o que estiver em **Falha** ou **Atenção**.

## 34. LGPD no dia a dia

- **Sem termo, sem documento.** Registre o termo de confidencialidade antes de pedir qualquer
  arquivo ao cliente.
- **Não guarde cópias fora do sistema.** Os arquivos ficam cifrados no painel; cópia em e-mail,
  pasta local ou WhatsApp foge da proteção.
- **Mascare a folha** assim que conferir o vínculo empregado → posto.
- **A folha nunca vai como anexo** do dossiê.
- **Tudo fica registrado** — quem viu, baixou, validou e aprovou, com data e hora. O histórico
  não pode ser alterado nem apagado.
- **Exclusão automática.** Doze meses depois do encerramento do caso, o arquivo bruto e o texto
  lido são apagados; ficam os campos extraídos e o resumo de integridade.
- **Não use documentos reais com a IA simulada.** Se a tela mostrar “IA simulada”, o ambiente é
  de demonstração.

## 35. Problemas comuns

| O que aparece | Por quê | O que fazer |
|---|---|---|
| O caso não abre: **conflito de interesse** | Há impedimento ativo com o órgão. | Falar com o admin. Só segue quando o impedimento for encerrado. |
| Não consigo enviar documento | Falta o termo de confidencialidade. | **Registrar termo** (seção 15). |
| Documento **Processando** há muito tempo | A tarefa pode ter se perdido. | Depois de 10 minutos, abrir o documento → **Reprocessar**. |
| Documento **Falhou** | Leitura, IA ou fila falharam. | Ler a mensagem; **Reprocessar**, **Preencher manualmente** ou remover e enviar de novo. |
| Não aparece **Concluir validação** | Ainda há pendência. | A tela lista o que falta: campo pendente, tipo a confirmar, folha sem mascarar. |
| O cálculo diz que o recálculo **não reproduz** o valor da planilha | A forma de cálculo de alguma rubrica não reproduz o valor da proposta. | Rever **Como é calculada** e a **Base do percentual** da rubrica indicada. |
| O reajuste (P5) recusa um número-índice | O mês aguarda conferência — ou não foi cadastrado. | **Base curada → Índices**: cadastrar/importar e **Conferi na fonte**. |
| A revisão 6x1 (P3) diz que não há faixa de jornada conferida | A base curada não tem a jornada, ou ela não foi conferida. | **Base curada → Jornada e parâmetros legais**. |
| A revisão tributária (P4) recusa o ano de referência | Falta alíquota conferida de algum dos cinco tributos. | **Base curada → Alíquotas** (cadastre zero, se não for devido). |
| Auditoria reprova por **algarismo fora de marcador** | Há número digitado à mão no texto. | Editar o modelo e trocar o número pelo marcador. |
| Auditoria reprova por **norma fora da base** | A norma citada não está cadastrada, conferida ou em vigor. | Cadastrar e conferir a norma, ou tirar a citação. |
| Auditoria reprova por **cálculo desatualizado** | O cálculo foi feito com versão antiga do motor, ou um dado mudou. | Voltar ao cálculo e **Calcular de novo**. |
| Redação ou auditoria “parada” | A tarefa em segundo plano se perdeu. | Depois de 30 minutos, a tela permite refazer. |
| Não vejo o botão **Aprovar** | Só analista com registro profissional aprova. | Pedir ao admin para conferir o perfil e o registro em **Equipe**. |
| A aprovação recusa a senha | A aprovação pede a sua senha de acesso, de novo. | Digitar a senha de acesso ao painel. |
| O radar não mostra um contrato | O órgão não é monitorado, ou não foi sincronizado. | **Radar → Órgãos monitorados → Monitorar** e **Sincronizar agora**. |
| O Raio-X não é gerado | Faltam as premissas. | Admin ou analista: **Comercial → Premissas do Raio-X**. |
| A Gestão Contínua não abriu o caso | Sindicato diferente do cadastro, CCT ou índice não conferidos, caso já aberto ou impedimento. | Ver o alerta “caso não aberto” e conferir contrato e base curada. |
| Esqueci a senha | Só um administrador define outra. | Pedir a um administrador: **Equipe → Redefinir senha** (seção 8). |
| Mensagem vermelha no alto da tela | O sistema recusou a ação e diz o motivo. | Ler a mensagem: ela diz o que falta. |

## 36. Glossário

- **Aditivo / apostila** — o termo que formaliza o novo valor do contrato. A repactuação e a
  revisão saem por aditivo; o reajuste por índice, por apostilamento.
- **Base curada** — cadastros que só valem depois de conferidos por uma pessoa na fonte oficial.
- **CCT** — convenção coletiva de trabalho.
- **Data-base** — data a partir da qual a convenção (ou o reajuste) produz efeitos.
- **Data-limite de protocolo** — último dia para protocolar o pedido: a véspera do fim da
  vigência ou da assinatura da prorrogação, o que vier primeiro.
- **Êxito** — honorário calculado sobre o que o órgão concedeu, cobrado depois do aditivo.
- **Interregno** — o intervalo mínimo de um ano exigido para repactuar ou reajustar.
- **Marcador** — o código entre chaves duplas (`{{acrescimo_mensal}}`) que o sistema troca pelo
  valor calculado ou pela norma da base.
- **Memória de cálculo** — a lista de todos os números do cálculo, cada um com a sua origem.
- **Motor de cálculo** — a parte do sistema que faz todas as contas, sem IA.
- **One-pager** — o PDF de uma página do Raio-X.
- **PNCP** — Portal Nacional de Contratações Públicas.
- **Repactuação** — atualização do contrato de mão de obra dedicada pela variação dos custos da
  convenção coletiva.
- **Retroativo** — o acréscimo devido entre o início dos efeitos e a data do aditivo.

## 37. Onde está o resto da documentação

| Documento | Para quem | Conteúdo |
|---|---|---|
| `README.md` | todos | Visão geral, instalação para desenvolvimento, pendências. |
| `docs/IMPLANTACAO.md` | quem administra o servidor | Instalação em produção, cópias de segurança, rotinas agendadas, verificação. |
| `docs/INGESTAO.md` | analista, técnico | Documentos, extração e LGPD em detalhe. |
| `docs/PRODUCAO.md` | analista, técnico | Cálculo, redação, auditoria, revisão e entregáveis em detalhe. |
| `docs/CARTEIRA.md` | comercial, financeiro, técnico | Radar, funil, acompanhamento, financeiro e Gestão Contínua em detalhe. |
| `docs/METODO.md` | analista, responsável técnico | As fórmulas do motor de cálculo. |
| `docs/NORMAS.md` | analista | Como manter a base curada. |
