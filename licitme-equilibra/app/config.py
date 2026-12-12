"""Configuração lida do ambiente (.env). Nunca versionar o .env."""

from __future__ import annotations

import secrets
from datetime import date, datetime
from decimal import Decimal
from functools import lru_cache
from zoneinfo import ZoneInfo

from pydantic import field_validator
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

    # --- Primeiro acesso em hospedagem sem terminal: enquanto não existir nenhum usuário,
    # `python -m app.cli admin-inicial` cria o administrador com estes dados. Depois de entrar,
    # troque a senha na tela "Minha senha" e apague ADMIN_SENHA das variáveis do servidor.
    admin_nome: str = "Administrador"
    admin_email: str = ""
    admin_senha: str = ""

    @field_validator("database_url")
    @classmethod
    def _driver_do_postgres(cls, url: str) -> str:
        """Hospedagens entregam `postgres://` ou `postgresql://`; o sistema usa o driver psycopg 3."""
        for prefixo in ("postgres://", "postgresql://"):
            if url.startswith(prefixo):
                return "postgresql+psycopg://" + url[len(prefixo):]
        return url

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

    # --- Radar (Fase 5): API pública de consulta do PNCP
    # api:     consulta o PNCP de verdade
    # gravado: lê respostas gravadas em PNCP_GRAVADO_DIR (desenvolvimento e testes; nunca em produção)
    pncp_modo: str = "api"
    pncp_url: str = "https://pncp.gov.br/api/consulta"
    pncp_gravado_dir: str = "tests/fixtures/pncp"
    pncp_timeout_s: int = 90
    pncp_tamanho_pagina: int = 100
    # Primeira sincronização de um órgão: quantos dias para trás (a API aceita no máximo 365)
    pncp_dias_iniciais: int = 365

    # --- Alertas ao analista (Fase 5). Sem nada configurado, o alerta fica só no painel.
    smtp_host: str = ""
    smtp_porta: int = 587
    smtp_usuario: str = ""
    smtp_senha: str = ""
    smtp_remetente: str = ""
    smtp_tls: bool = True
    # Provedor de WhatsApp: qualquer serviço que aceite POST JSON {"para", "mensagem"} com
    # "Authorization: Bearer <token>". Ajuste o adaptador em app/radar/alertas.py ao provedor.
    whatsapp_url: str = ""
    whatsapp_token: str = ""

    # --- Financeiro (Fase 5): condições padrão do roteiro; cada caso pode ter as suas
    exito_percentual: Decimal = Decimal("8")
    exito_parcelas_max: int = 3
    comissao_comercial_pct: Decimal = Decimal("5")
    comissao_advogado_pct: Decimal = Decimal("15")
    cobranca_dias_vencimento: int = 10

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

    def pncp_gravado(self) -> bool:
        """Respostas gravadas do PNCP servem para desenvolver e testar. Em produção são
        proibidas: o radar mostraria contratos que não são os publicados."""
        modo = self.pncp_modo.lower()
        if modo not in ("api", "gravado"):
            raise RuntimeError("PNCP_MODO deve ser api ou gravado.")
        if modo == "gravado" and self.producao:
            raise RuntimeError("Em produção o PNCP gravado é proibido: use PNCP_MODO=api.")
        return modo == "gravado"

    def hoje(self) -> date:
        """Data de hoje no fuso da operação — base de todos os prazos."""
        return datetime.now(ZoneInfo(self.fuso_horario)).date()


@lru_cache
def obter_config() -> Config:
    return Config()
