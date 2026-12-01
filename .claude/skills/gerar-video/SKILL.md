---
name: gerar-video
description: Gera vídeo longo, short e story em português a partir de um tema, no padrão "E se…" analisado em gerador-videos/ANALISE.md. Use quando o usuário escrever "gerar vídeo: <tema>", "tema: <tema>", pedir um vídeo/short/story novo ou só mandar um tema.
---

# Gerar vídeo a partir de um tema

O usuário fornece **apenas o tema**. Não faça perguntas: decida premissa, elenco e duração e entregue
os arquivos prontos. Trabalhe em `gerador-videos/`.

1. **Prepare o motor** se `gerador-videos/motor/node_modules` ou `motor/vozes/*.onnx` não existirem:
   `bash gerador-videos/motor/instalar.sh`.
2. **Leia** `gerador-videos/GUIA-ROTEIRO.md` inteiro e use `roteiros/7-dias-sem-dormir.roteiro`
   como modelo de nível de qualidade.
3. **Pesquise o tema** e separe 5–6 fatos conferidos; cada um vira uma regra numerada. Não afirme
   nada que não tenha conferido. Em temas de saúde, não prometa cura nem dê orientação individual,
   e ponha "conteúdo educativo" na descrição.
4. **Escreva** `gerador-videos/roteiros/<slug>.roteiro` com as seções `LONGO`, `SHORT cronometro`,
   `STORY` e `CAPA`, seguindo a fórmula (abertura fria, "Este é você", etapas com regra,
   CTA aos 60%, clímax que reaproveita as regras, virada, comentário-chave, loop). Longo com pelo
   menos 80 cenas; uma frase por cena.
5. **Confira**: `python3 motor/gerar.py roteiros/<slug>.roteiro --folha`, abra todas as
   `saida/<slug>/folha_*.jpg` e a `capa.jpg` e corrija enquadramentos. Alvo: 2,5–4 s por cena.
6. **Renderize**: `python3 motor/gerar.py roteiros/<slug>.roteiro` (o longo leva cerca de 1,5× a
   própria duração; rode em segundo plano).
7. **Verifique** um quadro do meio de cada MP4 e a duração; depois envie os arquivos ao usuário
   com o conteúdo de `publicacao.md` (título, descrição, capítulos, hashtags).
8. Faça commit de roteiro e vídeos se o usuário trabalhar com o repositório (MP4 acima de 95 MB não
   entra no GitHub: recomprima com `ffmpeg -crf 23 -preset slow`).

Voz: sempre a do motor (Piper faber com o timbre aprovado). Não troque por outra voz sem o
usuário pedir.
