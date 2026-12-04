# Estado do DELPHIA Studio

Atualizado em 04/12/2026, ao fim da sessão da Fase 1.

## Fase atual

**Fase 1 (Editor e build): critério de pronto atendido em Linux.** As Fases 0 e 1 continuam sem verificação em Windows.
Próxima sessão: Fase 2 (Designer) — começar por `packages/lfm` (parser e gerador de .lfm com fixtures reais).

## Fase 1 — o que ficou pronto

- Editor Monaco 0.58 no renderer (`apps/ide/src/renderer/src/editor.ts` e `Editor.tsx`): realce Pascal
  (.pas, .pp, .lpr, .inc), XML para .lpi, gramática própria para .lfm, dobra de código por indentação, tema da IDE.
- Abas com um modelo por arquivo (cursor, rolagem e desfazer preservados ao trocar), indicador de não salvo
  na aba e na lista de arquivos, Salvar (botão e Ctrl+S) e confirmação ao fechar com alterações.
- Compilar salva tudo antes; as mensagens do FPC viram marcadores do Monaco (erro, aviso, nota, dica)
  sublinhando o símbolo na linha e coluna; o primeiro erro com posição abre o arquivo no ponto certo.
- Ir para declaração (F12 e menu de contexto): `packages/pascal-parser` (novo) procura tipo, corpo e cabeçalho
  de rotina, propriedade, campo, variável e unit nos fontes do projeto; F12 de novo alterna corpo e cabeçalho.
- IPC novo: `gravarArquivo` (gravação atômica, só dentro do projeto e só extensões conhecidas),
  `procurarDeclaracao` e `fecharProjeto` (fecha de fato no processo principal — pendência da Fase 0 resolvida).
- Rodapé mostra linha e coluna do cursor.

### Verificações da Fase 1 (Ubuntu 24.04, FPC 3.2.2, Lazarus 3.0, Electron 45)

- `pnpm test`: 22 testes passam (7 novos de declarações, sobre a unit real do modelo Olá); typecheck e build passam.
- IDE dirigida com Playwright/Electron em Xvfb: digitar `Inexistente := 1;` na linha 35, compilar (salva sozinho),
  problema listado como `uFrmPrincipal.pas:35:3`, sublinhado vermelho na linha 35 do editor, cursor em Ln 35, Col 3;
  desfazer + Ctrl+S grava; build limpo remove o marcador; F12 em `MontarSaudacao` vai para a linha 38 (corpo) e
  depois 21 (cabeçalho); .lfm abre em segunda aba. Sem erros no console do renderer.

### O que faltou na Fase 1

- Ir para declaração lê os arquivos **salvos** em disco; alterações ainda não salvas não entram na busca.
  A busca é por nome, sem escopo: dois métodos homônimos em classes diferentes aparecem os dois, na ordem dos arquivos.
- Se um arquivo aberto mudar no disco por fora da IDE, o editor não recarrega (necessário na Fase 3, quando o agente editar).
- Fechar a janela com alterações não salvas não pede confirmação (fechar aba e fechar projeto pedem).
- Não há criar, renomear ou excluir arquivo pela IDE.
- O bundle do renderer ficou com 8 MB porque carrega todos os recursos do Monaco; aceitável em desktop, revisar na Fase 5.
- O teste de ponta a ponta continua sendo script avulso, fora do repositório.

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

## Verificações da Fase 0 (Ubuntu 24.04, FPC 3.2.2, Lazarus 3.0, Electron 45)

- `pnpm test`: 15 testes passam. O de integração cria o projeto a partir do modelo Olá, compila de verdade,
  abre o executável (em Xvfb) e confirma que um erro proposital volta com arquivo, linha e coluna certos.
- Os mesmos testes passam com a toolchain em `resources/toolchain/lazarus` (caminho da toolchain embarcada).
- `pnpm typecheck` e `pnpm build` passam.
- IDE dirigida de ponta a ponta com Playwright/Electron em Xvfb: criar projeto, compilar (1,4 s), executar,
  parar, erro proposital listado em Problemas e destacado na linha 35. Sem erros no console do renderer.

## O que faltou na Fase 0 (ainda vale)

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
| monaco-editor | apps/ide | Editor de código (stack decidida) |

## Decisões tomadas na sessão

- Os pacotes do monorepo exportam TypeScript direto (`main: src/index.ts`) e entram no bundle do processo
  principal; não há etapa de build por pacote.
- O lazbuild embarcado usa pasta de configuração própria (`userData/lazarus-config`) para não mexer no
  Lazarus que a pessoa já tenha.
- O contador de erros considera só os erros com arquivo e linha; as linhas-resumo do lazbuild
  ("Compilation aborted", "failed compiling of project") só contam quando não há nenhum erro com posição.
- `DELPHIA_DIR_PROJETOS` troca a pasta padrão de projetos (Documentos/DELPHIA); usada nos testes da IDE.
