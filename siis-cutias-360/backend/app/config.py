"""Configuração central lida do ambiente (.env)."""
import os
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
RAIZ = BACKEND.parent
PARAMETROS = RAIZ / "parametros"
DADOS = RAIZ / "dados"
ENTRADA = RAIZ / "entrada"
MODULOS_DIR = BACKEND / "modulos"
FRONT_DIST = RAIZ / "frontend" / "dist"


def _carregar_env():
    arq = RAIZ / ".env"
    if arq.exists():
        for linha in arq.read_text(encoding="utf-8").splitlines():
            linha = linha.strip()
            if linha and not linha.startswith("#") and "=" in linha:
                k, v = linha.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


_carregar_env()

MODO_DEMO = os.getenv("MODO_DEMO", "true").lower() == "true"
# Dados sintéticos e reais NUNCA no mesmo banco (regra 12)
# Pasta do banco (no Docker, o volume persistente). Cada modo tem o seu arquivo.
BANCO_DIR = Path(os.getenv("BANCO_DIR") or DADOS)
DB_PATH = Path(os.getenv("DATABASE_PATH") or BANCO_DIR / ("demo.sqlite" if MODO_DEMO else "producao.sqlite"))
JWT_SECRET = os.getenv("JWT_SECRET", "troque-este-segredo-em-producao")
LICENCA_CHAVE = os.getenv("LICENCA_CHAVE", "chave-do-fornecedor-demo")
IA_PROVEDOR = os.getenv("IA_PROVEDOR", "template")  # template | anthropic
IA_CHAVE = os.getenv("IA_CHAVE", "")
IA_MODELO = os.getenv("IA_MODELO", "")  # nome do modelo indicado pelo provedor
SAL_CPF = os.getenv("SAL_CPF", "sal-demo")
DATA_REFERENCIA = os.getenv("DATA_REFERENCIA", "2026-12-15")
