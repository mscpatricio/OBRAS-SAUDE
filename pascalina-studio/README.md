# PASCALINA Studio

IDE para Object Pascal compatível com a sintaxe Delphi, com um agente de IA que projeta as classes,
desenha os formulários, escreve o código, compila com Free Pascal/Lazarus e entrega o executável nativo.
Autor: Prof. Dr. Patrício Almeida.

O projeto está na **Fase 3 (Agente)**: a IDE cria um projeto a partir de modelo, desenha os formulários,
compila com o lazbuild, sublinha os erros na linha e roda o executável; no chat lateral, o agente propõe um plano,
escreve units e formulários, compila e corrige (Claude pela API da Anthropic ou modelo local pelo Ollama).
O agente ainda não foi validado com um modelo de verdade — veja
`docs/ESTADO.md` para o que está pronto e o que falta, e `CLAUDE.md` para o plano completo.

## Rodar

Requisitos: Node 22+, pnpm 10+ e Lazarus (com `lazbuild`) instalado ou em `resources/toolchain/lazarus`.

```
pnpm install
pnpm toolchain   # mostra o compilador encontrado
pnpm dev         # abre a IDE
pnpm test        # inclui a compilação real do modelo Olá
```

Em Debian/Ubuntu o compilador vem de `sudo apt-get install fpc lcl lcl-utils lcl-gtk2 libgtk2.0-dev`.
