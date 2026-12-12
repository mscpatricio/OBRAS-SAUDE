"""Comandos de manutenção.

    python -m app.cli criar-usuario --nome "Ana" --email ana@licitme.com.br --perfil admin
    python -m app.cli redefinir-senha --email ana@licitme.com.br
    python -m app.cli lgpd-excluir        # rotina diária: agende no cron
    python -m app.cli radar-sincronizar   # baixa do PNCP os contratos dos órgãos monitorados
    python -m app.cli gestao-diaria       # radar + prazos, CCT nova e índice novo (Gestão Contínua)
    python -m app.cli gestao-mensal       # mensalidade do mês e relatório do mês anterior
    python -m app.cli agendador           # roda as três rotinas acima nas horas certas (dispensa o cron)
    python -m app.cli importar-indices --email ana@licitme.com.br --ibge IPCA --meses 24
    python -m app.cli importar-indices --email ana@licitme.com.br --csv igpm.csv
    python -m app.cli verificar           # prontidão: o que falta para o primeiro dossiê real
    python -m app.cli verificar --tudo    # idem, mais os testes reais da IA, do PNCP e do SMTP

A senha é pedida no terminal (ou lida da variável EQUILIBRA_SENHA, para automação).

`lgpd-excluir` apaga o arquivo bruto e o texto lido dos documentos de casos encerrados há
mais de 12 meses (regra inegociável 7).

Exemplo de agendamento (cron do servidor):
    0 3 * * * cd /opt/licitme-equilibra && .venv/bin/python -m app.cli lgpd-excluir
    0 6 * * * cd /opt/licitme-equilibra && .venv/bin/python -m app.cli gestao-diaria
    0 7 1 * * cd /opt/licitme-equilibra && .venv/bin/python -m app.cli gestao-mensal

`importar-indices` só poupa a digitação: os números entram como "aguardando conferência",
em nome de quem importou, e só são usados depois de conferidos na tela de índices.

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


def _importar_indices(args, fabrica, config) -> None:
    from pathlib import Path

    from app.base_curada import importacao
    from app.dominio.enums import NomeIndice
    from app.servicos.casos import ErroDeCaso

    with fabrica() as db:
        usuario = db.scalar(select(Usuario).where(Usuario.email == args.email.strip().lower(), Usuario.ativo))
        if usuario is None:
            sys.exit("Usuário não encontrado ou inativo.")
        try:
            if args.csv:
                caminho = Path(args.csv)
                if not caminho.is_file():
                    sys.exit(f"Arquivo não encontrado: {caminho}")
                pontos = importacao.ler_csv(caminho.read_bytes())
            else:
                pontos = importacao.buscar_no_ibge(NomeIndice(args.ibge), args.meses, config.hoje())
            resultado = importacao.importar(db, pontos, usuario)
        except ErroDeCaso as erro:
            sys.exit(str(erro))
    print(f"Índices: {resultado.resumo()}")
    if resultado.divergentes:
        print("Valor diferente do cadastrado (confira na fonte e corrija à mão): " + importacao.texto_das_divergencias(resultado, limite=200))
    print("Nenhum número importado é usado antes de ser conferido na tela de índices.")


def _marcar_rotina(db, rotina: str) -> None:
    """Registra no log que a rotina terminou: a prontidão mostra a última execução."""
    from app.servicos import prontidao

    prontidao.registrar_rotina(db, rotina)
    db.commit()


ROTULO_DA_SITUACAO = {"ok": "[  OK   ]", "atencao": "[ATENÇÃO]", "falha": "[ FALHA ]"}


def _verificar(args, fabrica, config) -> None:
    """Imprime a prontidão e sai com código 1 se houver falha."""
    from app.servicos import prontidao

    with fabrica() as db:
        itens = prontidao.itens_locais(db, config)
    if args.ia or args.tudo:
        itens += prontidao.verificar_ia(config)
    if args.pncp or args.tudo:
        itens.append(prontidao.verificar_pncp(config, config.hoje()))
    if args.smtp or args.tudo:
        itens.append(prontidao.verificar_smtp(config))
    for grupo, do_grupo in prontidao.por_grupo(itens):
        print(f"\n{grupo}")
        for item in do_grupo:
            print(f"  {ROTULO_DA_SITUACAO[item.situacao]} {item.nome}: {item.detalhe}")
    r = prontidao.resumo(itens)
    print(f"\nResumo: {r['ok']} ok, {r['atencao']} com atenção, {r['falha']} com falha.")
    if r["falha"]:
        sys.exit(1)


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
    sub.add_parser("admin-inicial", help="cria o administrador de ADMIN_EMAIL/ADMIN_SENHA se ainda não houver usuário")
    sub.add_parser("blindar-banco", help="no Supabase, fecha as tabelas para a API de dados (pode rodar sempre)")
    sub.add_parser("lgpd-excluir")
    sub.add_parser("radar-sincronizar")
    sub.add_parser("gestao-diaria")
    sub.add_parser("gestao-mensal")
    sub.add_parser("agendador", help="fica rodando e executa as rotinas diárias e mensais nas horas certas")
    importar = sub.add_parser("importar-indices", help="carrega uma série de índices como 'aguardando conferência'")
    importar.add_argument("--email", required=True, help="quem importa (admin ou analista)")
    origem = importar.add_mutually_exclusive_group(required=True)
    origem.add_argument("--ibge", choices=["IPCA", "INPC"], help="busca o número-índice no IBGE/SIDRA")
    origem.add_argument("--csv", help="arquivo com as colunas indice;competencia;numero;fonte")
    importar.add_argument("--meses", type=int, default=24, help="quantos meses buscar no IBGE (padrão: 24)")
    verificar = sub.add_parser("verificar", help="prontidão do servidor, da base curada e da equipe")
    verificar.add_argument("--ia", action="store_true", help="faz uma chamada real e mínima a cada modelo de IA configurado")
    verificar.add_argument("--pncp", action="store_true", help="faz uma consulta real e leve ao PNCP")
    verificar.add_argument("--smtp", action="store_true", help="conecta e autentica no servidor de e-mail, sem enviar mensagem")
    verificar.add_argument("--tudo", action="store_true", help="--ia, --pncp e --smtp")
    args = parser.parse_args(argv)

    config = obter_config()
    fabrica = criar_fabrica(criar_motor(config.database_url))
    if args.comando == "verificar":
        _verificar(args, fabrica, config)
        return
    if args.comando == "agendador":
        from app import agendador

        agendador.rodar_para_sempre(fabrica, config)
        return
    if args.comando == "importar-indices":
        _importar_indices(args, fabrica, config)
        return
    if args.comando == "admin-inicial":
        from app.servicos.auth import criar_admin_inicial

        with fabrica() as db:
            print(criar_admin_inicial(db, config.admin_nome, config.admin_email, config.admin_senha))
        return
    if args.comando == "blindar-banco":
        from app.db import blindagem

        with fabrica() as db:
            print(blindagem.blindar(db))
        return
    if args.comando == "lgpd-excluir":
        from app.servicos.lgpd import excluir_brutos_vencidos

        with fabrica() as db:
            total = excluir_brutos_vencidos(db, config.hoje())
            _marcar_rotina(db, args.comando)
        print(f"Documentos brutos excluídos: {total}")
        return
    if args.comando in ("radar-sincronizar", "gestao-diaria", "gestao-mensal"):
        with fabrica() as db:
            _rotina(args.comando, db, config)
            if args.comando != "radar-sincronizar":
                _marcar_rotina(db, args.comando)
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
