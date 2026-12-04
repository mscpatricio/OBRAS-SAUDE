# DELPHIA Studio

IDE para Object Pascal compatível com a sintaxe Delphi, com um agente de IA que projeta as classes,
desenha os formulários, escreve o código, compila com Free Pascal/Lazarus e entrega o executável nativo.
Autor: Prof. Dr. Patrício Almeida.

O projeto está na **Fase 1 (Editor e build)**: a IDE cria um projeto a partir de modelo, edita os fontes no
Monaco com realce Pascal, compila com o lazbuild, sublinha os erros do compilador na linha e roda o executável.
O designer de formulários e o agente de IA chegam nas fases seguintes — veja `docs/ESTADO.md` para o que está
pronto e o que falta, e `CLAUDE.md` para o plano completo.

## Rodar

Requisitos: Node 22+, pnpm 10+ e Lazarus (com `lazbuild`) instalado ou em `resources/toolchain/lazarus`.

```
pnpm install
pnpm toolchain   # mostra o compilador encontrado
pnpm dev         # abre a IDE
pnpm test        # inclui a compilação real do modelo Olá
```

Em Debian/Ubuntu o compilador vem de `sudo apt-get install fpc lcl lcl-utils lcl-gtk2 libgtk2.0-dev`.
