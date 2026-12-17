"""Autenticação (token assinado, estilo JWT HS256), perfis e LGPD.
Todo acesso a dado nominal grava governanca_log_acesso (quem, quando, o quê, por quê)."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from datetime import datetime

from fastapi import Depends, Header, HTTPException

from . import config, db

PERFIS = {
    "gestor": {"nome": "Gestor(a)", "nominal": True},
    "coord_aps": {"nome": "Coordenação da APS", "nominal": True},
    "vigilancia": {"nome": "Vigilância", "nominal": True},
    "farmacia": {"nome": "Farmácia", "nominal": False},
    "planejamento": {"nome": "Planejamento", "nominal": False},
    "equipe": {"nome": "Equipe de saúde", "nominal": True},   # só a própria equipe
    "conselho": {"nome": "Conselho de Saúde", "nominal": False},  # só agregados
    "admin_ti": {"nome": "Administração de TI", "nominal": False},
    "publico": {"nome": "Portal público", "nominal": False},
}


def hash_senha(senha: str) -> str:
    sal = "siis"
    return hashlib.pbkdf2_hmac("sha256", senha.encode(), sal.encode(), 120_000).hex()


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def criar_token(usuario: dict, horas: int = 12) -> str:
    cab = _b64(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    corpo = _b64(json.dumps({"sub": usuario["login"], "perfil": usuario["perfil"], "equipe": usuario.get("equipe_ine"),
                             "nome": usuario["nome"], "exp": int(time.time()) + horas * 3600}).encode())
    ass = _b64(hmac.new(config.JWT_SECRET.encode(), f"{cab}.{corpo}".encode(), hashlib.sha256).digest())
    return f"{cab}.{corpo}.{ass}"


def ler_token(token: str) -> dict:
    try:
        cab, corpo, ass = token.split(".")
        esperado = _b64(hmac.new(config.JWT_SECRET.encode(), f"{cab}.{corpo}".encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(ass, esperado):
            raise ValueError
        dados = json.loads(base64.urlsafe_b64decode(corpo + "=" * (-len(corpo) % 4)))
        if dados["exp"] < time.time():
            raise ValueError
        return dados
    except Exception:
        raise HTTPException(401, "Sessão expirada ou inválida. Entre novamente.")


def usuario_atual(authorization: str = Header(default="")) -> dict:
    if not authorization.startswith("Bearer "):
        raise HTTPException(401, "Entre no sistema para continuar.")
    return ler_token(authorization[7:])


def exigir_perfis(*perfis):
    def dep(u: dict = Depends(usuario_atual)):
        if u["perfil"] not in perfis:
            raise HTTPException(403, "Seu perfil não tem acesso a esta informação.")
        return u
    return dep


def pode_ver_nominal(u: dict) -> bool:
    return PERFIS.get(u["perfil"], {}).get("nominal", False)


def registrar_acesso(u: dict, recurso: str, motivo: str, nominal: bool):
    con = db.conectar()
    try:
        con.execute("INSERT INTO governanca_log_acesso (quando,usuario,perfil,recurso,motivo,nominal) VALUES (?,?,?,?,?,?)",
                    (datetime.now().isoformat(timespec="seconds"), u["sub"], u["perfil"], recurso, motivo, int(nominal)))
        con.commit()
    finally:
        con.close()


def mascarar_nome(nome: str) -> str:
    partes = nome.split()
    return " ".join(p[0] + "." for p in partes[:-1]) + " " + partes[-1][0] + "." if partes else ""
