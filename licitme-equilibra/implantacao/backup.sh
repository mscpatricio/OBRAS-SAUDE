#!/usr/bin/env bash
# Cópia de segurança do banco do EQUILIBRA·IA (inclui os documentos, que ficam cifrados no banco).
#
#   implantacao/backup.sh                 # grava em implantacao/copias/
#   DESTINO=/mnt/copias MANTER_DIAS=60 implantacao/backup.sh
#
# Agende no cron do servidor, por exemplo às 2h:
#   0 2 * * * cd /opt/licitme-equilibra && implantacao/backup.sh >> /var/log/equilibra-backup.log 2>&1
#
# ATENÇÃO
# - A cópia contém dados pessoais (LGPD): guarde em disco cifrado ou cofre de acesso restrito
#   e leve uma via para fora do servidor.
# - A FERNET_KEY NÃO está na cópia. Sem ela os documentos não abrem: guarde a chave em outro
#   lugar seguro, separado das cópias.
# - A exclusão de 12 meses da LGPD vale também para as cópias: MANTER_DIAS apaga as antigas
#   (padrão: 30 dias). Não guarde cópias além do que a política da LICITME permite.
set -euo pipefail

cd "$(dirname "$0")/.."
DESTINO="${DESTINO:-implantacao/copias}"
MANTER_DIAS="${MANTER_DIAS:-30}"
mkdir -p "$DESTINO"
chmod 700 "$DESTINO"

arquivo="$DESTINO/equilibra-$(date +%Y%m%d-%H%M%S).dump"
umask 077
docker compose exec -T db pg_dump -U equilibra -d equilibra --format=custom > "$arquivo.parcial"
# uma cópia vazia ou cortada não substitui nada: só vale se o pg_restore conseguir listar
docker compose exec -T db pg_restore --list < "$arquivo.parcial" > /dev/null
mv "$arquivo.parcial" "$arquivo"
echo "$(date '+%F %T') cópia gravada: $arquivo ($(du -h "$arquivo" | cut -f1))"

find "$DESTINO" -name 'equilibra-*.dump' -type f -mtime +"$MANTER_DIAS" -print -delete | sed 's/^/cópia antiga apagada: /'
find "$DESTINO" -name '*.parcial' -type f -mtime +1 -delete
