#!/usr/bin/env bash
# Prepara o motor num ambiente novo: voz (Piper), fontes/emojis (npm) e dependências Python.
set -e
cd "$(dirname "$0")"
pip install -q piper-tts numpy
npm install --silent
mkdir -p vozes
for f in pt_BR-faber-medium.onnx pt_BR-faber-medium.onnx.json; do
  [ -s "vozes/$f" ] || curl -sSL -o "vozes/$f" "https://huggingface.co/rhasspy/piper-voices/resolve/main/pt/pt_BR/faber/medium/$f"
done
command -v ffmpeg >/dev/null || { echo "Falta o ffmpeg"; exit 1; }
node -e "require('playwright')" 2>/dev/null || echo "Aviso: instale o Playwright (npm i -g playwright && npx playwright install chromium)"
echo "Motor pronto."
