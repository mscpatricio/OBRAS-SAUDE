# Autuam

Plataforma que conecta família, clínica e escola no cuidado de crianças no TEA, com diário de gatilhos por áudio e relatórios gerados por IA com revisão humana.

- Especificação (fonte única de verdade): [`Autuam_Especificacao_Tecnica_v2.md`](Autuam_Especificacao_Tecnica_v2.md)
- Roteiro de construção por etapas: [`PROMPT-AUTUAM-CLAUDE-CODE.md`](PROMPT-AUTUAM-CLAUDE-CODE.md)

> Este repositório usa **apenas dados fictícios**. Nunca coloque dados reais de pacientes aqui.

## Requisitos

- Node.js 22 ou superior
- pnpm 10 (`corepack enable` instala a versão fixada em `package.json`)

## Como rodar localmente

Você precisa de um PostgreSQL 16 local com dois bancos: um para desenvolvimento e um descartável para testes (o nome **precisa** terminar em `_test`). Com Docker:

```bash
docker run -d --name autuam-pg -e POSTGRES_PASSWORD=postgres -p 5432:5432 postgres:16
docker exec autuam-pg psql -U postgres -c "CREATE DATABASE autuam" -c "CREATE DATABASE autuam_test"
```

Depois:

```bash
pnpm install            # instala dependências e gera o cliente Prisma
cp .env.example .env    # preencha DATABASE_URL, DIRECT_URL e FIELD_ENCRYPTION_KEY
openssl rand -base64 32 # gera uma FIELD_ENCRYPTION_KEY de desenvolvimento
pnpm db:reset           # APAGA o banco de DATABASE_URL e recria tudo com o seed fictício
pnpm dev                # http://localhost:3000
```

`DATABASE_URL` e `DIRECT_URL` podem ser iguais localmente, por exemplo `postgresql://postgres:postgres@localhost:5432/autuam`. No Supabase, `DIRECT_URL` é a conexão direta (sem pooler), usada nas migrações.

Sem chaves de IA, o app usará adaptadores falsos (`FakeSttProvider`, `FakeLlmClient`), que entram na ETAPA 5.

## Scripts

| Comando | O que faz |
| :--- | :--- |
| `pnpm dev` | Servidor de desenvolvimento |
| `pnpm build` / `pnpm start` | Build de produção e servidor |
| `pnpm lint` | ESLint (sem `any`, sem `console.log`) |
| `pnpm typecheck` | TypeScript em modo `strict` |
| `pnpm test` | Vitest: testes de unidade e de banco (recria `TEST_DATABASE_URL` do zero a cada execução) |
| `pnpm test:e2e` | Testes de ponta a ponta (Playwright; rode `pnpm build` antes) |
| `pnpm db:generate` | Gera o cliente Prisma |
| `pnpm db:migrate` | Cria e aplica migrações em desenvolvimento |
| `pnpm db:seed` | Grava o seed fictício num banco vazio |
| `pnpm db:reset` | **Apaga** o banco de `DATABASE_URL`, reaplica as migrações e o seed |

Na primeira vez com Playwright, instale o navegador: `pnpm exec playwright install chromium`.

## Estrutura

Segue a seção 4.2 da especificação: `src/app` (rotas), `src/components`, `src/lib` (`ai`, `analytics`, `auth`, `consent`, `db`, `security`), `src/jobs` e `prisma/`.

## Banco de dados

- Modelo: seção 5 da especificação, em `prisma/schema.prisma`.
- `prisma/migrations/*_db_rules` (SQL escrito à mão):
  - `AuditLog` é somente inserção: o papel `autuam_app` não tem `UPDATE`, `DELETE` nem `TRUNCATE`, e um gatilho bloqueia essas operações para qualquer papel, inclusive o dono da tabela;
  - `Report` `APPROVED`/`SHARED` é imutável: não muda `contentMd` nem `contentHash`, não volta de status (só `APPROVED → SHARED`) e não pode ser apagado.
- `autuam_app` é um papel sem login. Em produção, o usuário de conexão da aplicação deve ser membro dele (`GRANT autuam_app TO <usuario>`), e não o dono das tabelas.
- Seed fictício (`prisma/seed/`): 1 clínica, 1 admin, 2 terapeutas, 2 responsáveis, 1 professora, 2 pacientes e 30 dias de registros. Os números esperados de sono × crise estão em `prisma/seed/plan.ts` (`expectedSleepVsSchoolCrisis`).

## Autenticação e acesso (ETAPA 2)

- **Supabase Auth**: senha ou link mágico (`/login`). Contas só nascem por convite (`shouldCreateUser: false`).
- **MFA (TOTP) obrigatório** para `CLINIC_ADMIN` e `THERAPIST`: sem `aal2`, `getContext()` manda para `/mfa`.
- **Seletor de clínica** (`/select-clinic`) quando o usuário tem mais de um vínculo; a escolha fica num cookie `httpOnly` e só vale se for um vínculo ativo do próprio usuário.
- **Inatividade**: o `src/proxy.ts` encerra a sessão de profissionais após 30 min sem requisições.
- `getContext()` (`src/lib/auth/session.ts`) devolve `{ userId, clinicId, role }` da sessão. Rotas de API usam `getApiContext()` e respondem 401 sem sessão.
- **Acesso a dados** só pelos helpers de `src/lib/db` (o lint bloqueia o Prisma direto fora dali). Cada helper:
  1. confere tenant, vínculo ativo (`CareTeamMember`, `Guardianship` ou `SchoolAccess` não revogado e não expirado) e visibilidade do registro;
  2. roda numa transação com `SET LOCAL ROLE autuam_app` e o contexto em `app.user_id`/`app.clinic_id`/`app.role`, para o **RLS** do Postgres repetir as mesmas regras;
  3. grava `AuditLog` da leitura (ou `ACCESS_DENIED`) e responde 404 igual para "não existe" e "não pode ver".
- O usuário de conexão da aplicação precisa poder assumir o papel: `GRANT autuam_app TO <usuario>`.
- Sem `NEXT_PUBLIC_SUPABASE_URL`/`NEXT_PUBLIC_SUPABASE_ANON_KEY`, o login mostra "não configurado" e as páginas protegidas redirecionam para ele.

## Pacientes, convites e consentimento (ETAPA 3)

- **Admin da clínica** (`/clinic`): cadastra pacientes (nome completo criptografado), monta a equipe de cuidado (só terapeutas ativos da própria clínica) e convida responsáveis e professores.
- **Convites** (`/invite/[token]`): token aleatório de uso único, válido por 72 h; no banco fica só o SHA-256. O aceite cria a conta (Supabase Auth), o vínculo com a clínica e o vínculo com o paciente, e envia o link de acesso.
  - Convite de professor só sai com `SCHOOL_SHARING` ativo e é conferido de novo no aceite; o `SchoolAccess.grantedById` é o responsável que deu o consentimento.
- **Consentimento** (`/consent`): só o responsável legal decide, um botão por escopo (`AI_PROCESSING`, `SCHOOL_SHARING`, `AUDIO_RETENTION`). Cada decisão grava versão e *hash* do termo exibido, IP e navegador. O texto está em `src/content/consent/v1.md`, **marcado como rascunho para revisão jurídica**.
- **Revogação imediata**: retirar `SCHOOL_SHARING` encerra todos os `SchoolAccess` do paciente e cancela convites de professor pendentes, na mesma transação.
- `hasActiveConsent(patientId, scope)` em `src/lib/consent`: sem cache, vale na próxima chamada.
- **E-mail**: ainda não há provedor escolhido. Em desenvolvimento o envio é falso e o link do convite aparece na tela do admin; em produção o envio é recusado até configurarmos um provedor.
- **Acréscimo ao modelo da seção 5**: tabela `Invitation` (a especificação não tinha onde guardar convites).

## CI

`.github/workflows/ci.yml` roda lint, typecheck e testes de unidade em todo push e pull request; o Playwright roda em seguida.
