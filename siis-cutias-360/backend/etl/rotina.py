"""Rotina de fundo: processa a pasta entrada/ e faz o backup diário do banco.

Uso:
    python -m etl.rotina              # fica rodando (serviço "rotina" do docker-compose)
    python -m etl.rotina --uma-vez    # roda um ciclo e sai (para agendar no cron do servidor)

O backup usa a cópia "a quente" do SQLite e, logo depois, abre a cópia e confere a integridade
(PRAGMA integrity_check). Isso é o teste de restauração: se a cópia não abre íntegra, o erro fica registrado.
"""
from __future__ import annotations

import argparse
import os
import sqlite3
import time
from datetime import date, datetime
from pathlib import Path

from app import config, db
from etl import importar as IMP

# backups separados por modo: demonstração e produção nunca se misturam
PASTA_BACKUP = Path(os.getenv("BACKUP_DIR") or config.DB_PATH.parent / "backups" / config.DB_PATH.stem)
MANTER = int(os.getenv("BACKUP_MANTER", "14"))
MINUTOS = int(os.getenv("ROTINA_MINUTOS", "15"))


def _registrar(con, fonte, inicio, situacao, registros, mensagem):
    con.execute("INSERT INTO governanca_execucao_etl (fonte,inicio,fim,situacao,registros,mensagem) VALUES (?,?,?,?,?,?)",
                (fonte, inicio, datetime.now().isoformat(timespec="seconds"), situacao, registros, mensagem))
    con.commit()


def backup(con, pasta: Path = PASTA_BACKUP, manter: int = MANTER) -> dict:
    """Copia o banco, confere a cópia e apaga as mais antigas (mantém as últimas `manter`)."""
    inicio = datetime.now().isoformat(timespec="seconds")
    pasta.mkdir(parents=True, exist_ok=True)
    destino = pasta / f"siis-{datetime.now():%Y%m%d-%H%M%S-%f}.sqlite"
    copia = sqlite3.connect(destino)
    try:
        con.backup(copia)
    finally:
        copia.close()
    teste = sqlite3.connect(destino)
    try:
        integridade = teste.execute("PRAGMA integrity_check").fetchone()[0]
        tabelas = teste.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table'").fetchone()[0]
    finally:
        teste.close()
    ok = integridade == "ok"
    antigos = sorted(pasta.glob("siis-*.sqlite"))[:-manter] if manter > 0 else []
    for a in antigos:
        a.unlink()
    _registrar(con, "Backup do banco", inicio, "ok" if ok else "erro", tabelas,
               f"{destino.name}: teste de restauração {'ok' if ok else 'FALHOU (' + integridade + ')'}; {len(antigos)} cópia(s) antiga(s) apagada(s)")
    return {"arquivo": str(destino), "ok": ok, "tabelas": tabelas, "apagados": len(antigos)}


def precisa_backup(pasta: Path = PASTA_BACKUP) -> bool:
    hoje = date.today().strftime("%Y%m%d")
    return not any(p.name.startswith(f"siis-{hoje}") for p in pasta.glob("siis-*.sqlite"))


def ciclo() -> dict:
    con = db.conectar()
    try:
        db.criar_esquema(con)
        res = {"importacao": IMP.processar_pasta(con, "rotina")}
        if precisa_backup():
            res["backup"] = backup(con)
        return res
    finally:
        con.close()


def main():
    ap = argparse.ArgumentParser(description="Rotina do SIIS: pasta de entrada e backup diário")
    ap.add_argument("--uma-vez", action="store_true", help="roda um ciclo e sai")
    args = ap.parse_args()
    while True:
        r = ciclo()
        n = len(r["importacao"])
        print(f"{datetime.now():%d/%m/%Y %H:%M} rotina: {n} arquivo(s) processado(s)" + (" · backup feito" if "backup" in r else ""), flush=True)
        if args.uma_vez:
            break
        time.sleep(MINUTOS * 60)


if __name__ == "__main__":
    main()
