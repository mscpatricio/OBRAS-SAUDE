# Gerador de vídeos, shorts e stories

Você dá **o tema**. O gerador entrega, em português:

- `…-longo.mp4` — vídeo 16:9 (1920×1080) para YouTube
- `…-short.mp4` — vertical 9:16 (1080×1920) para Shorts / Reels / TikTok
- `…-story.mp4` — vertical curto para Stories, com chamada para o vídeo
- `capa.jpg` — miniatura 1280×720
- `publicacao.md` — título, descrição, capítulos com minutagem, hashtags e comentário fixado

O padrão segue a análise dos vídeos de referência (`ANALISE.md`): premissa "E se…", narração em
2ª pessoa, regras numeradas, escalada dia a dia, clímax que reaproveita tudo, final em loop,
legendas palavra a palavra e interface de jogo na tela.

## Como usar

No Claude Code, dentro deste repositório, basta escrever:

> **gerar vídeo: \<seu tema\>**

O Claude segue a skill `.claude/skills/gerar-video`: pesquisa o tema, escreve o roteiro em
`roteiros/<tema>.roteiro` no molde do `GUIA-ROTEIRO.md`, confere os quadros e renderiza tudo em
`saida/<tema>/`.

Manual:

```bash
motor/instalar.sh                                         # uma vez por ambiente
python3 motor/gerar.py roteiros/7-dias-sem-dormir.roteiro --folha   # confere 1 quadro por cena
python3 motor/gerar.py roteiros/7-dias-sem-dormir.roteiro           # renderiza tudo
python3 motor/gerar.py roteiros/x.roteiro --so short,story          # só alguns formatos
```

## O que há aqui

| Pasta | Conteúdo |
|---|---|
| `ANALISE.md` | Análise detalhada dos dois vídeos de referência |
| `GUIA-ROTEIRO.md` | A fórmula do roteiro + referência completa da linguagem `.roteiro` |
| `roteiros/` | Roteiros (um arquivo por tema). `7-dias-sem-dormir.roteiro` é o exemplo completo |
| `motor/gerar.py` | Roteiro → voz → linha do tempo → renderização → MP4 |
| `motor/som.py` | Trilha musical por clima e efeitos sonoros, tudo sintetizado (sem direitos de terceiros) |
| `motor/palco/` | O "palco" animado: personagens, 29 cenários, câmera, HUD e legendas |
| `saida/<tema>/` | Vídeos prontos |

Voz: Piper `pt_BR-faber-medium` com o timbre já aprovado nos vídeos anteriores; personagens usam
a mesma voz com altura diferente. Emojis: Twemoji (CC-BY 4.0). Fontes: Lilita One, Baloo 2 e Fredoka (OFL).
