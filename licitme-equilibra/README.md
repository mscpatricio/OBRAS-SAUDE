# EQUILIBRA·IA

Sistema **interno** da LICITME ADMTEC (Macapá-AP) para produzir dossiês de reequilíbrio
econômico-financeiro prontos para protocolo (repactuação, revisão, reajuste).
Não é SaaS: quem opera são os analistas; o cliente envia documentos e recebe arquivos finais.

**Manual de uso, passo a passo e com as telas:** [`docs/MANUAL.md`](docs/MANUAL.md)
(o mesmo conteúdo em PDF, para imprimir ou enviar à equipe: [`docs/MANUAL.pdf`](docs/MANUAL.pdf);
`make manual` gera o PDF de novo depois de alterar o texto).

Especificação completa: [`docs/ROTEIRO-MESTRE.md`](docs/ROTEIRO-MESTRE.md).
Regras do motor de cálculo: [`docs/METODO.md`](docs/METODO.md). Ingestão de documentos e LGPD:
[`docs/INGESTAO.md`](docs/INGESTAO.md). Do cálculo ao pacote de entrega:
[`docs/PRODUCAO.md`](docs/PRODUCAO.md). Base curada: [`docs/NORMAS.md`](docs/NORMAS.md). Radar,
comercial, financeiro e Gestão Contínua: [`docs/CARTEIRA.md`](docs/CARTEIRA.md).

## Regras que nenhum módulo pode quebrar

1. **A IA nunca calcula** — todo número sai do motor em Python, com `Decimal`, testado.
2. **A IA nunca inventa norma** — toda citação vem da base curada.
3. **Revisão humana obrigatória** — nenhum dossiê vai a `ENTREGUE` sem aprovação registrada de analista.
4. **Rastreabilidade** — cada número aponta para sua origem.
5. **Conflito de interesse bloqueia** — com impedimento ativo, o caso não abre; se o impedimento
   surgir depois, o caso em andamento fica suspenso.
6. **Prazo é o produto** — a data-limite de protocolo de cada contrato fica sempre em destaque.
7. **LGPD** — criptografia em repouso, acesso por perfil, exclusão automática, IA sem retenção.

## Situação: Fases 1 a 6 implementadas, mais o pacote de operação (prontidão, carga de índices, agendador e implantação)

| Fase | Conteúdo | Situação |
|---|---|---|
| 1 | Projeto, banco, migrações, autenticação por perfil, cadastros, fila de produção | **Feita** |
| 2 | Motor de cálculo (2.1 a 2.7) | **Feita** |
| 3 | Ingestão (upload, OCR, classificador, extrator, validação de campos) | **Feita** — com IA simulada; falta medir com a API real |
| 4 | Redação, auditoria e entregáveis (P2 · repactuação) | **Feita** — com IA simulada; falta medir com a API real |
| 5 | Radar, Gestão Contínua e financeiro | **Feita** — testes com respostas gravadas; a consulta real ao PNCP foi validada em 11/12/2026 (ver `docs/CARTEIRA.md`) |
| 6 | Módulos 6x1 (P3) e tributário (P4) em produção | **Implementada** — demonstrada com base curada e normas fictícias e IA simulada; faltam os dois atos humanos do aceite: conferir a base curada na fonte oficial e o analista responsável aprovar os dossiês de exemplo |
| 7 | Operação: P5 em produção, prontidão (`verificar`), carga de índices, agendador e pacote de implantação | **Feita** — pilha Docker construída e testada em 11/12/2026 (PostgreSQL, Redis, worker, agendador, HTTPS local, cópia e restauração); falta rodar `verificar --tudo` no servidor da LICITME com a chave da IA (ver `docs/IMPLANTACAO.md`) |

O que já funciona:

- Login por sessão, 4 perfis (`admin`, `analista`, `comercial`, `financeiro`), proteção CSRF.
- Cadastro de clientes (CNPJ numérico e alfanumérico validado), contratos e postos.
- Cadastro de **órgãos contratantes identificados por CNPJ**: contratos e impedimentos apontam para
  o mesmo cadastro, então "SESA" e "Secretaria de Estado da Saúde" não são mais órgãos diferentes.
- Cadastro de impedimentos da equipe e **bloqueio da abertura de caso** quando há impedimento
  ativo com o órgão contratante; a tentativa bloqueada fica no log.
- **Suspensão dos casos em andamento** quando surge um impedimento com o órgão: o caso não muda
  de etapa enquanto o impedimento estiver vigente (ver "Conflito de interesse" abaixo).
- Abertura de caso por contrato (P2 a P5) ou por carteira do cliente (P1), em `RASCUNHO`. A Gestão
  Contínua (P6) não é caso: é contratada na página do cliente.
- Fila de produção ordenada pela menor data-limite de protocolo, com filtro por status e analista
  e alertas de 90/60/30 dias.
- Máquina de estados do caso, já com a trava da regra 3 (sem aprovação não há entrega).
- Log de eventos somente-inserção (quem fez o quê e quando).
- Todas as tabelas da seção 4 do roteiro criadas por migração Alembic.
- **Motor de cálculo** (`app/motor/`): planilha IN 05/2017, repactuação, dimensionamento 6x1 → 5x2,
  tributário IBS/CBS, reajuste por índice, desconto do que já foi pago e prazos. Cada cálculo
  devolve a memória de cálculo com a origem de cada número.
- **Ingestão de documentos** (`app/ingestao/`, detalhes em `docs/INGESTAO.md`):
  - o caso só recebe documentos depois de registrado o **termo de confidencialidade** do cliente;
  - upload de PDF, PNG e JPEG, **cifrado (Fernet) antes de ser gravado**; sem `FERNET_KEY` o
    sistema recusa o upload;
  - leitura do texto por página, com **OCR** (Tesseract) quando o PDF não tem camada de texto;
  - **classificador** (Haiku) e **extrator** (Sonnet) com saída validada por Pydantic, um retry
    com a mensagem de erro e no máximo 2 tentativas; cada campo traz página, trecho e confiança;
  - o Python **confere se o trecho citado existe na página citada**: campo só é aceito sozinho
    com valor, confiança ≥ 0,85 e trecho localizado; o resto vai para a tela de validação;
  - tela **Validação de campos** lado a lado com a página do documento, com o trecho destacado;
  - **CPF nunca é guardado nem enviado à IA**; o nome do empregado é mascarado depois do vínculo
    empregado → posto; quem viu e quem baixou cada documento fica no log;
  - rotina diária que **exclui os arquivos brutos 12 meses depois do encerramento** do caso;
  - fila de processamento no próprio servidor (desenvolvimento) ou no Redis com worker RQ.
- **Produção do dossiê de repactuação** (detalhes em `docs/PRODUCAO.md`):
  - tela **Cálculo**: o Python propõe a base de incidência de cada rubrica, o analista confere, e
    o motor só segue se a planilha recalculada **fechar com o valor contratado**;
  - **redator** (IA) escreve nota técnica, requerimento e resumo como **modelos com marcadores**
    (`{{acrescimo_mensal}}`, `{{norma:L14133-ART-135}}`): os números são postos pelo sistema a
    partir do cálculo, e algarismo escrito à mão no texto é reprovado;
  - tela **Normas**: base curada com cadastro, conferência na fonte oficial e vigência; o redator
    só cita norma conferida e em vigor;
  - **auditoria determinística** (marcadores, números iguais aos do motor, normas, prazo, somas,
    anexos, impedimento) — ninguém dispensa — e **auditor de IA**, cujos bloqueantes só passam
    com correção ou dispensa justificada;
  - **revisão humana**: só analista com registro profissional aprova, com a senha de novo; ficam
    gravados nome, registro, data e hora;
  - **entregáveis**: PDF do dossiê com paginação contínua e anexos, XLSX com fórmulas, DOCX do
    requerimento, PDF do resumo para a diretoria e um zip com LEIA-ME — minuta com marca d'água
    antes da aprovação, pacote final cifrado depois.
- **Produção dos dossiês de revisão 6x1 (P3) e de revisão tributária (P4)** — mesma esteira da
  repactuação (cálculo → redação → auditoria → revisão humana → pacote), com o que é próprio de
  cada produto (detalhes em `docs/PRODUCAO.md`):
  - **Base curada → Jornada e parâmetros legais**: faixas de jornada (horas e dias por semana,
    com a data em que passam a valer), promulgação, carência dos terceirizados, limite de horas
    extras e prazo de decisão do órgão; **Base curada → Alíquotas tributárias**: ISS, PIS, Cofins,
    CBS e IBS por ano (e por município, quando houver). Tudo com fonte, e **o cálculo só usa o que
    uma pessoa conferiu**; alterar um valor desfaz a conferência e envelhece os cálculos feitos;
  - **P3**: o analista informa, por posto da planilha, escala, postos de trabalho, trabalhadores
    por posto e cobertura semanal, com a fonte; o motor diz quantos trabalhadores faltam e quanto
    custa, e compara com horas extras quando pedido. O dossiê traz o dimensionamento antes ×
    depois e a planilha com as mesmas fórmulas;
  - **P4**: o analista escolhe o ano de referência e confirma a natureza de cada rubrica (só
    insumo tributado gera crédito); o motor apura a carga antes × depois. Resultado de redução
    ou neutro é mostrado e **não segue para a redação**. Depois do protocolo, o caso mostra até
    quando o órgão decide, se o prazo estiver conferido na base curada;
  - instruções de redação, marcadores, checagens de soma, demonstrativo do PDF e planilha XLSX
    próprios de cada produto; a escala de trabalho e a folha nunca viram anexo (LGPD).
- **Radar, comercial, financeiro e Gestão Contínua** (detalhes em `docs/CARTEIRA.md`):
  - **Radar do PNCP**: os órgãos monitorados são sincronizados e a busca por CNPJ do fornecedor
    lista os contratos publicados, cada um com a data-limite de protocolo (a API do PNCP só
    consulta por órgão e período, então o radar cobre os órgãos marcados);
  - **funil comercial** (prospect → Raio-X enviado → proposta → fechado/perdido) e **Raio-X**:
    estimativa por instrumento em três cenários, feita pelo motor com premissas definidas pela
    equipe técnica, e **one-pager em PDF sempre rotulado como ESTIMATIVA**;
  - importação do contrato publicado para a **carteira do cliente**;
  - depois da entrega: **protocolo, diligência, decisão e aditivo** registrados no caso;
  - **financeiro**: parte fixa gerada na entrega; **êxito gerado quando o aditivo publicado é
    registrado** (percentual × acréscimo mensal × 12, em parcelas, mais o percentual sobre o
    retroativo), mensalidades, pagamentos e comissões do comercial e do advogado parceiro;
  - **Gestão Contínua**: rotina diária que recalcula prazos, avisa aos 90/60/30 dias e abre em
    `RASCUNHO` o caso de repactuação (CCT nova conferida) ou de reajuste (índice do aniversário
    conferido); alertas no painel, por e-mail e por WhatsApp; **relatório mensal em PDF**;
  - **base curada** de índices e convenções coletivas, com fonte e conferência;
  - **indicadores**: dossiês por mês, tempo por etapa, taxa de deferimento, valor concedido e
    receita por linha.

## Como rodar

Requer Python 3.12 ou superior.

```bash
cd licitme-equilibra
python -m venv .venv && .venv/bin/pip install -e ".[dev]"
cp .env.example .env                    # preencha SECRET_KEY e FERNET_KEY (o arquivo explica como gerar)
.venv/bin/alembic upgrade head          # cria o banco (SQLite por padrão)
.venv/bin/python -m app.cli criar-usuario --nome "Seu Nome" --email voce@licitme.com.br --perfil admin
.venv/bin/uvicorn app.main:app --reload # http://127.0.0.1:8000
```

O primeiro usuário é criado pela linha de comando; os demais, pelo admin na tela **Equipe**.
Analistas precisam de registro profissional (CRC/Corecon). Cada um troca a própria senha em
**Minha senha**; o admin redefine a de quem esqueceu em **Equipe → Redefinir senha**; pelo
terminal: `python -m app.cli redefinir-senha --email ...`.

**Sem servidor próprio:** o arquivo `render.yaml`, na raiz do repositório, publica o sistema na
Render por cliques (painel e rotinas num contêiner só), com o banco num projeto do Supabase; o
login e a senha do primeiro acesso são digitados no formulário de publicação. Passo a passo e
limites dos planos gratuitos em `docs/IMPLANTACAO.md`, seções 12 e 13.

Para ler documentos digitalizados o servidor precisa do Tesseract com o idioma português
(`apt-get install tesseract-ocr tesseract-ocr-por`). Sem `ANTHROPIC_API_KEY`, o desenvolvimento usa
a **IA simulada**: respostas fixas, que só existem para os documentos fictícios de `tests/fixtures/`
(a tela avisa). Com a chave no `.env`, classificação, extração, redação e auditoria passam a usar
a API.

Para gerar os PDFs o servidor precisa das bibliotecas do WeasyPrint
(`apt-get install libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 fonts-dejavu`).
Antes do primeiro dossiê, cadastre e confira as normas na tela **Normas** — a base começa vazia.
Para o 6x1 e o tributário, cadastre e confira também a jornada, os parâmetros legais e as
alíquotas (menu **Base curada**): o sistema não traz nenhum desses valores preenchido.

**O que falta para o primeiro dossiê real?** `python -m app.cli verificar` (ou a tela
**Prontidão**) confere o servidor, a base curada, a equipe e as rotinas e diz o que falta;
`verificar --tudo` testa também a IA, o PNCP e o e-mail de verdade. Para carregar IPCA e INPC
sem digitar: tela **Índices → Importar uma série** (os números entram aguardando conferência).

**Produção com Docker:** `docs/IMPLANTACAO.md` — `docker compose up -d --build` sobe painel,
worker, agendador, PostgreSQL, Redis e proxy com HTTPS; inclui cópia de segurança e restauração.

**Produção (o que o sistema exige):** `AMBIENTE=producao`, `SECRET_KEY` obrigatória, PostgreSQL 16 em UTF-8
(`DATABASE_URL=postgresql+psycopg://...`), atrás de HTTPS (o cookie de sessão passa a ser `Secure`).
Além disso:

- `FERNET_KEY` definida e com cópia segura fora do servidor — sem ela os documentos não abrem;
- `ANTHROPIC_API_KEY` definida (a IA simulada é recusada em produção);
- `FILA_MODO=rq`, Redis no ar e o worker rodando: `rq worker equilibra --url $REDIS_URL`;
- as rotinas agendadas: `python -m app.cli agendador` roda as três nas horas certas (ou use o
  cron do servidor; exemplo em `app/cli.py`). A da LGPD é diária: `python -m app.cli lgpd-excluir`;
- `PNCP_MODO=api` (as respostas gravadas são recusadas em produção) e as rotinas da carteira
  agendadas: `python -m app.cli gestao-diaria` todo dia e `python -m app.cli gestao-mensal` no
  dia 1º. A carga inicial do radar é melhor pela linha de comando
  (`python -m app.cli radar-sincronizar`): o PNCP responde devagar;
- para os alertas saírem do painel: `SMTP_*` (e-mail) e, se houver provedor, `WHATSAPP_URL` e
  `WHATSAPP_TOKEN`.

## Como testar

```bash
.venv/bin/pytest                                             # tudo
.venv/bin/pytest tests/motor --cov=app.motor --cov-fail-under=95   # aceite da Fase 2: motor, cobertura mínima de 95%
.venv/bin/python -m app.motor.demonstracao                   # memória de cálculo de um caso fictício
.venv/bin/pytest tests/test_aceite_fase1.py                  # critério de aceite da Fase 1
.venv/bin/pytest tests/test_aceite_fase3.py                  # critério de aceite da Fase 3 (IA simulada)
.venv/bin/pytest tests/producao/test_aceite_fase4.py         # critério de aceite da Fase 4 (IA simulada)
.venv/bin/pytest tests/fase5/test_aceite_fase5.py            # critério de aceite da Fase 5 (PNCP gravado)
.venv/bin/pytest tests/producao/test_aceite_fase6.py         # Fase 6: dossiês de exemplo de P3 e P4 (base curada fictícia, IA simulada)
.venv/bin/python tests/fixtures/gerar_documentos.py          # regera os documentos fictícios e as respostas fixas

# a mesma suíte contra o PostgreSQL (use um banco descartável: as tabelas são recriadas a cada teste)
EQUILIBRA_TESTE_DATABASE_URL=postgresql+psycopg://usuario@localhost/equilibra_teste .venv/bin/pytest
```

Roteiro manual do aceite: (1) entre como analista, cadastre cliente, órgão, contrato e posto e abra
um caso — ele aparece na fila com a data-limite; (2) entre como admin, registre em **Impedimentos**
um vínculo com o órgão do contrato — o caso aberto passa a aparecer como "Suspenso · conflito de
interesse"; (3) tente abrir outro caso para esse contrato — a tela mostra "Caso bloqueado por
conflito de interesse" e nada é criado.

Roteiro manual do aceite da Fase 3 (sem chave da API, com a IA simulada): (1) entre como
analista, abra um caso e registre o termo de confidencialidade; (2) envie de uma vez os cinco PDFs
de `tests/fixtures/` — a lista se atualiza sozinha e o caso passa a "Validação de campos", com
100 campos extraídos e 92% aceitos automaticamente; (3) abra a nota fiscal digitalizada, confirme
o tipo sugerido pela IA (72%) e veja os 8 campos lidos por OCR; (4) abra cada documento com
pendência, clique em "ver na p. N" para ver o trecho destacado na página e confirme, corrija ou
marque "Não consta"; (5) na folha, conclua o vínculo e mascare os dados pessoais; (6) de volta ao
caso, "Concluir validação" leva o caso a "Calculando".

Roteiro manual do aceite da Fase 4 (IA simulada): (1) em **Normas**, cadastre e confira os seis
códigos que os textos de demonstração citam (lista em `docs/NORMAS.md`); (2) abra um caso de
repactuação, registre o termo e envie `contrato.pdf`, `planilha_proposta.pdf` e `cct.pdf` de
`tests/fixtures/`; valide os campos pendentes e conclua a validação; (3) em **Cálculo**, confira
as bases propostas; no vale-transporte escolha "Fixo + percentual" (R$ 220,00 fixos, percentual
sobre o módulo 1, sem ficar negativo); ligue o salário-base ao piso da CCT e o vale-alimentação
ao valor diário da CCT × 20 dias; informe a data provável do aditivo (01/02/2027), calcule e
conclua — acréscimo mensal de R$ 3.043,20; (4) a redação começa
sozinha; em **Dossiê**, baixe as minutas e envie para a auditoria; (5) na revisão humana, informe
a chance, a senha e aprove — o zip com os quatro arquivos fica disponível; (6) para ver a
auditoria reprovar, antes de auditar edite o requerimento e troque `{{retroativo}}` por
`R$ 3.403,20`: o caso volta para "Redigindo" com o achado apontando o trecho.

Roteiro manual da Fase 6 (IA simulada; **os valores abaixo são fictícios, só para ver o fluxo** —
em produção entram os valores conferidos na fonte oficial): (1) em **Normas**, cadastre e confira
os dez códigos que os textos de demonstração citam (lista em `docs/NORMAS.md`); (2) **6x1** — em
**Base curada → Jornada e parâmetros legais**, cadastre duas faixas (44 h e 6 dias desde
01/01/2000; 40 h e 5 dias desde 01/11/2026), a promulgação (01/05/2026), a carência (6 meses) e o
limite de horas extras (10 h), e confira cada linha; abra um caso de "Dossiê de Revisão 6x1",
registre o termo, envie `contrato.pdf` e `planilha_proposta.pdf` e valide os campos; em
**Cálculo**, informe escala 6x1, 10 postos, 1 trabalhador por posto, cobertura de 44 h em 6 dias,
a fonte e a data de referência 01/01/2027 — acréscimo mensal de R$ 8.543,00 (de 10 para 12
trabalhadores); conclua, audite e aprove; (3) **tributário** — em **Base curada → Alíquotas
tributárias**, cadastre para 2027 ISS 5, PIS 0, Cofins 0, CBS 9 e IBS 1 e confira as cinco; abra
um caso de "Dossiê de Revisão Tributária" com os mesmos dois documentos; em **Cálculo**, escolha
2027 e mantenha as naturezas propostas — acréscimo mensal de R$ 2.632,40 (carga efetiva de 8,65%
para 14,81%); conclua, audite e aprove. Em cada caso o zip sai com os quatro arquivos.

## Quem pode o quê

| Operação | admin | analista | comercial | financeiro |
|---|:-:|:-:|:-:|:-:|
| Consultar fila, clientes, contratos, casos, impedimentos | ✓ | ✓ | ✓ | ✓ |
| Cadastrar e editar clientes, contratos e postos | ✓ | ✓ | ✓ | |
| Cadastrar órgão contratante | ✓ | ✓ | ✓ | |
| Corrigir órgão já cadastrado (nome, sigla, CNPJ) | ✓ | | | |
| Abrir caso; encerrar caso sem protocolo (com motivo) | ✓ | ✓ | | |
| Registrar termo, enviar, ver, baixar e validar documentos | ✓ | ✓ | | |
| Baixar o original de folha já mascarada | ✓ | | | |
| Cadastrar e encerrar impedimentos | ✓ | | | |
| Gerenciar a equipe | ✓ | | | |
| Cadastrar e conferir normas da base curada | ✓ | ✓ | | |
| Cadastrar e conferir alíquotas, faixas de jornada e parâmetros legais (os demais só consultam) | ✓ | ✓ | | |
| Calcular, redigir, editar textos, auditar, dispensar achado da IA | ✓ | ✓ | | |
| Baixar minutas e o pacote final | ✓ | ✓ | | |
| Aprovar ou devolver o dossiê (exige registro profissional) | | ✓ | | |
| Radar, funil comercial, Raio-X | ✓ | ✓ | ✓ | |
| Definir premissas do Raio-X; cadastrar e conferir índices e CCTs | ✓ | ✓ | | |
| Registrar protocolo, diligência, decisão e aditivo | ✓ | ✓ | | |
| Definir condições de cobrança do caso | ✓ | | ✓ | ✓ |
| Financeiro: pagamentos, cancelamentos, confirmar cobrança do êxito | ✓ | | | ✓ |
| Ativar e encerrar a Gestão Contínua | ✓ | | ✓ | |
| Ver alertas, indicadores e relatórios mensais | ✓ | ✓ | ✓ | ✓ |

## Conflito de interesse

- O órgão é identificado pelo **CNPJ**. O contrato guarda o órgão e, quando for o caso, a
  **unidade** (ex.: uma secretaria municipal que usa o CNPJ da prefeitura). O impedimento vale para
  o órgão inteiro, isto é, para todas as unidades sob o mesmo CNPJ.
- **Caso novo:** não abre se houver impedimento vigente com o órgão de qualquer contrato do caso.
- **Caso em andamento:** fica suspenso enquanto houver impedimento vigente. A suspensão não é um
  status gravado: é verificada a cada consulta, então começa na data de início do impedimento e
  termina sozinha quando ele é encerrado. Suspenso, o caso não muda de etapa.
- A suspensão alcança os casos de `RASCUNHO` até `EM_DILIGENCIA`. Depois da decisão do órgão
  (`DEFERIDO`, `DEFERIDO_PARCIAL`, `INDEFERIDO`, `ADITIVO_PUBLICADO`, `EXITO_COBRADO`) restam
  só atos de registro e cobrança, que não são suspensos.
- Registrar e encerrar impedimento grava no log, caso a caso, quem foi suspenso e quem foi liberado.
- Órgãos vindos da migração 0002 (nomes digitados na Fase 1) ficam com "CNPJ pendente" até o
  admin completar o cadastro.

## Estrutura

```
app/
├── main.py, config.py, cli.py, agendador.py (rotinas diárias e mensais sem depender do cron)
├── dominio/      enumerações e validadores (CNPJ, valores em formato brasileiro, chave do órgão)
├── db/           modelos SQLAlchemy 2, tipo DecimalExato, migrações Alembic
├── servicos/     autenticação, eventos, conflito de interesse, impedimentos, casos (máquina de estados),
│                 documentos (termo, upload, validação, mascaramento), cofre (Fernet), lgpd (exclusão),
│                 calculo (documentos → motor; calculo_6x1 e calculo_tributario para P3 e P4),
│                 producao (redação, auditoria, revisão, entrega),
│                 comercial (funil, premissas, Raio-X), acompanhamento (protocolo → aditivo),
│                 financeiro (cobranças, pagamentos, comissões), gestao (rotinas diária e mensal),
│                 indicadores, prontidao (o que falta para o primeiro dossiê real)
├── ia/           cliente da API da Anthropic e IA simulada (respostas fixas para testes)
├── ingestao/     M1 — ocr, classificador, extrator, schemas Pydantic, pipeline, fila (local ou RQ)
├── motor/        M2 — cálculo em Python puro, um módulo por regra (2.1 a 2.8) + honorarios.py + base.py
├── painel/       M7 — rotas, formulários, templates Jinja2 + HTMX, CSS (Tailwind)
├── redator/      M3 — marcadores, prompts e redator (modelos com marcadores, validados em Python)
├── auditor/      M4 — checagens determinísticas e auditor de IA
├── entregaveis/  M5 — xlsx (fórmulas; xlsx_6x1 e xlsx_tributario), docx, pdf (WeasyPrint), pacote
│                 (zip), carteira (one-pager do Raio-X e relatório mensal)
├── base_curada/  M8 — normas, índices, convenções coletivas, alíquotas, faixas de jornada e
│                 parâmetros legais (cadastro e conferência); importacao (séries do IBGE e CSV,
│                 sempre "aguardando conferência")
├── radar/        M6 — pncp (API de consulta e respostas gravadas), alertas (e-mail e WhatsApp)
tests/            motor/ (casos da seção 7, com a conta à mão no comentário), ingestao/, producao/
                  (Fases 4 e 6, com os aceites do upload ao zip), fase5/ (radar, comercial, financeiro,
                  gestão, telas e o aceite), aceite das Fases 1 e 3, autenticação, modelo;
                  fixtures/ com os documentos fictícios, as respostas fixas da IA e as respostas
                  gravadas do PNCP
docs/             MANUAL.md e MANUAL.pdf (manual de uso; telas e gerador do PDF em docs/manual/),
                  ROTEIRO-MESTRE.md, METODO.md, INGESTAO.md, PRODUCAO.md, NORMAS.md, CARTEIRA.md,
                  IMPLANTACAO.md
Dockerfile, docker-compose.yml, implantacao/   produção num servidor só: proxy HTTPS, cópia e restauração
```

Decisões técnicas que valem conhecer:

- **Dinheiro nunca passa por float.** As colunas usam `DecimalExato`: `NUMERIC` no PostgreSQL e
  texto no SQLite (que não tem decimal nativo). Gravar `float` nessas colunas é erro. O motor
  também recusa `float` na entrada.
- **Nenhum parâmetro legal está no código do motor.** Jornadas, alíquotas, índices e percentuais
  de encargos chegam como dados, cada um com a sua origem. Parâmetro da base curada sem data de
  conferência é recusado. As decisões de interpretação de cada regra estão em `docs/METODO.md`.
- **Valores digitados** seguem o padrão brasileiro (`85.000,10`). Uma entrada ambígua como `85.000`
  é recusada com pedido de vírgula, em vez de adivinhada.
- **CSS sem CDN.** O `app.css` gerado e o `htmx.min.js` ficam versionados; o sistema roda sem Node
  e sem chamadas a terceiros. Depois de mexer em templates: `make css`.
- **Enumerações** são gravadas como texto (sem `ENUM` nativo), para valores novos não exigirem
  migração de tipo.

## Pendências e riscos conhecidos

Do pacote de operação (detalhes em `docs/IMPLANTACAO.md`):

- **A IA real ainda não foi exercitada por quem escreveu o sistema**: não havia chave da API no
  ambiente de desenvolvimento. `python -m app.cli verificar --ia` faz a primeira chamada real a
  cada modelo configurado; a qualidade da extração e dos textos só se mede com documentos reais.
- **A pilha Docker foi testada com `localhost`**: a emissão do certificado público, o envio de
  e-mail e o WhatsApp só se confirmam no servidor da LICITME (`verificar --smtp`).
- **A importação de índices não confere nada.** Ela traz do IBGE (IPCA e INPC) ou de um CSV o
  número e a fonte; quem confere é uma pessoa, mês a mês ou em lote. IGP-M, INCC e IST não têm
  fonte automática: entram por CSV montado pela equipe.
- **A tela Prontidão mede o mínimo, não a suficiência**: "P2 pode ser produzido" quer dizer que
  há norma conferida, não que as normas certas para aquele caso estão lá.
- **Regra 2.6 (desconto do que o índice já cobriu) não está ligada a P3 e P4**: o motor a calcula
  e testa, mas decidir quando ela se aplica a um pedido de revisão é do responsável técnico.
- **Convenção do mês do índice no P5** (mês anterior à data-base e doze meses depois) é proposta
  da tela, ajustável caso a caso; confirmar com o responsável técnico qual regra a LICITME adota.
- **Docker Hub**: as imagens oficiais (Python, PostgreSQL, Redis, Caddy) vêm de lá; servidores
  sem conta podem bater no limite de downloads anônimos na primeira construção.

Da Fase 6 (detalhes e decisões de interpretação em `docs/PRODUCAO.md` e `docs/METODO.md`):

- **O aceite da fase depende de duas pessoas, e o código não as substitui.** O roteiro pede "base
  curada conferida" e "dossiês de exemplo de P3 e P4 aprovados pelo analista responsável". O que
  está demonstrado (testes e roteiro manual) é o caminho inteiro com **jornada, prazos, alíquotas
  e normas fictícios** e textos da IA simulada. Falta: (a) a equipe cadastrar e conferir, na fonte
  oficial, o que a EC nº 141/2026 e a LC nº 214/2025 de fato dizem; (b) o analista responsável
  aprovar os dois dossiês de exemplo com esses valores.
- **Nenhum parâmetro legal foi verificado por quem escreveu o sistema.** Jornada máxima, dias de
  trabalho, promulgação, carência, limite de horas extras, alíquotas de CBS/IBS e prazo de decisão
  entram como dados. Os códigos de norma dos textos de demonstração (`EC-141-2026`,
  `LC214-2025-ART-373-377` etc.) são rótulos de teste.
- **"Novo BDI" (P4) não é recalculado.** O roteiro pede; não define a fórmula. O dossiê mostra a
  parcela de tributos (carga efetiva antes → depois) e diz isso em nota. Se a LICITME quiser o
  BDI recomposto, é preciso definir a fórmula com o responsável técnico.
- **Sem retroativo em P3 e P4.** O pedido é o acréscimo mensal a partir da data de referência
  (P3) ou do ano de referência (P4). Valores já vencidos não são calculados.
- **Fórmula tributária simples** (a do roteiro): diferença de carga sobre o valor mensal, crédito
  só de CBS e IBS sobre insumos tributados. Não modela tributo por dentro × por fora, créditos de
  PIS/Cofins não cumulativos, Simples Nacional, regimes específicos nem alíquotas de transição
  diferentes dentro do mesmo ano. A natureza de cada rubrica (folha, insumo, outro) é escolha do
  analista; a proposta inicial segue os módulos da IN 05/2017. **Validar com o responsável
  técnico antes do primeiro dossiê real.**
- **P3: um grupo por posto da planilha.** Posto com turnos de cobertura diferentes precisa estar
  separado em linhas na planilha da proposta. O custo do trabalhador a mais é o "valor mensal por
  empregado" da planilha validada (não se recompõe a planilha com custos de admissão, uniforme
  inicial etc.). O acréscimo pode ser fracionário (fração do folguista).
- **P4 com redução ou resultado neutro** fica registrado no cálculo e não vira dossiê: o sistema
  não redige pedido de acréscimo sem acréscimo, e não há modelo de "comunicado de redução".
- **Cálculos de repactuação feitos antes desta versão precisam ser refeitos**: o motor passou a
  0.4.0 e a auditoria reprova cálculo de outra versão (basta "Calcular de novo").
- Casos P6 abertos antes desta fase continuam no banco, mas não se abrem novos.
- **Escala de trabalho** enviada ao caso fica guardada e cifrada, sem extração e fora dos anexos.

Da Fase 5 (detalhes e decisões de interpretação em `docs/CARTEIRA.md`):

- **Os testes usam respostas gravadas do PNCP** (dados fictícios no formato real da API). A
  consulta real foi validada em 11/12/2026 com dados públicos: sincronização completa de um órgão
  municipal (22 contratos, segunda rodada sem duplicar) e leitura de 3.116 contratos de um órgão
  federal, sem registro recusado. O PNCP devolve erro em consultas pesadas; o radar agora divide
  a janela ao meio até a consulta passar. Falta repetir no servidor da LICITME, com os órgãos dela.
- **A API do PNCP não consulta por fornecedor.** O radar só enxerga contratos de órgãos marcados
  como monitorados; a busca por CNPJ é feita na cópia local.
- **"Sincronizar agora" roda dentro da requisição** e a primeira carga de um órgão grande pode
  levar minutos: use `python -m app.cli radar-sincronizar` para a carga inicial.
- **As premissas do Raio-X começam vazias.** Sem que admin ou analista as definam, não há
  estimativa. As usadas nos testes são fictícias.
- **Interpretações a confirmar com a direção:** parcelamento do êxito (anual em parcelas iguais,
  centavos e êxito do retroativo na 1ª), base das comissões (comercial sobre tudo o que trouxe,
  advogado só sobre o êxito, devidas sobre parcela paga), vencimentos (fato gerador + 10 dias),
  "deferido" = valor pedido e "deferido em parte" = menos, aniversário do reajuste e mensalidade
  cheia com vencimento dentro do mês.
- **WhatsApp é um adaptador genérico** (POST JSON com token), sem provedor homologado; e-mail e
  WhatsApp foram testados com servidor simulado.
- **O aditivo é registrado à mão**; não há leitura automática de termos aditivos no PNCP.
- Sem emissão de boleto ou nota fiscal, e sem tabela de feriados nos vencimentos.

Da Fase 4 (detalhes e decisões de interpretação em `docs/PRODUCAO.md`):

- **O aceite foi demonstrado com IA simulada.** Redator e auditor devolvem textos fixos, escritos
  para o caso de exemplo. Provam o caminho e as travas, não a qualidade de redação de um modelo
  real. Falta rodar com `ANTHROPIC_API_KEY` e avaliar os textos com o responsável técnico.
- **A base de normas começa vazia e nenhuma norma foi conferida.** Sem cadastro e conferência
  humana, nenhum dossiê real passa da redação. Os resumos usados nos testes são fictícios.
- **O que a checagem determinística não pega:** número escrito por extenso e norma citada sem
  algarismo. Dependem do auditor de IA e da revisão humana.
- **Dias úteis sem feriados.** O alerta de "menos de 5 dias úteis" conta só fins de semana.
- **P2, P3, P4 e P5** têm cálculo ligado às telas e entregáveis (P3 e P4 desde a Fase 6; o
  Reajuste Expresso, P5, depois dela — `docs/PRODUCAO.md`, seção 10). O Raio-X (P1) é o one-pager
  do radar e não passa pela produção de dossiê.
- **Planilha em Excel:** as fórmulas reproduzem o motor e o teste confere o total recalculado pelo
  LibreOffice, mas Excel e LibreOffice calculam em binário; uma planilha muito diferente da de
  exemplo pode divergir em centavo do motor (que usa `Decimal`). O número que vale é o do motor.
- **Anexos no PDF:** as páginas dos originais são reduzidas para caber na folha com o rodapé do
  dossiê; a numeração própria do original continua visível.
- **Sem fluxo de correção depois de `ENTREGUE`**, sem logotipo do cliente e sem modelo de
  requerimento próprio do órgão.
- **Recusa da IA** na redação ou na auditoria aparece como erro da tarefa; o reenvio automático a
  outro modelo não foi ligado.
- O WeasyPrint avisa que versões futuras exigirão a biblioteca HarfBuzz-Subset
  (`libharfbuzz-subset0`): já está na lista de instalação.

Da Fase 3 (detalhes em `docs/INGESTAO.md`):

- **O critério de aceite foi demonstrado com IA simulada.** Os 92% saem de respostas fixas, escritas
  à mão para os documentos fictícios. Provam o caminho inteiro, não a qualidade do modelo. Falta
  rodar com `ANTHROPIC_API_KEY` sobre documentos reais e medir.
- **Retenção na API.** O sistema não envia CPF e usa a API comercial, que não treina modelos com os
  dados. Retenção zero (ZDR) é um acordo da organização dona da chave com a Anthropic: confirmar
  antes de enviar a primeira folha real.
- **O arquivo bruto da folha guarda nomes e CPF até a exclusão automática.** O mascaramento alcança
  tudo o que o sistema extraiu e exibe; o PDF original fica cifrado. Depois do mascaramento só o
  admin o baixa (com registro), e a folha não pode mais ser reprocessada nem mudar de tipo.
- **Caso abandonado precisa ser encerrado por alguém.** O prazo de 12 meses conta do encerramento
  (`INDEFERIDO`, `EXITO_COBRADO` ou `ENCERRADO_SEM_PROTOCOLO`). O status "Encerrado sem protocolo"
  não está no roteiro: foi acrescentado para o caso que não chega ao protocolo, exige motivo
  escrito, vale também para caso suspenso e não tem volta. Um caso largado sem esse encerramento
  continua sem data de exclusão — não há encerramento automático por inatividade.
- **Sem extração ainda:** aditivo, escala e edital ficam guardados e cifrados, sem campos. Planilha
  em XLSX e recebimento por e-mail não entram: só PDF e imagem, pelo painel.
- **Posto da folha é texto**, ainda sem ligação com o cadastro de postos do contrato.
- **Preenchimento manual** (quando a IA falha) abre os campos simples; linhas de lista (empregados,
  postos, pisos) não podem ser acrescentadas à mão.
- **Recusa da IA** (`stop_reason: refusal`) deixa o documento em falha, para preenchimento manual;
  o reenvio automático a outro modelo não foi ligado.

Das fases anteriores:

- **Impedimento vale para o CNPJ inteiro.** Numa prefeitura, um impedimento com uma secretaria
  suspende os casos de todas as secretarias sob o mesmo CNPJ. É a leitura mais cautelosa; se a
  LICITME quiser impedimento por unidade, é preciso cadastrar as unidades.
- **Caso suspenso continua com o prazo correndo.** A data-limite de protocolo não para; a fila
  mostra o caso suspenso com o alerta de prazo, para a direção decidir (encerrar o impedimento,
  afastar o membro ou devolver o caso ao cliente).
- **Tributário (2.4) usa a fórmula simples do roteiro** — diferença de carga aplicada sobre o valor
  mensal. Não modela a diferença entre tributo por dentro (ISS/PIS/Cofins) e por fora (CBS/IBS),
  créditos de PIS/Cofins não cumulativos nem regimes específicos. O responsável técnico precisa
  validar a fórmula antes do primeiro dossiê real. Detalhes em `docs/METODO.md`.
- **Carência dos terceirizados (2.3)** foi implementada como "a regra só vale a partir de
  promulgação + N meses". É interpretação; confirmar com o texto da norma.
- **Os números dos testes são fictícios.** Os testes provam a aritmética, não os parâmetros. Os
  percentuais reais vêm da planilha do cliente e da base curada, que ainda está vazia.
- **Postos × trabalhadores:** o motor 6x1 precisa de "quantidade de postos" e "trabalhadores por
  posto" separados; a tabela `postos` só tem `quantidade`. Na Fase 6 os dois números são
  informados pelo analista na tela de cálculo, com a fonte, e o motor confere que o produto é a
  quantidade de empregados da planilha.
- **Log de eventos** é imutável na aplicação (ORM) e no banco: a migração 0007 cria gatilhos
  que recusam `UPDATE`, `DELETE` e `TRUNCATE` na tabela `eventos`. Um administrador do banco
  ainda consegue desligar um gatilho. No `docker-compose.yml` deste repositório a aplicação
  usa o usuário dono do banco; separar um usuário sem esse poder é um endurecimento possível.
- **Login** ainda não limita tentativas nem tem segundo fator.
- As **voltas** da máquina de estados (auditoria/revisão devolvendo o caso) são interpretação:
  ver `docs/PRODUCAO.md`.
