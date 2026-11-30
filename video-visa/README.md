# Vídeo: "POV: Você É uma Denúncia que Nasceu Há 9 Segundos"

Vídeo de apresentação do conceito do Sistema de Vigilância Sanitária, no formato do vídeo de
referência "POV: Você É uma IA que Nasceu Há 9 Segundos" (canal Cenário Sombrio): narração em
segunda pessoa, voz do sistema intercalada, capítulos, fundo preto com grade de pontos e gráficos
minimalistas em vermelho e branco.

Aqui o "você" é uma denúncia. Ela nasce três vezes no papel e morre na gaveta; na quarta, nasce
dentro do sistema e chega até a inspeção.

| Capítulo | O que mostra do sistema |
| --- | --- |
| 1. Nove segundos | O problema: denúncia em papel, arquivada sem chegar a ninguém |
| 2. A gaveta | Poucos fiscais, muitos estabelecimentos, informação espalhada que não se cruza |
| 3. O protocolo | Registro com protocolo, retorno ao cidadão, georreferenciamento, cadastro único com histórico |
| 4. O risco | Classificação de risco e fila priorizada; a decisão continua sendo da fiscal |
| 5. A inspeção | Roteiro no tablet sem conexão, evidências, auto de infração na tela, prazo e reinspeção automática |
| 6. Encerrada | Painel de gestão por território e resposta ao denunciante |

## Importante

- O sistema ainda é um conceito. As funcionalidades do vídeo são as típicas de um sistema de VISA,
  não um retrato de algo já implementado. Ajuste `roteiro.py` conforme o escopo real.
- A cidade, a fiscal, o restaurante, os protocolos e todos os números são inventados.
- Referências reais citadas: Lei 9.782/1999 (Sistema Nacional de Vigilância Sanitária),
  Lei 6.437/1977 (infrações sanitárias) e RDC Anvisa 216/2004 (alimento preparado sob
  refrigeração abaixo de 5 °C).
- Narração e trilha são sintéticas. Para voz humana, grave sobre `legendas.srt`.

## Como gerar

Requisitos: Python 3 com `pillow`, `numpy` e `piper-tts`; `ffmpeg`; fontes JetBrains Mono e Inter.

```bash
mkdir -p vozes saida
base=https://huggingface.co/rhasspy/piper-voices/resolve/main/pt/pt_BR
for v in faber cadu; do for e in onnx onnx.json; do
  curl -L -o vozes/pt_BR-$v-medium.$e $base/$v/medium/pt_BR-$v-medium.$e
done; done

python3 audio.py vozes saida            # narração, trilha, timeline.json, legendas.srt
python3 render.py saida --still 22,195  # quadros de conferência (segundos)
python3 render.py saida                 # saida/video.mp4 (1920x1080, 30 fps)
```

- `roteiro.py`: texto, pausas, cena de cada fala e deixas de sincronismo.
- `audio.py`: sintetiza cada fala, monta a linha do tempo e a trilha.
- `render.py`: uma função `c_<cena>` por cena; desenha cada quadro e envia ao ffmpeg.

Ao mudar o texto, apague `saida/seg/` antes de rodar `audio.py` de novo.
