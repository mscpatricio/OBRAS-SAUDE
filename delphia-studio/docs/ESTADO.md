# Estado do DELPHIA Studio

Atualizado em 04/12/2026, ao fim da sessão da Fase 0.

## Fase atual

**Fase 0 (Fundação): critério de pronto atendido em Linux; falta verificar em Windows.**
Próxima sessão: fechar as pendências de Windows abaixo, se houver máquina Windows, e começar a Fase 1.

## Fase 0 — o que ficou pronto

- Monorepo pnpm (`apps/ide`, `packages/build`, `templates/`, `resources/toolchain/`, `scripts/`, `docs/`).
- `packages/build`:
  - `toolchain.ts` — localiza o lazbuild/fpc na ordem: pasta apontada pela pessoa, `resources/toolchain/lazarus`
    (embarcada) e Lazarus do sistema; a embarcada recebe `--lazarusdir`, `--compiler` e `--primary-config-path`.
  - `compilar.ts` — chama `lazbuild --build-mode=Release` (e `-B`), saída em streaming, cancelamento, caminho do executável.
  - `erros.ts` — converte a saída do FPC em `{arquivo, linha, coluna, nivel, codigo, mensagem}` (adiantado da Fase 1
    porque o build já precisava dizer se houve erro).
  - `executar.ts` — roda o executável com limite de tempo opcional e encerra a árvore de processos.
  - `modelo.ts` — cria projeto a partir de modelo, valida o nome e grava o `delphia.json`.
- `templates/ola` — aplicação LCL em `{$mode delphi}{$H+}` com um formulário (rótulo, campo, botão Saudar).
- `apps/ide` — casca Electron (main, preload, renderer React) com `contextIsolation`, `sandbox` e CSP:
  tela inicial com estado da toolchain e novo projeto, lista de arquivos, visualizador somente leitura,
  console de build com abas Saída e Problemas, botões Compilar, Reconstruir, Cancelar, Executar e Parar.
  Clicar num problema abre o arquivo na linha do erro.
- `scripts/toolchain.mjs` — mostra a toolchain; `--vincular` (Linux/macOS) e `--baixar` (Windows).
- `.github/workflows/ci.yml` — instala FPC/Lazarus, roda typecheck, testes e build.

## Verificações feitas nesta sessão (Ubuntu 24.04, FPC 3.2.2, Lazarus 3.0, Electron 45)

- `pnpm test`: 15 testes passam. O de integração cria o projeto a partir do modelo Olá, compila de verdade,
  abre o executável (em Xvfb) e confirma que um erro proposital volta com arquivo, linha e coluna certos.
- Os mesmos testes passam com a toolchain em `resources/toolchain/lazarus` (caminho da toolchain embarcada).
- `pnpm typecheck` e `pnpm build` passam.
- IDE dirigida de ponta a ponta com Playwright/Electron em Xvfb: criar projeto, compilar (1,4 s), executar,
  parar, erro proposital listado em Problemas e destacado na linha 35. Sem erros no console do renderer.

## O que faltou

- **Windows não foi testado.** Nada aqui rodou em Windows: nem a IDE, nem o `scripts/toolchain.mjs --baixar`
  (download e instalação silenciosa do Lazarus), nem `taskkill` no encerramento de processos. O critério
  "abre o .exe" foi cumprido com binário Linux. Primeira tarefa em uma máquina Windows: `pnpm install`,
  `pnpm toolchain --baixar`, `pnpm test`, `pnpm dev`.
- **A toolchain ainda não vai dentro de um instalador.** A detecção da pasta embarcada funciona, mas o
  electron-builder só entra na Fase 5; até lá a IDE roda por `pnpm dev`.
- A CI não é executada enquanto o projeto estiver em subpasta de outro repositório (o `.github/` precisa
  estar na raiz de um repositório próprio).
- O teste de ponta a ponta da IDE foi feito por script avulso, fora do repositório. Avaliar na Fase 1 se
  vale adicionar o Playwright como dependência para mantê-lo na suíte.
- "Fechar projeto" só limpa a tela; o processo principal continua com o projeto anterior até outro ser aberto.
- macOS não foi testado.

## Dependências e por quê

| Dependência | Onde | Justificativa |
| --- | --- | --- |
| typescript | raiz | Linguagem da IDE (stack decidida) |
| vitest | raiz | Testes (stack decidida) |
| @types/node | raiz, pacotes | Tipos do Node para main e packages/build |
| electron | apps/ide | Casca da IDE (stack decidida) |
| electron-vite, vite | apps/ide | Empacota main, preload e renderer com um só comando e recarga em desenvolvimento |
| react, react-dom, @vitejs/plugin-react | apps/ide | Interface do renderer (stack decidida) |
| @types/react, @types/react-dom | apps/ide | Tipos do React |

## Decisões tomadas na sessão

- Os pacotes do monorepo exportam TypeScript direto (`main: src/index.ts`) e entram no bundle do processo
  principal; não há etapa de build por pacote.
- O lazbuild embarcado usa pasta de configuração própria (`userData/lazarus-config`) para não mexer no
  Lazarus que a pessoa já tenha.
- O contador de erros considera só os erros com arquivo e linha; as linhas-resumo do lazbuild
  ("Compilation aborted", "failed compiling of project") só contam quando não há nenhum erro com posição.
- `DELPHIA_DIR_PROJETOS` troca a pasta padrão de projetos (Documentos/DELPHIA); usada nos testes da IDE.
