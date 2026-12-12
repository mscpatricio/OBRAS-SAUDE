"""Senhas (scrypt, biblioteca padrão) e autenticação."""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Usuario
from app.dominio.enums import Perfil
from app.servicos import eventos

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


class ErroDeSenha(Exception):
    """Troca de senha recusada; a mensagem vai para a tela."""


def trocar_senha(db: Session, usuario: Usuario, atual: str, nova: str, confirmacao: str, ip: str | None = None) -> None:
    """Troca a senha do próprio usuário. Exige a senha atual. Não faz commit."""
    if not conferir_senha(atual, usuario.senha_hash):
        raise ErroDeSenha("A senha atual não confere.")
    if len(nova) < SENHA_MINIMA:
        raise ErroDeSenha(f"A nova senha precisa de pelo menos {SENHA_MINIMA} caracteres.")
    if len(nova) > 200:
        raise ErroDeSenha("A nova senha pode ter no máximo 200 caracteres.")
    if nova != confirmacao:
        raise ErroDeSenha("A confirmação é diferente da nova senha.")
    if nova == atual:
        raise ErroDeSenha("A nova senha precisa ser diferente da atual.")
    usuario.senha_hash = gerar_hash(nova)
    eventos.registrar(db, "SENHA_TROCADA", usuario=usuario, entidade="usuario", entidade_id=usuario.id, ip=ip)


def criar_admin_inicial(db: Session, nome: str, email: str, senha: str) -> str:
    """Cria o primeiro administrador a partir das variáveis do servidor (hospedagem sem terminal).

    Só age enquanto a tabela de usuários está vazia: depois disso as variáveis são ignoradas,
    e a senha que vale é a que o usuário definiu no painel. Devolve o que aconteceu, para o log."""
    if db.scalar(select(Usuario.id).limit(1)) is not None:
        return "Já existe usuário cadastrado: ADMIN_EMAIL e ADMIN_SENHA foram ignoradas."
    email = email.strip().lower()
    if not email or not senha:
        return "Nenhum usuário cadastrado e ADMIN_EMAIL/ADMIN_SENHA não informadas: ninguém consegue entrar ainda."
    if "@" not in email or len(senha) < SENHA_MINIMA or len(senha) > 200:
        return f"Administrador inicial NÃO criado: ADMIN_EMAIL inválido ou ADMIN_SENHA com menos de {SENHA_MINIMA} caracteres."
    usuario = Usuario(nome=nome.strip() or "Administrador", email=email, perfil=Perfil.ADMIN, senha_hash=gerar_hash(senha))
    db.add(usuario)
    db.flush()
    eventos.registrar(db, "USUARIO_CRIADO", entidade="usuario", entidade_id=usuario.id, detalhes={"via": "admin-inicial"})
    db.commit()
    return f"Administrador inicial criado: {email}. Troque a senha em 'Minha senha' e apague ADMIN_SENHA do servidor."
