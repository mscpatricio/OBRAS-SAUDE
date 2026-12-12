"""Prontidão: o que falta para o sistema produzir o primeiro dossiê de verdade.

Três situações por item:

- `ok`       está pronto;
- `atencao`  funciona, mas falta algo para parte dos produtos ou é só uma recomendação;
- `falha`    impede a produção (o comando `verificar` sai com código 1).

`itens_locais` não sai do servidor: banco, chaves, fila, PDF, OCR, base curada e equipe —
é o que a tela `/prontidao` mostra. As conferências que falam com serviços de fora
(`verificar_ia`, `verificar_pncp`, `verificar_smtp`) só rodam pelo comando
`python -m app.cli verificar`, quando pedidas, porque gastam (IA) ou demoram (PNCP).

Nada aqui preenche a base curada nem "conserta" configuração: só relata.
"""

from __future__ import annotations

import os
import shutil
import smtplib
import subprocess
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from pydantic import BaseModel
from sqlalchemy import func, inspect, select, text
from sqlalchemy.orm import Session

from app.base_curada import normas as base_normas
from app.config import Config
from app.db.models import AliquotaTributaria, Cct, Evento, FaixaJornada, Indice, Norma, ParametroLegal, Usuario
from app.dominio.enums import ParametroLegal as Chave
from app.dominio.enums import Perfil
from app.servicos.cofre import Cofre, ErroDeCofre

OK, ATENCAO, FALHA = "ok", "atencao", "falha"

SERVIDOR, BASE, PRODUTOS, EQUIPE, ROTINAS, EXTERNOS = (
    "Servidor", "Base curada", "Produtos", "Equipe", "Rotinas agendadas", "Serviços externos",
)  # fmt: skip

# Evento que o CLI grava ao fim de cada rotina agendada; (rotina, tolerância em dias)
ACAO_DA_ROTINA = "ROTINA_EXECUTADA"
ROTINAS_ESPERADAS = (("lgpd-excluir", 2), ("gestao-diaria", 2), ("gestao-mensal", 35))

PARAMETROS_DO_6X1 = (Chave.PROMULGACAO_JORNADA, Chave.CARENCIA_TERCEIRIZADOS_MESES, Chave.LIMITE_HORAS_EXTRAS_SEMANA)


@dataclass(frozen=True)
class Item:
    grupo: str
    nome: str
    situacao: str
    detalhe: str
    onde: str | None = None  # endereço da tela em que se resolve


def _plural(n: int, um: str, varios: str) -> str:
    return f"1 {um}" if n == 1 else f"{n} {varios}"


def _mes(dia: date) -> str:
    return f"{dia:%m/%Y}"


# ------------------------------------------------------------------ servidor


def _versao_das_migracoes() -> str | None:
    from alembic.config import Config as ConfigAlembic
    from alembic.script import ScriptDirectory

    raiz = Path(__file__).resolve().parents[2]
    alembic = ConfigAlembic(str(raiz / "alembic.ini"))
    alembic.set_main_option("script_location", str(raiz / "app" / "db" / "migrations"))
    return ScriptDirectory.from_config(alembic).get_current_head()


def _banco(db: Session, config: Config) -> list[Item]:
    try:
        db.execute(text("SELECT 1"))
    except Exception as erro:  # banco fora do ar, credencial errada...
        return [Item(SERVIDOR, "Banco de dados", FALHA, f"Não foi possível consultar o banco: {type(erro).__name__}.")]
    dialeto = db.get_bind().dialect.name
    itens = []
    if dialeto == "postgresql":
        itens.append(Item(SERVIDOR, "Banco de dados", OK, "PostgreSQL respondendo."))
    elif config.producao:
        itens.append(Item(SERVIDOR, "Banco de dados", FALHA, f"Em produção o banco deve ser o PostgreSQL; está em uso o {dialeto}."))
    else:
        itens.append(Item(SERVIDOR, "Banco de dados", ATENCAO, f"Banco de desenvolvimento ({dialeto}). Em produção use o PostgreSQL 16."))

    esperada = _versao_das_migracoes()
    if not inspect(db.get_bind()).has_table("alembic_version"):
        situacao = FALHA if config.producao else ATENCAO
        itens.append(Item(SERVIDOR, "Migrações", situacao, "O banco não foi criado pelas migrações. Rode: alembic upgrade head"))
    else:
        atual = db.execute(text("SELECT version_num FROM alembic_version")).scalar()
        if atual == esperada:
            itens.append(Item(SERVIDOR, "Migrações", OK, f"Banco na versão mais recente ({esperada})."))
        else:
            itens.append(Item(SERVIDOR, "Migrações", FALHA, f"Banco na versão {atual}; o sistema espera {esperada}. Rode: alembic upgrade head"))
    itens.extend(_api_do_supabase(db))
    return itens


def _api_do_supabase(db: Session) -> list[Item]:
    """No Supabase, as tabelas não podem ficar ao alcance da API de dados dele (LGPD)."""
    from app.db import blindagem

    try:
        expostas = blindagem.tabelas_expostas(db)
    except Exception as erro:  # sem permissão para consultar o catálogo, por exemplo
        db.rollback()
        return [Item(SERVIDOR, "API de dados do Supabase", ATENCAO, f"Não foi possível conferir a exposição das tabelas: {type(erro).__name__}.")]
    if expostas is None:
        return []
    if expostas:
        return [
            Item(
                SERVIDOR,
                "API de dados do Supabase",
                FALHA,
                f"{_plural(len(expostas), 'tabela está', 'tabelas estão')} ao alcance da API pública do Supabase "
                f"({', '.join(expostas[:4])}{'…' if len(expostas) > 4 else ''}). Reinicie o serviço ou rode: python -m app.cli blindar-banco",
            )
        ]
    return [Item(SERVIDOR, "API de dados do Supabase", OK, "Tabelas fechadas para a API pública do Supabase (RLS ligado, sem permissão para os papéis da API).")]


def _chaves(config: Config) -> list[Item]:
    itens = []
    try:
        cofre = Cofre.da_config(config)
        if cofre.decifrar(cofre.cifrar(b"prontidao")) != b"prontidao":
            raise ErroDeCofre("A cifra não devolveu o conteúdo original.")
        itens.append(Item(SERVIDOR, "Cifra dos documentos (FERNET_KEY)", OK, "Chave válida: cifrou e decifrou um conteúdo de teste."))
    except (ErroDeCofre, RuntimeError, ValueError) as erro:
        itens.append(Item(SERVIDOR, "Cifra dos documentos (FERNET_KEY)", FALHA, f"{erro} Sem a chave nenhum documento pode ser enviado."))
    if config.secret_key:
        itens.append(Item(SERVIDOR, "Sessão (SECRET_KEY)", OK, "Chave do cookie de sessão configurada."))
    elif config.producao:
        itens.append(Item(SERVIDOR, "Sessão (SECRET_KEY)", FALHA, "SECRET_KEY é obrigatória em produção."))
    else:
        itens.append(Item(SERVIDOR, "Sessão (SECRET_KEY)", ATENCAO, "Sem SECRET_KEY: as sessões caem a cada reinício do servidor."))
    return itens


def _fila(config: Config) -> Item:
    nome = "Fila de processamento"
    if config.fila_modo.lower() != "rq":
        situacao = ATENCAO
        detalhe = "FILA_MODO=local: os documentos são processados no próprio servidor web."
        if config.producao:
            detalhe += " Em produção use FILA_MODO=rq, com o Redis e o worker."
        return Item(SERVIDOR, nome, situacao, detalhe)
    try:
        from redis import Redis
        from rq import Worker

        from app.ingestao.fila import NOME_DA_FILA

        conexao = Redis.from_url(config.redis_url, socket_connect_timeout=5, socket_timeout=5)
        conexao.ping()
        ativos = [w for w in Worker.all(connection=conexao) if NOME_DA_FILA in w.queue_names()]
    except Exception as erro:  # Redis fora do ar, URL errada...
        return Item(SERVIDOR, nome, FALHA, f"O Redis não respondeu ({type(erro).__name__}). Confira REDIS_URL e o serviço.")
    if not ativos:
        return Item(SERVIDOR, nome, FALHA, f"Redis respondendo, mas nenhum worker ativo. Inicie: rq worker {NOME_DA_FILA} --url $REDIS_URL")
    return Item(SERVIDOR, nome, OK, f"Redis respondendo, {_plural(len(ativos), 'worker ativo', 'workers ativos')}.")


def _ia(config: Config) -> Item:
    nome = "IA (Anthropic)"
    try:
        simulada = config.ia_simulada()
    except RuntimeError as erro:
        return Item(SERVIDOR, nome, FALHA, str(erro))
    if simulada:
        return Item(
            SERVIDOR, nome, ATENCAO,
            "IA simulada: respostas fixas de demonstração, sem valor para um caso real. Configure ANTHROPIC_API_KEY.",
        )  # fmt: skip
    if not config.anthropic_api_key and not os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        return Item(SERVIDOR, nome, FALHA, "IA_MODO=anthropic, mas ANTHROPIC_API_KEY está vazia: nenhum documento será lido nem texto redigido.")
    return Item(SERVIDOR, nome, OK, "Chave da API configurada. Para testar de verdade: python -m app.cli verificar --ia")


def _pncp(config: Config) -> Item:
    nome = "Radar (PNCP)"
    try:
        gravado = config.pncp_gravado()
    except RuntimeError as erro:
        return Item(SERVIDOR, nome, FALHA, str(erro))
    if gravado:
        return Item(SERVIDOR, nome, ATENCAO, "PNCP_MODO=gravado: o radar lê contratos fictícios de teste, não os publicados.")
    return Item(SERVIDOR, nome, OK, "Consulta a API pública do PNCP. Para testar: python -m app.cli verificar --pncp")


def _pdf() -> Item:
    nome = "Geração de PDF (WeasyPrint)"
    try:
        from weasyprint import HTML

        pdf = HTML(string="<p>Prontidão</p>").write_pdf()
    except Exception as erro:  # biblioteca do sistema ausente (Pango, HarfBuzz)
        return Item(SERVIDOR, nome, FALHA, f"O WeasyPrint não gerou o PDF de teste ({type(erro).__name__}). Instale Pango, HarfBuzz e as fontes DejaVu.")
    if not pdf or not pdf.startswith(b"%PDF"):
        return Item(SERVIDOR, nome, FALHA, "O WeasyPrint devolveu um arquivo que não é PDF.")
    return Item(SERVIDOR, nome, OK, "PDF de teste gerado.")


def _ocr() -> Item:
    nome = "OCR (Tesseract)"
    if shutil.which("tesseract") is None:
        return Item(SERVIDOR, nome, FALHA, "Tesseract não instalado: documentos digitalizados não serão lidos. Instale tesseract-ocr e tesseract-ocr-por.")
    try:
        saida = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError) as erro:
        return Item(SERVIDOR, nome, FALHA, f"O Tesseract não respondeu ({type(erro).__name__}).")
    idiomas = set((saida.stdout + saida.stderr).split())
    if "por" not in idiomas:
        return Item(SERVIDOR, nome, FALHA, "Tesseract instalado, mas sem o idioma português. Instale tesseract-ocr-por.")
    return Item(SERVIDOR, nome, OK, "Tesseract instalado, com o idioma português.")


def _alertas(config: Config) -> Item:
    nome = "Canais de alerta"
    canais = []
    if config.smtp_host and config.smtp_remetente:
        canais.append("e-mail")
    if config.whatsapp_url:
        canais.append("WhatsApp")
    if not canais:
        return Item(SERVIDOR, nome, ATENCAO, "Sem SMTP e sem WhatsApp: os alertas de prazo ficam só no painel.")
    return Item(SERVIDOR, nome, OK, f"Configurado: {' e '.join(canais)}. Para testar o e-mail: python -m app.cli verificar --smtp")


# ------------------------------------------------------------------ base curada


def _normas(db: Session, hoje: date) -> Item:
    todas = db.scalars(select(Norma)).all()
    utilizaveis = [n for n in todas if n.utilizavel_em(hoje)]
    aguardando = [n for n in todas if n.conferido_em is None]
    faltam = base_normas.sugestoes_pendentes(db)
    partes = [f"{_plural(len(utilizaveis), 'norma conferida e em vigor', 'normas conferidas e em vigor')}"]
    if aguardando:
        partes.append(f"{_plural(len(aguardando), 'aguardando conferência', 'aguardando conferência')}")
    if faltam:
        partes.append(f"{_plural(len(faltam), 'da lista do roteiro ainda não cadastrada', 'da lista do roteiro ainda não cadastradas')}")
    detalhe = "; ".join(partes) + "."
    if not utilizaveis:
        return Item(BASE, "Normas", FALHA, detalhe + " Sem norma conferida o redator não escreve nenhum texto.", "/normas")
    return Item(BASE, "Normas", ATENCAO if (aguardando or faltam) else OK, detalhe, "/normas")


def _indices_por_nome(db: Session) -> dict:
    por_nome: dict = defaultdict(lambda: {"conferidos": [], "aguardando": 0})
    for indice in db.scalars(select(Indice)):
        if indice.conferido_em is None:
            por_nome[indice.nome]["aguardando"] += 1
        else:
            por_nome[indice.nome]["conferidos"].append(indice.competencia)
    return por_nome


def _indices(db: Session, hoje: date) -> Item:
    por_nome = _indices_por_nome(db)
    com_conferidos = {nome: sorted(d["conferidos"]) for nome, d in por_nome.items() if d["conferidos"]}
    aguardando = sum(d["aguardando"] for d in por_nome.values())
    if not com_conferidos:
        detalhe = "Nenhum número-índice conferido."
        if aguardando:
            detalhe += f" {_plural(aguardando, 'cadastrado aguarda', 'cadastrados aguardam')} conferência."
        return Item(BASE, "Índices", ATENCAO, detalhe + " O Reajuste Expresso (P5) depende deles.", "/indices")
    partes, atrasado = [], False
    for nome, meses in sorted(com_conferidos.items(), key=lambda par: par[0].value):
        partes.append(f"{nome.value} até {_mes(meses[-1])} ({_plural(len(meses), 'mês', 'meses')})")
        atrasado = atrasado or (hoje - meses[-1]) > timedelta(days=100)
    detalhe = "Conferidos: " + "; ".join(partes) + "."
    if aguardando:
        detalhe += f" {_plural(aguardando, 'número aguarda', 'números aguardam')} conferência."
    if atrasado:
        detalhe += " Há série parada há mais de três meses."
    return Item(BASE, "Índices", ATENCAO if (aguardando or atrasado) else OK, detalhe, "/indices")


def _ccts(db: Session, hoje: date) -> Item:
    todas = db.scalars(select(Cct)).all()
    vigentes = [c for c in todas if c.conferido_em is not None and c.vigencia_inicio <= hoje <= c.vigencia_fim]
    aguardando = sum(1 for c in todas if c.conferido_em is None)
    detalhe = f"{_plural(len(vigentes), 'CCT conferida e vigente', 'CCTs conferidas e vigentes')}"
    if aguardando:
        detalhe += f"; {_plural(aguardando, 'aguardando conferência', 'aguardando conferência')}"
    detalhe += ". A Gestão Contínua usa o cadastro para avisar de CCT nova."
    return Item(BASE, "Convenções coletivas", OK if vigentes and not aguardando else ATENCAO, detalhe, "/ccts")


def _aliquotas(db: Session) -> tuple[Item, bool]:
    conferidas = db.scalars(select(AliquotaTributaria).where(AliquotaTributaria.conferido_em.is_not(None))).all()
    aguardando = db.scalar(select(func.count()).select_from(AliquotaTributaria).where(AliquotaTributaria.conferido_em.is_(None))) or 0
    anos = sorted({a.ano for a in conferidas})
    if not anos:
        detalhe = "Nenhuma alíquota conferida."
    else:
        detalhe = f"Alíquotas conferidas para {', '.join(str(a) for a in anos)}."
    if aguardando:
        detalhe += f" {_plural(aguardando, 'aguarda', 'aguardam')} conferência."
    situacao = OK if anos and not aguardando else ATENCAO
    return Item(BASE, "Alíquotas da reforma tributária", situacao, detalhe, "/aliquotas"), bool(anos)


def _jornada(db: Session) -> tuple[Item, bool]:
    faixas = db.scalars(select(FaixaJornada)).all()
    faixas_ok = [f for f in faixas if f.conferido_em is not None]
    salvos = {p.chave: p for p in db.scalars(select(ParametroLegal))}
    faltam = [c.rotulo for c in PARAMETROS_DO_6X1 if c not in salvos or salvos[c].conferido_em is None]
    partes = [f"{_plural(len(faixas_ok), 'faixa de jornada conferida', 'faixas de jornada conferidas')}"]
    if len(faixas) > len(faixas_ok):
        partes.append(f"{_plural(len(faixas) - len(faixas_ok), 'faixa aguardando conferência', 'faixas aguardando conferência')}")
    detalhe = "; ".join(partes) + "."
    if faltam:
        detalhe += " Parâmetros sem valor conferido: " + "; ".join(faltam) + "."
    pronto = bool(faixas_ok) and not faltam
    return Item(BASE, "Jornada (fim da escala 6x1)", OK if pronto and len(faixas) == len(faixas_ok) else ATENCAO, detalhe, "/jornada"), pronto


def _produtos(db: Session, hoje: date, tem_norma: bool, tem_aliquota: bool, jornada_pronta: bool) -> list[Item]:
    def item(nome: str, faltas: list[str], onde: str | None = None) -> Item:
        if not tem_norma:
            faltas = ["normas conferidas", *faltas]
        if faltas:
            return Item(PRODUTOS, nome, ATENCAO, "Ainda não pode ser produzido. Falta: " + "; ".join(faltas) + ".", onde if tem_norma else "/normas")
        return Item(PRODUTOS, nome, OK, "A base curada tem o mínimo para produzir. A conferência de cada caso continua com o analista.")

    por_nome = _indices_por_nome(db)
    # P5 pede dois números do mesmo índice com doze meses entre eles
    tem_par = any(
        any(date(m.year - 1, m.month, 1) in set(d["conferidos"]) for m in d["conferidos"]) for d in por_nome.values()
    )
    prazo = db.scalar(select(ParametroLegal).where(ParametroLegal.chave == Chave.PRAZO_DECISAO_TRIBUTARIA_DIAS))
    faltas_p4 = [] if tem_aliquota else ["alíquotas conferidas do ano do pedido"]
    itens = [
        item("P2 · Repactuação", []),
        item("P3 · Impacto do fim da escala 6x1", [] if jornada_pronta else ["faixas de jornada e parâmetros legais conferidos"], "/jornada"),
        item("P4 · Reequilíbrio tributário", faltas_p4, "/aliquotas"),
        item("P5 · Reajuste Expresso", [] if tem_par else ["dois números conferidos do mesmo índice, com doze meses entre eles"], "/indices"),
    ]
    if tem_aliquota and (prazo is None or prazo.conferido_em is None):
        itens.append(
            Item(PRODUTOS, "P4 · prazo de decisão do órgão", ATENCAO,
                 "Sem o prazo de decisão conferido, o acompanhamento do pedido tributário não calcula a data-limite da resposta.", "/jornada")
        )  # fmt: skip
    return itens


# ------------------------------------------------------------------ equipe e rotinas


def _equipe(db: Session) -> list[Item]:
    ativos = db.scalars(select(Usuario).where(Usuario.ativo)).all()
    admins = [u for u in ativos if u.perfil is Perfil.ADMIN]
    aprovadores = [u for u in ativos if u.perfil in (Perfil.ADMIN, Perfil.ANALISTA) and (u.registro_profissional or "").strip()]
    itens = []
    if admins:
        itens.append(Item(EQUIPE, "Administrador", OK, f"{_plural(len(admins), 'administrador ativo', 'administradores ativos')}.", "/usuarios"))
    else:
        itens.append(Item(EQUIPE, "Administrador", FALHA, 'Nenhum administrador ativo. Crie: python -m app.cli criar-usuario --perfil admin ...', "/usuarios"))
    if aprovadores:
        itens.append(
            Item(EQUIPE, "Quem aprova o dossiê", OK,
                 f"{_plural(len(aprovadores), 'pessoa ativa', 'pessoas ativas')} com registro profissional (CRC/Corecon).", "/usuarios")
        )  # fmt: skip
    else:
        itens.append(
            Item(EQUIPE, "Quem aprova o dossiê", FALHA,
                 "Ninguém ativo com registro profissional (CRC/Corecon): nenhum dossiê pode ser aprovado nem entregue.", "/usuarios")
        )  # fmt: skip
    return itens


def ultimas_rotinas(db: Session, fuso: ZoneInfo) -> dict[str, datetime]:
    """Quando cada rotina agendada terminou pela última vez, no fuso do sistema."""
    ultimas: dict[str, datetime] = {}
    for evento in db.scalars(select(Evento).where(Evento.acao == ACAO_DA_ROTINA).order_by(Evento.criado_em)):
        rotina = (evento.detalhes_json or {}).get("rotina")
        if rotina:
            quando = evento.criado_em
            if quando.tzinfo is None:  # o SQLite devolve a data sem fuso; o sistema grava em UTC
                quando = quando.replace(tzinfo=UTC)
            ultimas[rotina] = quando.astimezone(fuso)
    return ultimas


def _rotinas(db: Session, hoje: date, producao: bool, fuso: ZoneInfo) -> list[Item]:
    ultimas = {rotina: quando.date() for rotina, quando in ultimas_rotinas(db, fuso).items()}
    itens = []
    for rotina, tolerancia in ROTINAS_ESPERADAS:
        ultima = ultimas.get(rotina)
        comando = f"python -m app.cli {rotina}"
        if ultima is None:
            situacao = ATENCAO
            detalhe = f"Nunca rodou neste banco. Agende no servidor: {comando}"
            if rotina == "lgpd-excluir":
                detalhe += " (exclusão dos documentos 12 meses após o encerramento do caso — LGPD)."
        elif (hoje - ultima).days > tolerancia:
            situacao = FALHA if (rotina == "lgpd-excluir" and producao) else ATENCAO
            detalhe = f"Última execução em {ultima:%d/%m/%Y}. Confira o agendamento: {comando}"
        else:
            situacao, detalhe = OK, f"Última execução em {ultima:%d/%m/%Y}."
        itens.append(Item(ROTINAS, rotina, situacao, detalhe))
    return itens


def registrar_rotina(db: Session, rotina: str) -> None:
    """Marca no log (somente inserção) que a rotina agendada terminou. Quem chama faz o commit."""
    from app.servicos import eventos

    eventos.registrar(db, ACAO_DA_ROTINA, entidade="rotina", detalhes={"rotina": rotina})


# ------------------------------------------------------------------ conjunto local


def itens_locais(db: Session, config: Config) -> list[Item]:
    hoje = config.hoje()
    itens = _banco(db, config)
    if itens[0].situacao == FALHA and itens[0].nome == "Banco de dados" and "consultar" in itens[0].detalhe:
        return itens  # sem banco não há mais o que conferir
    itens += _chaves(config)
    itens += [_fila(config), _ia(config), _pncp(config), _pdf(), _ocr(), _alertas(config)]
    normas = _normas(db, hoje)
    aliquotas, tem_aliquota = _aliquotas(db)
    jornada, jornada_pronta = _jornada(db)
    itens += [normas, _indices(db, hoje), _ccts(db, hoje), aliquotas, jornada]
    itens += _produtos(db, hoje, normas.situacao != FALHA, tem_aliquota, jornada_pronta)
    itens += _equipe(db)
    itens += _rotinas(db, hoje, config.producao, ZoneInfo(config.fuso_horario))
    return itens


def resumo(itens: list[Item]) -> dict[str, int]:
    return {s: sum(1 for i in itens if i.situacao == s) for s in (OK, ATENCAO, FALHA)}


def por_grupo(itens: list[Item]) -> list[tuple[str, list[Item]]]:
    grupos: dict[str, list[Item]] = {}
    for item in itens:
        grupos.setdefault(item.grupo, []).append(item)
    return list(grupos.items())


# ------------------------------------------------------------------ serviços externos (só pelo comando)


class _Eco(BaseModel):
    """Formato mínimo pedido à IA no teste de conexão."""

    resposta: str


def verificar_ia(config: Config, cliente=None) -> list[Item]:
    """Uma chamada mínima por modelo configurado, pelo mesmo caminho que a produção usa
    (saída estruturada). Gasta poucos tokens; não envia dado de cliente."""
    from app.ia.cliente import ErroIA, criar_cliente

    try:
        simulada = config.ia_simulada()
    except RuntimeError as erro:
        return [Item(EXTERNOS, "IA (Anthropic)", FALHA, str(erro))]
    if simulada and cliente is None:
        return [Item(EXTERNOS, "IA (Anthropic)", FALHA, "A IA está em modo simulado: não há chamada real para testar. Configure ANTHROPIC_API_KEY.")]
    cliente = cliente or criar_cliente(config)
    usos: dict[str, list[str]] = {}
    for uso, modelo in (
        ("classificação", config.ia_modelo_classificacao),
        ("extração", config.ia_modelo_extracao),
        ("redação", config.ia_modelo_redacao),
        ("auditoria", config.ia_modelo_auditoria),
    ):
        usos.setdefault(modelo, []).append(uso)
    itens = []
    for modelo, lista in usos.items():
        nome = f"IA · {modelo} ({', '.join(lista)})"
        try:
            texto = cliente.gerar_json(
                modelo=modelo,
                sistema="Teste de conexão. Responda só com o JSON pedido.",
                mensagem='Devolva o campo "resposta" com a palavra: pronto',
                formato=_Eco,
                referencia="prontidao",
                esforco="low",
                max_tokens=2000,
            )
            _Eco.model_validate_json(texto)
        except ErroIA as erro:
            itens.append(Item(EXTERNOS, nome, FALHA, str(erro)))
        except ValueError:
            itens.append(Item(EXTERNOS, nome, FALHA, "A API respondeu, mas fora do formato pedido."))
        else:
            itens.append(Item(EXTERNOS, nome, OK, "A API respondeu no formato pedido."))
    return itens


def verificar_pncp(config: Config, hoje: date, fonte=None) -> Item:
    """Uma consulta leve e real: a primeira página de contratos de um órgão em dez dias."""
    from app.radar import pncp

    nome = "PNCP (consulta real)"
    try:
        if config.pncp_gravado() and fonte is None:
            return Item(EXTERNOS, nome, FALHA, "PNCP_MODO=gravado: não há consulta real para testar.")
    except RuntimeError as erro:
        return Item(EXTERNOS, nome, FALHA, str(erro))
    propria = fonte is None
    fonte = fonte or pncp.criar_fonte(config)
    try:
        # CNPJ público de um órgão federal, usado só como alvo da consulta de teste
        resposta = fonte.pagina(pncp.POR_PUBLICACAO, "00394460000141", hoje - timedelta(days=10), hoje, 1)
    except pncp.ErroPncp as erro:
        return Item(EXTERNOS, nome, FALHA, f"O PNCP não respondeu como esperado: {erro}")
    finally:
        if propria:
            fonte.fechar()
    quantos = len((resposta or {}).get("data") or [])
    return Item(EXTERNOS, nome, OK, f"O PNCP respondeu ({_plural(quantos, 'contrato', 'contratos')} na página de teste).")


def verificar_smtp(config: Config, fabrica_smtp=smtplib.SMTP) -> Item:
    """Conecta, negocia TLS e autentica. Não envia mensagem."""
    nome = "E-mail (SMTP)"
    if not (config.smtp_host and config.smtp_remetente):
        return Item(EXTERNOS, nome, FALHA, "SMTP_HOST e SMTP_REMETENTE não estão configurados.")
    try:
        with fabrica_smtp(config.smtp_host, config.smtp_porta, timeout=20) as servidor:
            servidor.ehlo()
            if config.smtp_tls:
                servidor.starttls()
                servidor.ehlo()
            if config.smtp_usuario:
                servidor.login(config.smtp_usuario, config.smtp_senha)
            servidor.noop()
    except smtplib.SMTPAuthenticationError:
        return Item(EXTERNOS, nome, FALHA, "O servidor de e-mail recusou o usuário ou a senha (SMTP_USUARIO, SMTP_SENHA).")
    except (smtplib.SMTPException, OSError) as erro:
        return Item(EXTERNOS, nome, FALHA, f"Não foi possível falar com o servidor de e-mail ({type(erro).__name__}).")
    return Item(EXTERNOS, nome, OK, "Conectou e autenticou. Nenhuma mensagem foi enviada.")
