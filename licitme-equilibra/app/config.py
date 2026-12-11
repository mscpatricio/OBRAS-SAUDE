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

    def hoje(self) -> date:
        """Data de hoje no fuso da operação — base de todos os prazos."""
        return datetime.now(ZoneInfo(self.fuso_horario)).date()


@lru_cache
def obter_config() -> Config:
    return Config()
