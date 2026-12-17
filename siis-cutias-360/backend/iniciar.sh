#!/bin/sh
# Início do serviço "api" no contêiner.
# Demonstração: cria o banco fictício na primeira vez. Produção: só cria as tabelas vazias.
set -e
cd "$(dirname "$0")"
if [ "${MODO_DEMO:-true}" = "true" ]; then
  BANCO=$(python -c "from app import config; print(config.DB_PATH)")
  if [ ! -f "$BANCO" ]; then
    echo "Criando o banco de demonstração (dados fictícios)..."
    python -m sintetico.gerar
  fi
else
  python -c "from app import db; c = db.conectar(); db.criar_esquema(c); c.close()"
fi
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORTA:-8000}"
