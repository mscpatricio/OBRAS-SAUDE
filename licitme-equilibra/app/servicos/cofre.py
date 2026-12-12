"""Cifra dos documentos em repouso (regra inegociável 7 — LGPD).

A chave Fernet vem do ambiente (`FERNET_KEY`) e nunca é gravada no banco. Para trocar a
chave sem perder o acervo, informe as duas separadas por vírgula — a nova primeiro: o
sistema cifra com a primeira e decifra com qualquer uma delas.
"""

from __future__ import annotations

import json

from cryptography.fernet import Fernet, InvalidToken, MultiFernet

from app.config import Config


class ErroDeCofre(Exception):
    """Sem chave, com chave inválida ou com conteúdo que a chave atual não abre."""


class Cofre:
    def __init__(self, chaves: str):
        lista = [c.strip() for c in (chaves or "").split(",") if c.strip()]
        if not lista:
            raise ErroDeCofre(
                "FERNET_KEY não está configurada. Sem ela o sistema não recebe documentos: "
                "eles só podem ser guardados cifrados."
            )
        # Fernet pede base64 "urlsafe"; painéis de hospedagem costumam gerar base64 comum
        # (com + e /). São os mesmos 32 bytes: só muda a grafia.
        lista = [c.replace("+", "-").replace("/", "_") for c in lista]
        try:
            self._fernet = MultiFernet([Fernet(c.encode()) for c in lista])
        except (ValueError, TypeError) as erro:
            raise ErroDeCofre("FERNET_KEY inválida: gere uma chave com Fernet.generate_key().") from erro

    @classmethod
    def da_config(cls, config: Config) -> Cofre:
        return cls(config.fernet_key)

    def cifrar(self, conteudo: bytes) -> bytes:
        return self._fernet.encrypt(conteudo)

    def cifrar_json(self, dados) -> bytes:
        return self.cifrar(json.dumps(dados, ensure_ascii=False).encode("utf-8"))

    def decifrar(self, cifrado: bytes) -> bytes:
        try:
            return self._fernet.decrypt(cifrado)
        except InvalidToken as erro:
            raise ErroDeCofre(
                "O conteúdo não pôde ser decifrado com a chave configurada (FERNET_KEY trocada ou arquivo corrompido)."
            ) from erro
