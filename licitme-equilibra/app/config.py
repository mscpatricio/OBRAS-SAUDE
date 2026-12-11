"""Configuração lida do ambiente (.env). Nunca versionar o .env."""

from __future__ import annotations

import secrets
from datetime import date, datetime
from functools import lru_cache
from zoneinfo import ZoneInfo

from pydantic_settings import BaseSettings, SettingsConfigDict


class Config(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    ambiente: str = "desenvolvimento"
    database_url: str = "sqlite:///./equilibra.db"
    redis_url: str = "redis://localhost:6379/0"
    secret_key: str = ""
    fernet_key: str = ""
    anthropic_api_key: str = ""
    fuso_horario: str = "America/Belem"
    sessao_horas: int = 8

    # --- Ingestão (Fase 3)
    # local: processa no próprio servidor, logo após a resposta (desenvolvimento e testes)
    # rq:    enfileira no Redis; exige o worker `rq worker equilibra` (produção)
    fila_modo: str = "local"
    # auto: API da Anthropic se houver chave; senão, IA simulada (nunca em produção)
    ia_modo: str = "auto"
    ia_simulada_dir: str = "tests/fixtures/respostas_ia"
    ia_modelo_classificacao: str = "claude-haiku-5-5"
    ia_modelo_extracao: str = "claude-sonnet-5-5"
    # --- Redação e auditoria (Fase 4)
    ia_modelo_redacao: str = "claude-opus-5-5"
    ia_modelo_auditoria: str = "claude-sonnet-5-5"
    upload_max_mb: int = 25

    @property
    def producao(self) -> bool:
        return self.ambiente.lower() == "producao"

    def chave_sessao(self) -> str:
        """Chave do cookie de sessão. Em produção é obrigatória; em desenvolvimento,
        na falta dela, gera uma chave efêmera (as sessões caem a cada reinício)."""
        if self.secret_key:
            return self.secret_key
        if self.producao:
            raise RuntimeError("SECRET_KEY é obrigatória em produção.")
        return secrets.token_urlsafe(48)

    def ia_simulada(self) -> bool:
        """A IA simulada devolve respostas fixas de demonstração. Em produção é proibida:
        sem chave da API o sistema recusa processar, em vez de fingir uma extração."""
        modo = self.ia_modo.lower()
        if modo not in ("auto", "anthropic", "simulada"):
            raise RuntimeError("IA_MODO deve ser auto, anthropic ou simulada.")
        simulada = modo == "simulada" or (modo == "auto" and not self.anthropic_api_key)
        if simulada and self.producao:
            raise RuntimeError("Em produção a IA simulada é proibida: configure ANTHROPIC_API_KEY.")
        return simulada

    def hoje(self) -> date:
        """Data de hoje no fuso da operação — base de todos os prazos."""
        return datetime.now(ZoneInfo(self.fuso_horario)).date()


@lru_cache
def obter_config() -> Config:
    return Config()
