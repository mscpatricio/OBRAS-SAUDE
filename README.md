# Autuam

Plataforma que conecta família, clínica e escola no cuidado de crianças no TEA, com diário de gatilhos por áudio e relatórios gerados por IA com revisão humana.

- Especificação (fonte única de verdade): [`Autuam_Especificacao_Tecnica_v2.md`](Autuam_Especificacao_Tecnica_v2.md)
- Roteiro de construção por etapas: [`PROMPT-AUTUAM-CLAUDE-CODE.md`](PROMPT-AUTUAM-CLAUDE-CODE.md)

> Este repositório usa **apenas dados fictícios**. Nunca coloque dados reais de pacientes aqui.

## Requisitos

- Node.js 22 ou superior
- pnpm 10 (`corepack enable` instala a versão fixada em `package.json`)

## Como rodar localmente

```bash
pnpm install            # instala dependências e gera o cliente Prisma
cp .env.example .env    # preencha o que tiver; chaves de IA podem ficar vazias
pnpm dev                # http://localhost:3000
```

Sem chaves de IA, o app usará adaptadores falsos (`FakeSttProvider`, `FakeLlmClient`), que entram na ETAPA 5.

## Scripts

| Comando | O que faz |
| :--- | :--- |
| `pnpm dev` | Servidor de desenvolvimento |
| `pnpm build` / `pnpm start` | Build de produção e servidor |
| `pnpm lint` | ESLint (sem `any`, sem `console.log`) |
| `pnpm typecheck` | TypeScript em modo `strict` |
| `pnpm test` | Testes de unidade (Vitest) |
| `pnpm test:e2e` | Testes de ponta a ponta (Playwright; rode `pnpm build` antes) |
| `pnpm db:generate` | Gera o cliente Prisma |

Na primeira vez com Playwright, instale o navegador: `pnpm exec playwright install chromium`.

## Estrutura

Segue a seção 4.2 da especificação: `src/app` (rotas), `src/components`, `src/lib` (`ai`, `analytics`, `auth`, `consent`, `db`, `security`), `src/jobs` e `prisma/`.

## CI

`.github/workflows/ci.yml` roda lint, typecheck e testes de unidade em todo push e pull request; o Playwright roda em seguida.
