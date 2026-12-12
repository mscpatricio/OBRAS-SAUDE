#!/bin/sh
# Partida do painel em hospedagem de contêiner único (Render, Railway, Fly...), onde não há
# terminal nem serviço separado de migração: prepara o banco, garante o primeiro administrador
# e sobe o painel na porta que a hospedagem informar em PORT.
# No servidor próprio (docker compose) isto não é usado: lá cada passo é um serviço.
set -e

alembic upgrade head
# No Supabase, fecha as tabelas para a API de dados dele; em outro banco não faz nada
python -m app.cli blindar-banco
python -m app.cli admin-inicial

# Rotinas diárias e mensais (LGPD, radar, Gestão Contínua) no mesmo contêiner, quando a
# hospedagem não oferece serviço separado para elas.
if [ "${AGENDADOR_JUNTO:-0}" = "1" ]; then
  python -m app.cli agendador &
fi

exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --proxy-headers --forwarded-allow-ips "*"
