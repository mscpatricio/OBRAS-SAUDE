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
5. **Conflito de interesse bloqueia** — com impedimento ativo, o caso não abre.
6. **Prazo é o produto** — a data-limite de protocolo de cada contrato fica sempre em destaque.
7. **LGPD** — criptografia em repouso, acesso por perfil, exclusão automática, IA sem retenção.

## Situação: Fase 1 (Fundação) concluída

| Fase | Conteúdo | Situação |
|---|---|---|
| 1 | Projeto, banco, migrações, autenticação por perfil, cadastros, fila de produção | **Feita** |
| 2 | Motor de cálculo (2.1 a 2.7) | Só `prazos` (2.7), adiantado para a fila |
| 3 | Ingestão (upload, OCR, classificador, extrator, validação de campos) | — |
| 4 | Redação, auditoria e entregáveis | — |
| 5 | Radar, Gestão Contínua e financeiro | — |
| 6 | Módulos 6x1 e tributário em produção | — |

O que já funciona:

- Login por sessão, 4 perfis (`admin`, `analista`, `comercial`, `financeiro`), proteção CSRF.
- Cadastro de clientes (CNPJ numérico e alfanumérico validado), contratos e postos.
- Cadastro de impedimentos da equipe e **bloqueio da abertura de caso** quando há impedimento
  ativo com o órgão contratante; a tentativa bloqueada fica no log.
- Abertura de caso por contrato (P2 a P5) ou por carteira do cliente (P1 e P6), em `RASCUNHO`.
- Fila de produção ordenada pela menor data-limite de protocolo, com filtro por status e analista
  e alertas de 90/60/30 dias.
- Máquina de estados do caso, já com a trava da regra 3 (sem aprovação não há entrega).
- Log de eventos somente-inserção (quem fez o quê e quando).
- Todas as tabelas da seção 4 do roteiro criadas por migração Alembic.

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
.venv/bin/pytest tests/motor --cov=app.motor --cov-fail-under=95   # motor, cobertura mínima de 95%
.venv/bin/pytest tests/test_aceite_fase1.py                  # critério de aceite da Fase 1

# a mesma suíte contra o PostgreSQL (use um banco descartável: as tabelas são recriadas a cada teste)
EQUILIBRA_TESTE_DATABASE_URL=postgresql+psycopg://usuario@localhost/equilibra_teste .venv/bin/pytest
```

Roteiro manual do aceite: (1) entre como analista, cadastre cliente, contrato e posto e abra um caso
— ele aparece na fila com a data-limite; (2) entre como admin, registre em **Impedimentos** um
vínculo com o órgão do contrato; (3) tente abrir outro caso para esse contrato — a tela mostra
"Caso bloqueado por conflito de interesse" e nada é criado.

## Quem pode o quê (Fase 1)

| Operação | admin | analista | comercial | financeiro |
|---|:-:|:-:|:-:|:-:|
| Consultar fila, clientes, contratos, casos, impedimentos | ✓ | ✓ | ✓ | ✓ |
| Cadastrar e editar clientes, contratos e postos | ✓ | ✓ | ✓ | |
| Abrir caso | ✓ | ✓ | | |
| Cadastrar e encerrar impedimentos | ✓ | | | |
| Gerenciar a equipe | ✓ | | | |
| Aprovar dossiê (Fase 4) | | ✓ | | |

## Estrutura

```
app/
├── main.py, config.py, cli.py
├── dominio/      enumerações e validadores (CNPJ, valores em formato brasileiro, chave do órgão)
├── db/           modelos SQLAlchemy 2, tipo DecimalExato, migrações Alembic
├── servicos/     autenticação, eventos, conflito de interesse, casos (máquina de estados)
├── motor/        M2 — cálculo em Python puro (por ora: prazos.py)
├── painel/       M7 — rotas, formulários, templates Jinja2 + HTMX, CSS (Tailwind)
├── ingestao/, redator/, auditor/, entregaveis/, radar/, base_curada/   fases 3 a 6
tests/            motor/ (casos numéricos fechados), aceite da Fase 1, autenticação, modelo
docs/             ROTEIRO-MESTRE.md, METODO.md, NORMAS.md
```

Decisões técnicas que valem conhecer:

- **Dinheiro nunca passa por float.** As colunas usam `DecimalExato`: `NUMERIC` no PostgreSQL e
  texto no SQLite (que não tem decimal nativo). Gravar `float` nessas colunas é erro.
- **Valores digitados** seguem o padrão brasileiro (`85.000,10`). Uma entrada ambígua como `85.000`
  é recusada com pedido de vírgula, em vez de adivinhada.
- **CSS sem CDN.** O `app.css` gerado e o `htmx.min.js` ficam versionados; o sistema roda sem Node
  e sem chamadas a terceiros. Depois de mexer em templates: `make css`.
- **Enumerações** são gravadas como texto (sem `ENUM` nativo), para valores novos não exigirem
  migração de tipo.

## Pendências e riscos conhecidos

- **Nome do órgão é texto livre.** A checagem de conflito compara o nome normalizado (sem acento,
  caixa, pontuação e preposições) e as telas sugerem os nomes já usados, mas uma sigla ("SESA") não
  casa com o nome por extenso. Proposta: tabela `orgaos` com CNPJ (o PNCP fornece) referenciada por
  contratos e impedimentos.
- **Impedimento registrado depois** de o caso estar aberto não o suspende — hoje só bloqueia
  aberturas novas. Falta definir a regra (e a checagem do auditor na Fase 4 cobre a entrega).
- **Log de eventos** é imutável na aplicação (ORM); em produção convém também revogar
  `UPDATE`/`DELETE` da tabela `eventos` para o usuário do banco.
- **Login** ainda não limita tentativas nem tem segundo fator.
- As **voltas** da máquina de estados (auditoria/revisão devolvendo o caso) são interpretação,
  marcada no código, a confirmar na Fase 4.
- Nenhuma norma da base curada foi conferida — ver `docs/NORMAS.md`.
