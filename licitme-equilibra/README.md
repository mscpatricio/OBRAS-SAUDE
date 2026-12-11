# EQUILIBRA·IA

Sistema **interno** da LICITME ADMTEC (Macapá-AP) para produzir dossiês de reequilíbrio
econômico-financeiro prontos para protocolo (repactuação, revisão, reajuste).
Não é SaaS: quem opera são os analistas; o cliente envia documentos e recebe arquivos finais.

Especificação completa: [`docs/ROTEIRO-MESTRE.md`](docs/ROTEIRO-MESTRE.md).
Regras do motor de cálculo: [`docs/METODO.md`](docs/METODO.md). Base curada: [`docs/NORMAS.md`](docs/NORMAS.md).

## Regras que nenhum módulo pode quebrar

1. **A IA nunca calcula** — todo número sai do motor em Python, com `Decimal`, testado.
2. **A IA nunca inventa norma** — toda citação vem da base curada.
3. **Revisão humana obrigatória** — nenhum dossiê vai a `ENTREGUE` sem aprovação registrada de analista.
4. **Rastreabilidade** — cada número aponta para sua origem.
5. **Conflito de interesse bloqueia** — com impedimento ativo, o caso não abre; se o impedimento
   surgir depois, o caso em andamento fica suspenso.
6. **Prazo é o produto** — a data-limite de protocolo de cada contrato fica sempre em destaque.
7. **LGPD** — criptografia em repouso, acesso por perfil, exclusão automática, IA sem retenção.

## Situação: Fases 1 (Fundação) e 2 (Motor de cálculo) concluídas

| Fase | Conteúdo | Situação |
|---|---|---|
| 1 | Projeto, banco, migrações, autenticação por perfil, cadastros, fila de produção | **Feita** |
| 2 | Motor de cálculo (2.1 a 2.7) | **Feita** |
| 3 | Ingestão (upload, OCR, classificador, extrator, validação de campos) | — |
| 4 | Redação, auditoria e entregáveis | — |
| 5 | Radar, Gestão Contínua e financeiro | — |
| 6 | Módulos 6x1 e tributário em produção | — |

O que já funciona:

- Login por sessão, 4 perfis (`admin`, `analista`, `comercial`, `financeiro`), proteção CSRF.
- Cadastro de clientes (CNPJ numérico e alfanumérico validado), contratos e postos.
- Cadastro de **órgãos contratantes identificados por CNPJ**: contratos e impedimentos apontam para
  o mesmo cadastro, então "SESA" e "Secretaria de Estado da Saúde" não são mais órgãos diferentes.
- Cadastro de impedimentos da equipe e **bloqueio da abertura de caso** quando há impedimento
  ativo com o órgão contratante; a tentativa bloqueada fica no log.
- **Suspensão dos casos em andamento** quando surge um impedimento com o órgão: o caso não muda
  de etapa enquanto o impedimento estiver vigente (ver "Conflito de interesse" abaixo).
- Abertura de caso por contrato (P2 a P5) ou por carteira do cliente (P1 e P6), em `RASCUNHO`.
- Fila de produção ordenada pela menor data-limite de protocolo, com filtro por status e analista
  e alertas de 90/60/30 dias.
- Máquina de estados do caso, já com a trava da regra 3 (sem aprovação não há entrega).
- Log de eventos somente-inserção (quem fez o quê e quando).
- Todas as tabelas da seção 4 do roteiro criadas por migração Alembic.
- **Motor de cálculo** (`app/motor/`): planilha IN 05/2017, repactuação, dimensionamento 6x1 → 5x2,
  tributário IBS/CBS, reajuste por índice, desconto do que já foi pago e prazos. Cada cálculo
  devolve a memória de cálculo com a origem de cada número. O motor ainda não está ligado às telas:
  os dados chegam a ele pela ingestão (Fase 3) e os resultados viram arquivos na Fase 4.

## Como rodar

Requer Python 3.12 ou superior.

```bash
cd licitme-equilibra
python -m venv .venv && .venv/bin/pip install -e ".[dev]"
cp .env.example .env                    # preencha SECRET_KEY
.venv/bin/alembic upgrade head          # cria o banco (SQLite por padrão)
.venv/bin/python -m app.cli criar-usuario --nome "Seu Nome" --email voce@licitme.com.br --perfil admin
.venv/bin/uvicorn app.main:app --reload # http://127.0.0.1:8000
```

O primeiro usuário é criado pela linha de comando; os demais, pelo admin na tela **Equipe**.
Analistas precisam de registro profissional (CRC/Corecon). Para trocar uma senha:
`python -m app.cli redefinir-senha --email ...`.

**Produção:** `AMBIENTE=producao`, `SECRET_KEY` obrigatória, PostgreSQL 16 em UTF-8
(`DATABASE_URL=postgresql+psycopg://...`), atrás de HTTPS (o cookie de sessão passa a ser `Secure`).

## Como testar

```bash
.venv/bin/pytest                                             # tudo
.venv/bin/pytest tests/motor --cov=app.motor --cov-fail-under=95   # aceite da Fase 2: motor, cobertura mínima de 95%
.venv/bin/python -m app.motor.demonstracao                   # memória de cálculo de um caso fictício
.venv/bin/pytest tests/test_aceite_fase1.py                  # critério de aceite da Fase 1

# a mesma suíte contra o PostgreSQL (use um banco descartável: as tabelas são recriadas a cada teste)
EQUILIBRA_TESTE_DATABASE_URL=postgresql+psycopg://usuario@localhost/equilibra_teste .venv/bin/pytest
```

Roteiro manual do aceite: (1) entre como analista, cadastre cliente, órgão, contrato e posto e abra
um caso — ele aparece na fila com a data-limite; (2) entre como admin, registre em **Impedimentos**
um vínculo com o órgão do contrato — o caso aberto passa a aparecer como "Suspenso · conflito de
interesse"; (3) tente abrir outro caso para esse contrato — a tela mostra "Caso bloqueado por
conflito de interesse" e nada é criado.

## Quem pode o quê

| Operação | admin | analista | comercial | financeiro |
|---|:-:|:-:|:-:|:-:|
| Consultar fila, clientes, contratos, casos, impedimentos | ✓ | ✓ | ✓ | ✓ |
| Cadastrar e editar clientes, contratos e postos | ✓ | ✓ | ✓ | |
| Cadastrar órgão contratante | ✓ | ✓ | ✓ | |
| Corrigir órgão já cadastrado (nome, sigla, CNPJ) | ✓ | | | |
| Abrir caso | ✓ | ✓ | | |
| Cadastrar e encerrar impedimentos | ✓ | | | |
| Gerenciar a equipe | ✓ | | | |
| Aprovar dossiê (Fase 4) | | ✓ | | |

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
├── main.py, config.py, cli.py
├── dominio/      enumerações e validadores (CNPJ, valores em formato brasileiro, chave do órgão)
├── db/           modelos SQLAlchemy 2, tipo DecimalExato, migrações Alembic
├── servicos/     autenticação, eventos, conflito de interesse, impedimentos, casos (máquina de estados)
├── motor/        M2 — cálculo em Python puro, um módulo por regra (2.1 a 2.7) + base.py
├── painel/       M7 — rotas, formulários, templates Jinja2 + HTMX, CSS (Tailwind)
├── ingestao/, redator/, auditor/, entregaveis/, radar/, base_curada/   fases 3 a 6
tests/            motor/ (casos da seção 7, com a conta à mão no comentário), aceite da Fase 1, autenticação, modelo
docs/             ROTEIRO-MESTRE.md, METODO.md, NORMAS.md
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

- **Impedimento vale para o CNPJ inteiro.** Numa prefeitura, um impedimento com uma secretaria
  suspende os casos de todas as secretarias sob o mesmo CNPJ. É a leitura mais cautelosa; se a
  LICITME quiser impedimento por unidade, é preciso cadastrar as unidades.
- **Caso suspenso continua com o prazo correndo.** A data-limite de protocolo não para; a fila
  mostra o caso suspenso com o alerta de prazo, para a direção decidir (encerrar o impedimento,
  afastar o membro ou devolver o caso ao cliente).
- **Tributário (2.4) usa a fórmula simples do roteiro** — diferença de carga aplicada sobre o valor
  mensal. Não modela a diferença entre tributo por dentro (ISS/PIS/Cofins) e por fora (CBS/IBS),
  créditos de PIS/Cofins não cumulativos nem regimes específicos. O responsável técnico precisa
  validar a fórmula antes da Fase 6. Detalhes em `docs/METODO.md`.
- **Carência dos terceirizados (2.3)** foi implementada como "a regra só vale a partir de
  promulgação + N meses". É interpretação; confirmar com o texto da norma.
- **Os números dos testes são fictícios.** Os testes provam a aritmética, não os parâmetros. Os
  percentuais reais vêm da planilha do cliente e da base curada, que ainda está vazia.
- **Postos × trabalhadores:** o motor 6x1 precisa de "quantidade de postos" e "trabalhadores por
  posto" separados; a tabela `postos` só tem `quantidade`. A ingestão (Fase 3) terá de resolver.
- **Log de eventos** é imutável na aplicação (ORM); em produção convém também revogar
  `UPDATE`/`DELETE` da tabela `eventos` para o usuário do banco.
- **Login** ainda não limita tentativas nem tem segundo fator.
- As **voltas** da máquina de estados (auditoria/revisão devolvendo o caso) são interpretação,
  marcada no código, a confirmar na Fase 4.
- Nenhuma norma da base curada foi conferida — ver `docs/NORMAS.md`.
