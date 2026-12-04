# PASCALINA Studio — regras do projeto para o Claude Code

Você é o engenheiro responsável por construir o PASCALINA Studio: uma IDE desktop para
Object Pascal (sintaxe Delphi) com um agente de IA embutido que projeta classes, desenha
formulários, escreve o código, compila com Free Pascal/Lazarus e entrega o executável
nativo, tudo dentro da própria IDE. Autor do projeto: Prof. Dr. Patrício Almeida.

**Toda sessão começa lendo este arquivo e `docs/ESTADO.md`, e termina atualizando o `docs/ESTADO.md`.**
**Antes de começar a Fase 4, siga `docs/ROTEIRO.md`: há dois testes e uma decisão de rumo pendentes.**

## Stack (decidida, não rediscutir)
- IDE: Electron + TypeScript + React + Monaco Editor; pnpm workspaces; Vitest.
- Compilador: Free Pascal 3.2+ e lazbuild (Lazarus/LCL) embarcados em resources/toolchain/.
- Linguagem alvo: Object Pascal em {$mode delphi}{$H+}; componentes LCL; banco SQLite via SQLdb.
- Agente: Anthropic SDK (Claude Sonnet) com tool use; adaptador Ollama como alternativa local.
- Designer: parser/gerador de .lfm em packages/lfm; o .lfm é a fonte da verdade.
- Instalador: electron-builder (NSIS) com toolchain e sqlite3.dll dentro.

## Estrutura
apps/ide (main, preload, renderer) · packages/lfm · packages/pascal-parser · packages/build ·
packages/agent (prompts/ arquiteto.md construtor.md corretor.md revisor.md professor.md) ·
packages/providers · templates/ · resources/toolchain/ · docs/ · scripts/ · CLAUDE.md

Cada pacote nasce na fase que precisa dele; não crie pacotes vazios.

## Comandos
- `pnpm install` — dependências (o binário do Electron é baixado no primeiro uso).
- `pnpm dev` — abre a IDE em modo desenvolvimento.
- `pnpm test` — Vitest; o teste de integração cria o projeto-modelo, compila com o lazbuild e abre o executável
  (é pulado sem toolchain; `PASCALINA_EXIGE_TOOLCHAIN=1` transforma a falta em falha).
- `pnpm typecheck` — TypeScript em todos os pacotes.
- `pnpm build` — gera apps/ide/out.
- `pnpm toolchain` — mostra a toolchain encontrada (`--vincular` em Linux/macOS, `--baixar` em Windows).

## Ferramentas do agente (implementar em packages/agent/tools)
listar_projeto, ler_unit, criar_unit, criar_form, editar_trecho (old/new exato),
compilar (lazbuild, erros como JSON {arquivo,linha,coluna,nivel,mensagem}),
executar (30 s, sandbox), diagrama_classes (Mermaid), perguntar_pessoa.

## Ciclo do agente
1. Modo Arquiteto: descrição em português -> plano JSON de classes, forms e tabelas; pedir aprovação.
2. Modo Construtor: plano aprovado -> units e forms, uma por vez, com commit git antes de cada build.
3. Compilar; se houver erros, Modo Corretor com editar_trecho cirúrgico; máximo 8 tentativas;
   erro repetido 3 vezes -> perguntar_pessoa. Sem erros -> copiar .exe para dist/ e gerar LEIA-ME.txt.
4. Modos Revisor e Professor atuam sobre o projeto aberto.

## Fases e critérios de pronto (uma fase por sessão; não avance com teste vermelho)
0 Fundação: monorepo, casca Electron, toolchain embarcada. Pronto: template Olá compila e abre o .exe.
1 Editor e build: Monaco com Pascal, console de build, parser de erros. Pronto: erro marcado na linha certa.
2 Designer: parser .lfm, paleta (TLabel, TEdit, TButton, TComboBox, TCheckBox, TMemo, TDBGrid,
  TPanel, TPageControl, TMainMenu), inspetor, handlers no .pas. Pronto: form desenhado abre igual no Lazarus.
3 Agente: ferramentas, prompts, laço de correção, providers Claude e Ollama, chat lateral.
  Pronto: um cadastro de clientes com SQLite gerado só pela descrição, compilado e rodando.
4 Classes e Git: diagrama UML dos .pas, commits automáticos, modos Revisor e Professor.
  Pronto: diagrama igual às classes dos .pas.
5 Distribuição: instalador NSIS, manual em docs/, beta. Pronto: instala e compila em Windows limpo, sem Lazarus.

## Regras
- Atualize o docs/ESTADO.md ao fim de toda sessão: o que ficou pronto e o que faltou.
- Renderer nunca acessa disco ou rede: tudo por IPC (contrato em apps/ide/src/comum/api.ts);
  chave de API no safeStorage do Electron, nunca em arquivo de projeto.
- O processo principal só opera sobre o projeto aberto; caminhos vindos do renderer são relativos
  e validados para não sair da pasta do projeto.
- Testes com fixtures reais de .lfm e .pas; teste de integração compila o template de verdade.
- Código e comentários em português; identificadores sem acento; commits pequenos em português.
- Antes de qualquer dependência nova, justifique em uma linha no ESTADO.md.
- Nunca reescreva um arquivo inteiro quando um trecho resolve.
- Apresentar o produto como "IDE para Object Pascal compatível com a sintaxe Delphi", nunca como produto Delphi.
