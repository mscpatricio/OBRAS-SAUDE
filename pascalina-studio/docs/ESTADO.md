# Estado do PASCALINA Studio

Atualizado em 04/12/2026, ao fim da sessão da Fase 3.

## Fase atual

**Fase 3 (Agente): código pronto e testado, mas o critério de pronto NÃO foi cumprido com um modelo de verdade.**
O critério pede "um cadastro de clientes com SQLite gerado só pela descrição, compilado e rodando". O ciclo inteiro
(Arquiteto → aprovação → Construtor → build → Corretor → entrega em `dist/`) foi exercitado com compilação real, na
suíte e na janela da IDE, mas com um **modelo roteirizado** que devolve o cadastro de `packages/agent/test/fixtures`.
Nenhuma chamada foi feita ao Claude nem a um Ollama de verdade: o ambiente de desenvolvimento não tinha chave da API
nem Ollama. **Primeira tarefa da próxima sessão:** abrir a IDE com uma chave (Ajustes do chat) ou com Ollama, pedir o
cadastro de clientes pela descrição e registrar aqui o resultado; ajustar prompts conforme o que o modelo errar.
As Fases 0 a 3 continuam sem verificação em Windows. Só depois disso: Fase 4 (Classes e Git).

## Mudanças depois da Fase 3 (mesma data)

- O produto passou a se chamar **Pascalina Studio**. Mudaram junto: a pasta do projeto (`pascalina-studio/`), os
  pacotes (`@pascalina/*`), o arquivo de projeto (`pascalina.json`), a pasta de registro (`.pascalina/log/`) e as
  variáveis de ambiente (`PASCALINA_*`). Depois da troca: 82 testes, typecheck e build passam.
  O nome não passou por busca de marca.
- `docs/ROTEIRO.md` diz como seguir: validar o agente com modelo real, fazer um teste de migração de um sistema
  Delphi antigo e só então decidir o rumo da Fase 4.

## Fase 3 — o que ficou pronto

- `packages/providers` (novo): contrato único `Provedor.conversar` (texto em fluxo, chamadas de ferramenta, uso de tokens).
  - `claude.ts` — SDK da Anthropic em fluxo, raciocínio adaptativo, cache do prompt, erros traduzidos
    (chave recusada, limite, rede, cancelado); a resposta do modelo volta à API sem alteração no pedido seguinte.
  - `ollama.ts` — `POST /api/chat` em NDJSON com ferramentas; explica modelo não baixado e servidor fora do ar.
- `packages/agent` (novo):
  - As nove ferramentas: `listar_projeto`, `ler_unit`, `criar_unit`, `criar_form`, `editar_trecho`, `compilar`,
    `executar`, `diagrama_classes`, `perguntar_pessoa`. Entrada validada contra o esquema; caminhos presos à pasta do
    projeto (inclusive por link simbólico), só extensões de fonte; gravação atômica.
  - `criar_unit` e `criar_form` registram a unit no `.lpr` e no `.lpi` (e o `Application.CreateForm`).
  - `ControleDeBuild`: commit git "agente: antes do build N" antes de cada build, conferência .lfm × classe do
    formulário antes do lazbuild, erros novos (com 20 linhas de contexto) separados dos que continuam, limite de
    tentativas do `pascalina.json` (8), erro que sobrevive a 3 builds vira pergunta à pessoa.
  - `ciclo.ts`: Arquiteto só com ferramentas de leitura e plano JSON gravado em `pascalina.json`; Construtor recusa
    plano não aprovado; build final feito pela IDE mesmo que o modelo não compile; Corretor chamado pela IDE;
    entrega copia o executável para `dist/` e gera `dist/LEIA-ME.txt`. Registro em `.pascalina/log/*.jsonl`.
  - Prompts em `src/prompts/` (base, arquiteto, construtor, corretor, revisor, professor).
- `packages/pascal-parser`: `extrairClasses` (classes, herança, membros) para o diagrama Mermaid.
- IDE: chat lateral (`Chat.tsx`) com modos Arquiteto, Construtor, Revisor e Professor; texto do agente em fluxo;
  linha por ferramenta; resultado de cada build; cartão do plano com "Aprovar e construir"; cartão de pergunta com
  opções e resposta livre; cancelar; nova conversa; Ajustes (provedor, modelo, chave, endereço do Ollama).
  Arquivos que o agente altera são recarregados no editor e a lista de arquivos é atualizada.
- Chave da API (`apps/ide/src/main/agente.ts`): cifrada pelo `safeStorage` em `userData/chave-anthropic.bin`;
  sem cofre de senhas (Linux em `basic_text`) fica só na memória até fechar a IDE; também aceita `ANTHROPIC_API_KEY`.
  Nunca vai para o renderer nem para arquivo do projeto.

### Verificações da Fase 3 (Ubuntu 24.04, FPC 3.2.2, Lazarus 3.0, Electron 45)

- `pnpm test`: 82 testes passam (1 pulado); typecheck e build passam.
- Adaptadores testados contra servidores HTTP locais que imitam o formato de cada API (não contra as APIs reais).
- `packages/agent/test/ciclo.test.ts`, com modelo roteirizado e lazbuild de verdade: plano gravado, recusa sem
  aprovação, cadastro escrito com dois erros de propósito, correção, entrega; `--autoteste` do cadastro grava e lê
  no SQLite; erro repetido gera pergunta no 3º e no 6º build e para no 8º.
- IDE dirigida com Playwright/Electron em Xvfb, com um servidor local no lugar do Ollama: aviso de chave ausente,
  chave digitada não aparece em nenhum arquivo, pedido ao Arquiteto, cartão do plano, aprovar, construção com
  4 builds (2 com erro), Corretor, cartão de entrega, editor recarregado sem marca de alterado, Executar abre o
  cadastro. Sem erros no console.

### O que faltou na Fase 3

- **Rodar com modelo de verdade** (ver "Fase atual"). Os prompts nunca foram lidos por um modelo.
- Modos Revisor e Professor têm prompt e ferramentas de leitura, mas só o envio foi exercitado; são da Fase 4.
- A conversa não sobrevive a fechar a IDE (o plano sim, em `pascalina.json`).
- A aba Problemas não lista os erros dos builds do agente (o rodapé e o chat mostram a contagem; a Saída, o texto).
- `executar` não é uma sandbox de sistema operacional: roda só o executável do projeto, na pasta dele, por até 30 s.
- O teste de ponta a ponta da IDE continua script avulso, fora do repositório.

## Fase 2 — o que ficou pronto

- `packages/lfm` (novo):
  - `parser.ts` / `gerador.ts` — leem e regravam .lfm com textos (aspas, `#nn`, UTF-8, continuação com `+`),
    inteiros, reais, enumerados, conjuntos, listas, coleções e dados binários. Cada valor guarda o texto original:
    o que não foi alterado sai idêntico, e propriedades desconhecidas nunca se perdem.
  - `catalogo.ts` — os dez componentes da paleta, o formulário, `TTabSheet` e `TMenuItem`: propriedades com editor
    e valor padrão da LCL, eventos com assinatura, unit de cada classe, quem pode conter quem.
  - `operacoes.ts` — definir propriedade na ordem em que o Lazarus grava, adicionar, remover (com filhos e
    referências), renomear, nomes livres. `leiaute.ts` — posição de cada componente, com `Align` e página ativa.
- `packages/pascal-parser/src/formulario.ts` — campo do componente na classe do formulário, método de evento
  (declaração e corpo vazio), `uses`, renomear identificador no código.
- `apps/ide/src/comum/designer.ts` — ações que mexem no .lfm e no .pas juntos (adicionar, remover, renomear, ligar evento).
- Designer visual (`Designer.tsx`, `Inspetor.tsx`): abrir um .lfm mostra o formulário (alternável com Texto);
  paleta por clique ou arrastar-e-soltar; selecionar, mover e redimensionar com grade de 8 px; setas e Delete;
  componentes dentro de painel e de página; abas clicáveis; barra de menu; ícone para não visuais; árvore de estrutura;
  inspetor de propriedades e de eventos (Criar gera o método e abre o editor no corpo); desfazer e refazer.
  O designer não guarda estado do formulário: lê e grava o texto do próprio .lfm no editor.

### Verificações da Fase 2 (Ubuntu 24.04, FPC 3.2.2, Lazarus 3.0, Electron 45)

- `pnpm test`: 51 testes passam; typecheck e build passam.
- Ida e volta: os 374 arquivos .lfm da instalação do Lazarus desta máquina são lidos e regravados idênticos
  (o teste roda onde houver Lazarus instalado e é pulado onde não houver).
- `apps/ide/test/designer-integracao.test.ts`: formulário montado só pelas ações do designer, com os dez componentes
  da paleta, painel e página com filhos, menu com submenu, eventos, renomeação e remoção; compila, e o programa
  confirma em tempo de execução que a LCL criou os 20 componentes esperados.
- IDE dirigida com Playwright/Electron em Xvfb: redimensionar o formulário pela alça, criar checkbox por clique,
  painel por arrastar-e-soltar, botão dentro do painel, mover, desfazer e refazer, excluir com Delete, menu com
  itens, evento OnClick criado e editado, renomear componente, Ctrl+S gravando .lfm e .pas, compilar e executar.
  A captura da janela real mostra os mesmos componentes nas mesmas posições do desenho. Sem erros no console.

### O que faltou na Fase 2

- **Abrir na IDE Lazarus** o formulário desenhado e comparar (ver ressalva acima).
- Mover um componente para outro pai arrastando (hoje: excluir e criar de novo no destino).
- Colunas do TDBGrid e atalhos de menu só pela visão de texto; não há editor de coleções.
- Renomear o formulário (o nome dele é o da classe) e excluir o método ao desligar um evento não são feitos.
- Desfazer no designer desfaz o .lfm; a mudança correspondente no .pas (campo, método) precisa ser desfeita no editor.
- O desenho é uma aproximação: fontes, cores e tamanhos automáticos da LCL não são reproduzidos pixel a pixel
  (o rótulo cresce com o texto; checkbox e botão usam o tamanho gravado).
- Sem copiar/colar, seleção múltipla, alinhamento entre componentes e ordem de tabulação visual.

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
  - `modelo.ts` — cria projeto a partir de modelo, valida o nome e grava o `pascalina.json`.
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
| @anthropic-ai/sdk | packages/providers | SDK oficial da API da Anthropic para o agente (stack decidida) |

A Fase 2 não acrescentou dependências externas (só os pacotes internos `@pascalina/lfm` e `@pascalina/pascal-parser`).
O adaptador do Ollama usa o `fetch` do Node, sem dependência.

## Decisões tomadas na sessão

- Os pacotes do monorepo exportam TypeScript direto (`main: src/index.ts`) e entram no bundle do processo
  principal; não há etapa de build por pacote.
- O lazbuild embarcado usa pasta de configuração própria (`userData/lazarus-config`) para não mexer no
  Lazarus que a pessoa já tenha.
- O contador de erros considera só os erros com arquivo e linha; as linhas-resumo do lazbuild
  ("Compilation aborted", "failed compiling of project") só contam quando não há nenhum erro com posição.
- `PASCALINA_DIR_PROJETOS` troca a pasta padrão de projetos (Documentos/PASCALINA); usada nos testes da IDE.
- (Fase 3) O Corretor recebe `ler_unit` além de `editar_trecho`: sem ler o arquivo ele não acerta o trecho exato.
- (Fase 3) O commit antes de cada build só acontece quando o projeto tem repositório git próprio (criado pela IDE
  na pasta do projeto); nunca usa o repositório de uma pasta acima.
- (Fase 3) Modelo padrão do Claude: `claude-sonnet-5-5`; a lista do chat oferece também Opus e Haiku.
- (Fase 3) Programas gerados seguem a convenção `--autoteste` (unit `uAutoteste`, resultado em `autoteste.log`),
  para o agente conferir o banco sem depender de cliques na janela.
