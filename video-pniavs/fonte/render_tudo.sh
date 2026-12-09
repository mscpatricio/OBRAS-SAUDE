#!/bin/bash
# Renderiza todos os quadros em 4 processos e monta o MP4 final (1920x1080, 30 fps).
set -e
cd "$(dirname "$0")"
OUT="${1:-frames}"; rm -rf "$OUT"; mkdir -p "$OUT"
python3 build.py
TOT=$(python3 -c "import json,math;print(math.ceil(json.load(open('tl.json'))['total']*30))")
Q=$(( (TOT+3)/4 ))
for k in 0 1 2 3; do node render.cjs full $((k*Q)) $(((k+1)*Q)) "$OUT" & done; wait
ffmpeg -v error -y -framerate 30 -i "$OUT/f%05d.jpg" -i voz.wav -i music.wav \
  -filter_complex "[2:a]volume=0.20[m];[1:a][m]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[a]" \
  -map 0:v -map "[a]" -c:v libx264 -preset slow -crf 18 -pix_fmt yuv420p -movflags +faststart -c:a aac -b:a 192k -shortest ../pniavs-politica-publica.mp4
echo PRONTO
