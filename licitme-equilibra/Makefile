.PHONY: instalar migrar rodar testar css worker lgpd radar gestao-diaria gestao-mensal verificar agendador manual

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

# Radar do PNCP: baixa os contratos dos órgãos monitorados
radar:
	.venv/bin/python -m app.cli radar-sincronizar

# Rotina diária da Gestão Contínua: radar, prazos, CCT nova e índice novo
gestao-diaria:
	.venv/bin/python -m app.cli gestao-diaria

# Rotina mensal da Gestão Contínua: mensalidade do mês e relatório do mês anterior
gestao-mensal:
	.venv/bin/python -m app.cli gestao-mensal

# Prontidão: o que falta para o primeiro dossiê real (acrescente ARGS=--tudo para testar IA, PNCP e e-mail)
verificar:
	.venv/bin/python -m app.cli verificar $(ARGS)

# Roda as rotinas diárias e mensais nas horas certas (alternativa ao cron)
agendador:
	.venv/bin/python -m app.cli agendador

# Gera docs/MANUAL.pdf a partir de docs/MANUAL.md
manual:
	.venv/bin/python docs/manual/gerar_pdf.py
