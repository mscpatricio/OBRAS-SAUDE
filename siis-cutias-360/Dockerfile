# SIIS Cutias 360 – imagem única (API + telas). Software livre, sem custo de licença.

# 1) Telas (React/Vite) compiladas
FROM node:22-slim AS telas
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# 2) API (Python/FastAPI) servindo as telas compiladas
FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    MODO_DEMO=true BANCO_DIR=/app/dados/banco
WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend/ backend/
COPY parametros/ parametros/
COPY dados/reais/ dados/reais/
COPY exemplos/ exemplos/
COPY --from=telas /app/frontend/dist frontend/dist
RUN mkdir -p dados/banco entrada/processados && useradd --system --uid 1000 siis && chown -R siis /app/dados /app/entrada
USER siis
WORKDIR /app/backend
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8000/api/saude').status == 200 else 1)"
CMD ["./iniciar.sh"]
