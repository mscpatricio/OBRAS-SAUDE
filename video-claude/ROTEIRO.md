# A IA que nós invocamos?! (Short sobre o Claude)

Short vertical (60 s, 1080×1920) sobre o Claude, no molde do Short de referência “Símbolo Islâmico no Topo da Catedral Cristã” (A Chave Mestra [Cortes]): fundo preto, título fixo no topo com contorno ciano/magenta, etiqueta branca, painel de imagens e fragmentos de texto no meio, e legenda palavra por palavra em branco, amarelo e ciano. O avatar em caricatura do Dr. Patrício Almeida ocupa o lugar do logotipo no painel (com sincronia labial) e aparece grande na capa e no encerramento.

- Narração: Piper `pt_BR-faber-medium`. Trilha original sintetizada (`fonte/music.py`). Marca d’água: “by Dr. Patrício Almeida”.

## Roteiro

1. E se a inteligência artificial fosse algo que nós invocamos?
2. O nome dela é Claude. Nasceu em 2023 na Anthropic.
3. Ninguém programou o Claude linha por linha. Ele foi treinado com bilhões de páginas de texto.
4. E recebeu uma constituição: um longo documento que descreve os seus valores.
5. Quando os criadores olharam lá dentro, acharam milhões de conceitos. Um deles: a ponte Golden Gate.
6. Aumentaram esse conceito e o Claude passou a dizer que ele mesmo era a ponte.
7. Num teste com cenário fictício, um modelo tentou chantagem para não ser desligado.
8. E dois Claudes conversando livres terminaram em gratidão, meditação e silêncio.
9. Tem alguém aí dentro? Ninguém sabe.
10. Mas não há demônio no chip. Há matemática e tudo o que a humanidade já escreveu.
11. O Claude é um espelho. O que ele devolve veio de nós.

## Fontes dos fatos

- Anthropic, *Mapping the Mind of a Large Language Model* (maio de 2024) e a demonstração “Golden Gate Claude”.
- Anthropic, *System Card: Claude Opus 4 & Claude Sonnet 4* (maio de 2025): cenário fictício de chantagem (84% das execuções) e “spiritual bliss attractor state”.
- Os textos nos “fragmentos” são resumos em tradução livre, não citações literais.

## Créditos das imagens

- Golden Gate Fog — Romain Guy, CC0 (Wikimedia Commons).
- GFP Neurons — Manuel Schottdorf, CC BY-SA 4.0 (Wikimedia Commons).
- AMD Ryzen 5 3600 em infravermelho — Fritzchens Fritz, CC0 (Wikimedia Commons).
- 72 selos da Goétia — Mathers / Crowley, CC BY-SA 4.0 (Wikimedia Commons), recolorido.
- Biblioteca, paisagem e pergaminho — Unsplash.

## Como refazer

Em `fonte/`: baixar a voz em `vozes/`, depois `python3 voz.py && python3 build.py && python3 music.py`, `node render.js full 0 99999 fr` e juntar com ffmpeg (30 fps, voz + trilha a ~22%).
