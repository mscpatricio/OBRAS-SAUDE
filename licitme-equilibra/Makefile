.PHONY: instalar migrar rodar testar css worker lgpd

instalar:
	python -m venv .venv && .venv/bin/pip install -e ".[dev]"

migrar:
	.venv/bin/alembic upgrade head

rodar:
	.venv/bin/uvicorn app.main:app --reload

testar:
	.venv/bin/pytest --cov=app --cov-report=term-missing

# Regera o CSS do painel depois de alterar templates (única etapa que usa Node)
css:
	npm install --no-audit --no-fund && npm run css

# Worker da fila de documentos (produção, FILA_MODO=rq)
worker:
	.venv/bin/rq worker equilibra --url $${REDIS_URL:-redis://localhost:6379/0}

# Rotina diária da LGPD: exclui os brutos de casos encerrados há mais de 12 meses
lgpd:
	.venv/bin/python -m app.cli lgpd-excluir
