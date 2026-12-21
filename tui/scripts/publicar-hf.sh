#!/usr/bin/env bash
# Publica a versão de teste num Space do Hugging Face (sdk docker).
# Uso: HF_TOKEN=... scripts/publicar-hf.sh usuario/nome-do-space
set -euo pipefail
SPACE="${1:?informe usuario/nome-do-space}"
AQUI="$(cd "$(dirname "$0")/.." && pwd)"
TMP="$(mktemp -d)"
rsync -a --exclude node_modules --exclude dados --exclude docs --exclude testes --exclude deploy --exclude .git "$AQUI/" "$TMP/"
cp "$AQUI/deploy/huggingface/README.md" "$TMP/README.md"
cd "$TMP"
git init -q -b main
git add -A
git -c user.name="TUÍ" -c user.email="tui@localhost" commit -q -m "TUÍ versão de teste"
git push -f "https://user:${HF_TOKEN:?defina HF_TOKEN}@huggingface.co/spaces/${SPACE}" main
echo "Publicado: https://huggingface.co/spaces/${SPACE}"
