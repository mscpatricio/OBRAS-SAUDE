# TUÍ, versão de teste para a internet (Hugging Face Spaces, Render ou outro serviço com Docker).
FROM node:22-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg ca-certificates && rm -rf /var/lib/apt/lists/*
# Hugging Face Spaces roda como usuário 1000
RUN useradd -m -u 1000 tui || true
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY --chown=1000 . .
ARG TUI_STT_MODELO=onnx-community/whisper-small
ENV TUI_STT_MODELO=$TUI_STT_MODELO \
    TUI_MODELOS_DIR=/app/modelos \
    TUI_ARQUIVO_DADOS=/tmp/tui-dados.json \
    TUI_VERSAO_TESTE=1 \
    PORT=7860
RUN npx tsx scripts/baixar-modelo-voz.mts && chown -R 1000 /app/modelos
USER 1000
EXPOSE 7860
CMD ["npx", "tsx", "src/servidor/index.ts"]
