"""Senhas (scrypt, biblioteca padrão) e autenticação."""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Usuario

_N, _R, _P, _TAMANHO = 2**14, 8, 1, 32
SENHA_MINIMA = 10


def gerar_hash(senha: str) -> str:
    sal = secrets.token_bytes(16)
    derivada = hashlib.scrypt(senha.encode(), salt=sal, n=_N, r=_R, p=_P, dklen=_TAMANHO)
    b64 = lambda b: base64.b64encode(b).decode()  # noqa: E731
    return f"scrypt${_N}${_R}${_P}${b64(sal)}${b64(derivada)}"


def conferir_senha(senha: str, senha_hash: str) -> bool:
    try:
        esquema, n, r, p, sal, esperado = senha_hash.split("$")
        if esquema != "scrypt":
            return False
        esperado_b = base64.b64decode(esperado)
        derivada = hashlib.scrypt(
            senha.encode(), salt=base64.b64decode(sal), n=int(n), r=int(r), p=int(p), dklen=len(esperado_b)
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(derivada, esperado_b)


# Hash usado quando o e-mail não existe, para o tempo de resposta não revelar quais existem.
_HASH_FALSO = gerar_hash(secrets.token_urlsafe(16))


def autenticar(db: Session, email: str, senha: str) -> Usuario | None:
    usuario = db.scalar(select(Usuario).where(Usuario.email == email.strip().lower()))
    if usuario is None:
        conferir_senha(senha, _HASH_FALSO)
        return None
    if not conferir_senha(senha, usuario.senha_hash) or not usuario.ativo:
        return None
    return usuario
