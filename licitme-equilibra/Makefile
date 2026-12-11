.PHONY: instalar migrar rodar testar css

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
