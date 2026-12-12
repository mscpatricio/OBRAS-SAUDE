# EQUILIBRA·IA — imagem única para o painel, o worker da fila e o agendador.
FROM python:3.13-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Tesseract (OCR em português) e as bibliotecas do WeasyPrint (PDF do dossiê)
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      tesseract-ocr tesseract-ocr-por \
      libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 fonts-dejavu \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/equilibra

COPY pyproject.toml alembic.ini ./
COPY app ./app
COPY implantacao/iniciar.sh ./implantacao/iniciar.sh
# Instalação "no lugar": painel, worker e agendador leem o código desta pasta, com os
# modelos de tela, os prompts e os arquivos estáticos que acompanham o código.
RUN pip install -e .
ENV PYTHONPATH=/opt/equilibra

# O sistema não roda como root
RUN useradd --system --create-home --uid 10001 equilibra
USER equilibra

EXPOSE 8000
# Só o serviço "web" publica a porta; o proxy (Caddy) cuida do HTTPS e repassa o IP de origem.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
