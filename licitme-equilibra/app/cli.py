"""Comandos de manutenção.

    python -m app.cli criar-usuario --nome "Ana" --email ana@licitme.com.br --perfil admin
    python -m app.cli redefinir-senha --email ana@licitme.com.br
    python -m app.cli lgpd-excluir        # rotina diária: agende no cron

A senha é pedida no terminal (ou lida da variável EQUILIBRA_SENHA, para automação).

`lgpd-excluir` apaga o arquivo bruto e o texto lido dos documentos de casos encerrados há
mais de 12 meses (regra inegociável 7). Exemplo de agendamento, todo dia às 3h:
    0 3 * * * cd /opt/licitme-equilibra && .venv/bin/python -m app.cli lgpd-excluir
"""

from __future__ import annotations

import argparse
import getpass
import os
import sys

from sqlalchemy import select

from app.config import obter_config
from app.db.models import Usuario
from app.db.session import criar_fabrica, criar_motor
from app.dominio.enums import Perfil
from app.servicos import eventos
from app.servicos.auth import SENHA_MINIMA, gerar_hash


def _ler_senha() -> str:
    senha = os.environ.get("EQUILIBRA_SENHA")
    if senha is None:
        senha = getpass.getpass("Senha: ")
        if senha != getpass.getpass("Repita a senha: "):
            sys.exit("As senhas não conferem.")
    if len(senha) < SENHA_MINIMA:
        sys.exit(f"A senha precisa de pelo menos {SENHA_MINIMA} caracteres.")
    return senha


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="comando", required=True)
    criar = sub.add_parser("criar-usuario")
    criar.add_argument("--nome", required=True)
    criar.add_argument("--email", required=True)
    criar.add_argument("--perfil", required=True, choices=[p.value for p in Perfil])
    criar.add_argument("--registro", help="CRC/Corecon (obrigatório para analista)")
    redefinir = sub.add_parser("redefinir-senha")
    redefinir.add_argument("--email", required=True)
    sub.add_parser("lgpd-excluir")
    args = parser.parse_args(argv)

    config = obter_config()
    fabrica = criar_fabrica(criar_motor(config.database_url))
    if args.comando == "lgpd-excluir":
        from app.servicos.lgpd import excluir_brutos_vencidos

        with fabrica() as db:
            total = excluir_brutos_vencidos(db, config.hoje())
        print(f"Documentos brutos excluídos: {total}")
        return
    with fabrica() as db:
        existente = db.scalar(select(Usuario).where(Usuario.email == args.email.strip().lower()))
        if args.comando == "criar-usuario":
            if existente:
                sys.exit("Já existe um usuário com este e-mail.")
            if args.perfil == Perfil.ANALISTA.value and not args.registro:
                sys.exit("Analista precisa de --registro (CRC/Corecon).")
            usuario = Usuario(
                nome=args.nome,
                email=args.email,
                perfil=Perfil(args.perfil),
                registro_profissional=args.registro,
                senha_hash=gerar_hash(_ler_senha()),
            )
            db.add(usuario)
            db.flush()
            eventos.registrar(db, "USUARIO_CRIADO", entidade="usuario", entidade_id=usuario.id, detalhes={"via": "cli"})
            db.commit()
            print(f"Usuário criado: {usuario.email} ({usuario.perfil.value})")
        else:
            if not existente:
                sys.exit("Usuário não encontrado.")
            existente.senha_hash = gerar_hash(_ler_senha())
            eventos.registrar(db, "SENHA_REDEFINIDA", entidade="usuario", entidade_id=existente.id, detalhes={"via": "cli"})
            db.commit()
            print(f"Senha redefinida: {existente.email}")


if __name__ == "__main__":
    main()
