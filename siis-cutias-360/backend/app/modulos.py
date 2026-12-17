"""Registro de módulos (Parte D). Cada módulo tem um manifest.yaml em backend/modulos/<codigo>/.
A licença por município fica em governanca_licenca, assinada com HMAC (chave do fornecedor),
para impedir ativação indevida editando o banco."""
from __future__ import annotations

import hashlib
import hmac
from functools import lru_cache

import yaml
from fastapi import HTTPException

from . import config, db

MUNICIPIO = "1600212"
ORDEM = ["BASE", "M1", "M2", "M3", "M4", "M5", "M6", "M7", "M8", "M9"]
CATALOGO = ORDEM


@lru_cache(maxsize=None)
def manifestos() -> dict[str, dict]:
    out = {}
    for cod in ORDEM:
        arq = config.MODULOS_DIR / cod / "manifest.yaml"
        out[cod] = yaml.safe_load(arq.read_text(encoding="utf-8"))
    return out


def assinar(municipio, modulo, ativo, inicio, fim) -> str:
    msg = f"{municipio}|{modulo}|{int(ativo)}|{inicio}|{fim}".encode()
    return hmac.new(config.LICENCA_CHAVE.encode(), msg, hashlib.sha256).hexdigest()


def ativos(con=None) -> set[str]:
    fechar = con is None
    con = con or db.conectar()
    try:
        out = {"BASE"}
        for r in db.linhas(con, "SELECT * FROM governanca_licenca WHERE municipio=?", (MUNICIPIO,)):
            valida = hmac.compare_digest(r["assinatura"], assinar(r["municipio"], r["modulo"], r["ativo"], r["inicio"], r["fim"]))
            if r["ativo"] and valida:
                out.add(r["modulo"])
        return out
    finally:
        if fechar:
            con.close()


def definir(modulo: str, ativo: bool, con) -> set[str]:
    """Liga/desliga um módulo. Recusa ativar sem as dependências e desligar algo de que outro ativo depende."""
    man = manifestos()
    if modulo not in man or modulo == "BASE":
        raise HTTPException(400, "Módulo inválido")
    atuais = ativos(con)
    if ativo:
        faltam = [r for r in man[modulo]["requer"] if r not in atuais]
        if faltam:
            raise HTTPException(409, f"Ative antes: {', '.join(faltam)}")
    else:
        dependentes = [m for m in atuais if modulo in man[m]["requer"]]
        if dependentes:
            raise HTTPException(409, f"Desative antes: {', '.join(dependentes)}")
    r = db.um(con, "SELECT inicio, fim FROM governanca_licenca WHERE municipio=? AND modulo=?", (MUNICIPIO, modulo)) or {"inicio": "2026-12-01", "fim": "2027-11-30"}
    con.execute("INSERT OR REPLACE INTO governanca_licenca VALUES (?,?,?,?,?,?)",
                (MUNICIPIO, modulo, int(ativo), r["inicio"], r["fim"], assinar(MUNICIPIO, modulo, int(ativo), r["inicio"], r["fim"])))
    con.commit()
    return ativos(con)


def exigir(modulo: str):
    if modulo not in ativos():
        raise HTTPException(403, "Módulo não contratado")
