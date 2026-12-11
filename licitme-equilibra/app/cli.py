"""Comandos de manutenção.

    python -m app.cli criar-usuario --nome "Ana" --email ana@licitme.com.br --perfil admin
    python -m app.cli redefinir-senha --email ana@licitme.com.br
    python -m app.cli lgpd-excluir        # rotina diária: agende no cron
    python -m app.cli radar-sincronizar   # baixa do PNCP os contratos dos órgãos monitorados
    python -m app.cli gestao-diaria       # radar + prazos, CCT nova e índice novo (Gestão Contínua)
    python -m app.cli gestao-mensal       # mensalidade do mês e relatório do mês anterior

A senha é pedida no terminal (ou lida da variável EQUILIBRA_SENHA, para automação).

`lgpd-excluir` apaga o arquivo bruto e o texto lido dos documentos de casos encerrados há
mais de 12 meses (regra inegociável 7).

Exemplo de agendamento (cron do servidor):
    0 3 * * * cd /opt/licitme-equilibra && .venv/bin/python -m app.cli lgpd-excluir
    0 6 * * * cd /opt/licitme-equilibra && .venv/bin/python -m app.cli gestao-diaria
    0 7 1 * * cd /opt/licitme-equilibra && .venv/bin/python -m app.cli gestao-mensal

As rotinas da gestão podem rodar mais de uma vez: nenhum alerta, caso, mensalidade ou
relatório sai em dobro. A primeira sincronização de um órgão busca 12 meses de contratos e
pode levar vários minutos (o PNCP responde devagar).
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


def _imprimir_radar(sincronizacoes) -> None:
    if not sincronizacoes:
        print("Radar: nenhum órgão monitorado.")
    for r in sincronizacoes:
        if r.erro:
            print(f"Radar: {r.orgao}: FALHOU, nada gravado. {r.erro}")
        else:
            print(f"Radar: {r.orgao}: {r.novos} novo(s), {r.atualizados} atualizado(s), {r.ignorados} ignorado(s).")


def _rotina(comando: str, db, config) -> None:
    """Rotinas agendadas do radar e da Gestão Contínua."""
    from app.radar import alertas, pncp
    from app.servicos import gestao

    hoje = config.hoje()
    if comando == "gestao-mensal":
        resumo = gestao.rotina_mensal(db, hoje, config.fuso_horario)
        print(f"Mensalidades geradas: {len(resumo.mensalidades)}. Relatórios gerados: {len(resumo.relatorios)}.")
        return
    fonte = pncp.criar_fonte(config)
    try:
        if comando == "radar-sincronizar":
            _imprimir_radar(pncp.sincronizar_monitorados(db, fonte, hoje, config.pncp_dias_iniciais))
            return
        r = gestao.rotina_diaria(db, hoje, fonte=fonte, canais=alertas.canais_da_config(config), dias_iniciais=config.pncp_dias_iniciais)
    finally:
        fonte.fechar()
    _imprimir_radar(r.sincronizacoes)
    print(f"Gestão Contínua: {r.clientes} cliente(s) vigiado(s), {len(r.alertas)} alerta(s), {len(r.casos_abertos)} caso(s) aberto(s) em rascunho.")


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
    sub.add_parser("radar-sincronizar")
    sub.add_parser("gestao-diaria")
    sub.add_parser("gestao-mensal")
    args = parser.parse_args(argv)

    config = obter_config()
    fabrica = criar_fabrica(criar_motor(config.database_url))
    if args.comando == "lgpd-excluir":
        from app.servicos.lgpd import excluir_brutos_vencidos

        with fabrica() as db:
            total = excluir_brutos_vencidos(db, config.hoje())
        print(f"Documentos brutos excluídos: {total}")
        return
    if args.comando in ("radar-sincronizar", "gestao-diaria", "gestao-mensal"):
        with fabrica() as db:
            _rotina(args.comando, db, config)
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
