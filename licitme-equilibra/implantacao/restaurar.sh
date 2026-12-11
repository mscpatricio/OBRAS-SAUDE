#!/usr/bin/env bash
# Restaura uma cópia feita pelo backup.sh. APAGA o banco atual e põe a cópia no lugar.
#
#   implantacao/restaurar.sh implantacao/copias/equilibra-20261211-020000.dump
#
# Pare antes o que escreve no banco e suba de novo depois:
#   docker compose stop web worker agendador
#   implantacao/restaurar.sh <arquivo>
#   docker compose up -d
# A FERNET_KEY do .env precisa ser a mesma de quando a cópia foi feita (ou conter a antiga:
# FERNET_KEY=nova,antiga).
set -euo pipefail

cd "$(dirname "$0")/.."
arquivo="${1:?informe o arquivo .dump}"
[ -f "$arquivo" ] || { echo "Arquivo não encontrado: $arquivo" >&2; exit 1; }

read -r -p "Isto APAGA o banco atual e restaura $arquivo. Digite RESTAURAR para continuar: " resposta
[ "$resposta" = "RESTAURAR" ] || { echo "Nada foi feito."; exit 1; }

docker compose exec -T db pg_restore -U equilibra -d equilibra --clean --if-exists --no-owner < "$arquivo"
docker compose run --rm migracao
echo "Restaurado. Confira: docker compose exec web python -m app.cli verificar"
