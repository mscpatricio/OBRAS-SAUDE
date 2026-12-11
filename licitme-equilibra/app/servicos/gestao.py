"""Gestão Contínua (produto P6): vigilância diária da carteira e fechamento mensal.

Rotina diária (`python -m app.cli gestao-diaria`), para cada cliente com gestão vigente:

1. recalcula as datas-limite de protocolo;
2. avisa o analista a 90, 60 e 30 dias da data-limite de cada contrato (uma vez por marco);
3. detecta CCT nova: convenção **conferida** na base curada, do mesmo sindicato laboral do
   contrato, com data-base posterior à que o contrato registra → abre um caso de repactuação
   (P2) em RASCUNHO;
4. detecta índice novo: chegou o aniversário de 12 meses da data-base do reajuste e a base
   curada tem o índice do contrato **conferido** para o mês anterior ao aniversário (ou mais
   recente) → abre um caso de reajuste (P5) em RASCUNHO.

A abertura automática passa pela mesma checagem de conflito de interesse de qualquer caso: se
houver impedimento, o caso não abre e o analista é avisado. Nada é calculado aqui: o caso
nasce vazio, para o analista conduzir.

Rotina mensal (`gestao-mensal`): a mensalidade do mês e o relatório do mês anterior.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, timedelta
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import (
    Alerta,
    Caso,
    Cct,
    Cliente,
    Cobranca,
    Contrato,
    Evento,
    GestaoContinua,
    Indice,
    RelatorioMensal,
    Usuario,
)
from app.dominio.enums import Perfil, Produto, StatusCaso, TipoAlerta
from app.dominio.validadores import chave_orgao
from app.motor import prazos
from app.motor.base import ZERO, somar_meses
from app.radar import alertas
from app.radar.pncp import FontePncp, Sincronizacao, sincronizar_monitorados
from app.servicos import eventos, financeiro
from app.servicos.casos import ConflitoDeInteresse, ErroDeCaso, abrir_caso, recalcular_prazos

PODE_ATIVAR = (Perfil.ADMIN, Perfil.COMERCIAL)
MARCOS_DE_PRAZO = (30, 60, 90)


class ErroDeGestao(ErroDeCaso):
    pass


# ------------------------------------------------------------------ contratação


def gestoes_vigentes(db: Session, dia: date) -> list[GestaoContinua]:
    return [g for g in db.scalars(select(GestaoContinua).order_by(GestaoContinua.id)) if g.vigente_em(dia)]


def gestao_do_cliente(db: Session, cliente_id: int, dia: date) -> GestaoContinua | None:
    """A gestão vigente ou, se ainda não começou, a futura."""
    for g in db.scalars(select(GestaoContinua).where(GestaoContinua.cliente_id == cliente_id).order_by(GestaoContinua.id.desc())):
        if g.fim is None or g.fim >= dia:
            return g
    return None


def ativar(
    db: Session,
    cliente: Cliente,
    *,
    analista: Usuario | None,
    inicio: date,
    valor_mensalidade: Decimal,
    dia_vencimento: int,
    comercial: Usuario | None,
    comissao_comercial_pct: Decimal,
    usuario: Usuario,
    hoje: date,
    ip: str | None = None,
) -> GestaoContinua:
    if usuario.perfil not in PODE_ATIVAR:
        raise ErroDeGestao("Só o admin ou o comercial contratam a Gestão Contínua.")
    if gestao_do_cliente(db, cliente.id, min(inicio, hoje)) is not None:
        raise ErroDeGestao("O cliente já tem Gestão Contínua contratada.")
    if analista is None or analista.perfil is not Perfil.ANALISTA or not analista.ativo:
        raise ErroDeGestao("Escolha o analista responsável (ativo).")
    if valor_mensalidade <= ZERO:
        raise ErroDeGestao("Informe o valor da mensalidade.")
    if not (1 <= dia_vencimento <= 28):
        raise ErroDeGestao("O dia de vencimento deve ficar entre 1 e 28.")
    if not (ZERO <= comissao_comercial_pct <= 100):
        raise ErroDeGestao("A comissão do comercial deve ficar entre 0 e 100%.")
    if comercial is not None and (comercial.perfil is not Perfil.COMERCIAL or not comercial.ativo):
        raise ErroDeGestao("Quem recebe a comissão deve ser um usuário ativo de perfil comercial.")
    gestao = GestaoContinua(
        cliente_id=cliente.id,
        analista_id=analista.id,
        inicio=inicio,
        valor_mensalidade=valor_mensalidade,
        dia_vencimento=dia_vencimento,
        comercial_id=comercial.id if comercial else None,
        comissao_comercial_pct=comissao_comercial_pct,
    )
    db.add(gestao)
    db.flush()
    eventos.registrar(
        db, "GESTAO_CONTINUA_ATIVADA", usuario=usuario, entidade="cliente", entidade_id=cliente.id,
        detalhes={"gestao_id": gestao.id, "inicio": inicio.isoformat(), "mensalidade": format(valor_mensalidade, "f"), "analista_id": analista.id},
        ip=ip,
    )  # fmt: skip
    db.commit()
    return gestao


def encerrar(db: Session, gestao: GestaoContinua, fim: date, usuario: Usuario, ip: str | None = None) -> None:
    if usuario.perfil not in PODE_ATIVAR:
        raise ErroDeGestao("Só o admin ou o comercial encerram a Gestão Contínua.")
    if gestao.fim is not None:
        raise ErroDeGestao("Esta gestão já tem data de encerramento.")
    if fim < gestao.inicio:
        raise ErroDeGestao("O encerramento não pode ser anterior ao início.")
    gestao.fim = fim
    eventos.registrar(
        db, "GESTAO_CONTINUA_ENCERRADA", usuario=usuario, entidade="cliente", entidade_id=gestao.cliente_id,
        detalhes={"gestao_id": gestao.id, "fim": fim.isoformat()}, ip=ip,
    )  # fmt: skip
    db.commit()


# ------------------------------------------------------------------ rotina diária


@dataclass
class ResumoDiario:
    sincronizacoes: list[Sincronizacao] = field(default_factory=list)
    alertas: list[Alerta] = field(default_factory=list)
    casos_abertos: list[Caso] = field(default_factory=list)
    clientes: int = 0


def marco_do_prazo(dias: int) -> int | None:
    """30, 60 ou 90: em qual faixa de alerta a data-limite está. Vencido ou longe: nenhuma."""
    if dias < 0:
        return None
    return next((m for m in MARCOS_DE_PRAZO if dias <= m), None)


def _rotulo(c: Contrato) -> str:
    return f"contrato {c.numero} — {c.orgao.nome} ({c.cliente.razao_social})"


def _caso_em_andamento(db: Session, contrato: Contrato, produto: Produto) -> Caso | None:
    casos = db.scalars(select(Caso).where(Caso.contrato_id == contrato.id, Caso.produto == produto).order_by(Caso.id.desc()))
    return next((c for c in casos if not c.status.final), None)


def cct_nova_para(db: Session, contrato: Contrato) -> Cct | None:
    """A CCT conferida mais recente do sindicato do contrato, se for posterior à data-base
    que o contrato registra e couber na vigência."""
    if not contrato.sindicato_laboral:
        return None
    referencia = contrato.data_base_cct or contrato.data_orcamento or contrato.data_assinatura or contrato.inicio_vigencia
    sindicato = chave_orgao(contrato.sindicato_laboral)
    candidatas = [
        c
        for c in db.scalars(select(Cct).where(Cct.conferido_em.is_not(None)).order_by(Cct.data_base.desc(), Cct.id.desc()))
        if chave_orgao(c.sindicato_laboral) == sindicato and referencia < c.data_base <= contrato.fim_vigencia
    ]
    return candidatas[0] if candidatas else None


def aniversario_do_reajuste(contrato: Contrato, hoje: date, a_partir_de: date) -> date | None:
    """O último aniversário de 12 meses da data-base do reajuste que já chegou — desde que
    tenha ocorrido na vigência do contrato e depois do início da gestão."""
    base = contrato.data_orcamento or contrato.data_assinatura
    if contrato.indice_reajuste is None or base is None:
        return None
    ultimo = None
    for anos in range(1, 60):
        aniversario = somar_meses(base, 12 * anos)
        if aniversario > hoje:
            break
        ultimo = aniversario
    if ultimo is None or ultimo < max(contrato.inicio_vigencia, a_partir_de):
        return None
    return ultimo


def indice_do_aniversario(db: Session, contrato: Contrato, aniversario: date) -> Indice | None:
    """Índice conferido do mês anterior ao aniversário, ou o mais recente depois dele."""
    minima = somar_meses(aniversario.replace(day=1), -1)
    return db.scalar(
        select(Indice)
        .where(Indice.nome == contrato.indice_reajuste, Indice.conferido_em.is_not(None), Indice.competencia >= minima)
        .order_by(Indice.competencia.desc())
        .limit(1)
    )


def _abrir_automatico(
    db: Session, gestao: GestaoContinua, contrato: Contrato, produto: Produto, hoje: date, resumo: ResumoDiario,
    canais: Sequence[alertas.Canal], *, chave: str, tipo: TipoAlerta, motivo: str,
) -> None:  # fmt: skip
    """Abre o caso em RASCUNHO e avisa o analista; ou só avisa, se já houver caso em andamento
    ou se a abertura for barrada (conflito de interesse, analista inativo)."""
    if db.scalar(select(Alerta.id).where(Alerta.chave == chave)):
        return
    comum = dict(destinatario=gestao.analista, cliente=contrato.cliente, contrato=contrato, canais=canais)
    existente = _caso_em_andamento(db, contrato, produto)
    if existente is not None:
        alerta = alertas.emitir(
            db, chave=chave, tipo=tipo, assunto=f"{motivo}: {_rotulo(contrato)}",
            mensagem=f"{motivo}. Já existe o caso nº {existente.id} ({produto.rotulo}) em andamento para este contrato: nenhum caso novo foi aberto.",
            caso=existente, **comum,
        )  # fmt: skip
    else:
        try:
            caso = abrir_caso(
                db, cliente=contrato.cliente, contrato=contrato, produto=produto, analista=gestao.analista,
                usuario=None, hoje=hoje,
            )  # fmt: skip
        except ConflitoDeInteresse as conflito:
            alerta = alertas.emitir(
                db, chave=chave, tipo=TipoAlerta.CASO_NAO_ABERTO, assunto=f"Caso não aberto por conflito de interesse: {_rotulo(contrato)}",
                mensagem=f"{motivo}. O caso de {produto.rotulo} não foi aberto: {conflito}", **comum,
            )  # fmt: skip
        except ErroDeCaso as erro:
            db.rollback()
            alerta = alertas.emitir(
                db, chave=chave, tipo=TipoAlerta.CASO_NAO_ABERTO, assunto=f"Caso não aberto: {_rotulo(contrato)}",
                mensagem=f"{motivo}. O caso de {produto.rotulo} não foi aberto: {erro}", **comum,
            )  # fmt: skip
        else:
            resumo.casos_abertos.append(caso)
            eventos.registrar(
                db, "CASO_ABERTO_PELA_GESTAO", entidade="caso", entidade_id=caso.id, detalhes={"motivo": motivo, "gestao_id": gestao.id}
            )
            alerta = alertas.emitir(
                db, chave=chave, tipo=tipo, assunto=f"{motivo}: {_rotulo(contrato)}",
                mensagem=f"{motivo}. O caso nº {caso.id} ({produto.rotulo}) foi aberto em rascunho para você conduzir.",
                caso=caso, **comum,
            )  # fmt: skip
    if alerta is not None:
        resumo.alertas.append(alerta)
    db.commit()


def vigiar_cliente(db: Session, gestao: GestaoContinua, hoje: date, resumo: ResumoDiario, canais: Sequence[alertas.Canal] = ()) -> None:
    cliente = gestao.cliente
    recalcular_prazos(db, cliente, hoje)
    db.commit()
    for contrato in [c for c in cliente.contratos if c.fim_vigencia >= hoje]:
        limite, _origem = prazos.data_limite_protocolo(contrato.fim_vigencia, contrato.data_prevista_prorrogacao)
        dias = (limite - hoje).days
        marco = marco_do_prazo(dias)
        if marco is not None:
            alerta = alertas.emitir(
                db, chave=f"prazo:{contrato.id}:{limite.isoformat()}:{marco}", tipo=TipoAlerta.PRAZO,
                assunto=f"Faltam {dias} dia(s) para a data-limite: {_rotulo(contrato)}",
                mensagem=(
                    f"A data-limite de protocolo do {_rotulo(contrato)} é {limite:%d/%m/%Y}: faltam {dias} dia(s). "
                    "O pedido de reequilíbrio deve ser protocolado durante a vigência e antes da prorrogação."
                ),
                destinatario=gestao.analista, cliente=cliente, contrato=contrato, canais=canais,
            )  # fmt: skip
            if alerta is not None:
                resumo.alertas.append(alerta)
            db.commit()
        cct = cct_nova_para(db, contrato)
        if cct is not None:
            _abrir_automatico(
                db, gestao, contrato, Produto.P2, hoje, resumo, canais, chave=f"cct:{contrato.id}:{cct.id}", tipo=TipoAlerta.CCT_NOVA,
                motivo=f"CCT nova cadastrada para {cct.sindicato_laboral}, data-base {cct.data_base:%d/%m/%Y}",
            )  # fmt: skip
        aniversario = aniversario_do_reajuste(contrato, hoje, gestao.inicio)
        if aniversario is not None:
            indice = indice_do_aniversario(db, contrato, aniversario)
            if indice is not None:
                _abrir_automatico(
                    db, gestao, contrato, Produto.P5, hoje, resumo, canais,
                    chave=f"indice:{contrato.id}:{aniversario.isoformat()}", tipo=TipoAlerta.INDICE_NOVO,
                    motivo=(
                        f"Reajuste anual de {aniversario:%d/%m/%Y}: {indice.nome.value} de {indice.competencia:%m/%Y} publicado e conferido"
                    ),
                )  # fmt: skip


def rotina_diaria(
    db: Session, hoje: date, *, fonte: FontePncp | None = None, canais: Sequence[alertas.Canal] = (), dias_iniciais: int = 365
) -> ResumoDiario:
    resumo = ResumoDiario()
    if fonte is not None:
        resumo.sincronizacoes = sincronizar_monitorados(db, fonte, hoje, dias_iniciais)
    for gestao in gestoes_vigentes(db, hoje):
        resumo.clientes += 1
        vigiar_cliente(db, gestao, hoje, resumo, canais)
    return resumo


# ------------------------------------------------------------------ relatório mensal


def _mes_anterior(dia: date) -> date:
    return (dia.replace(day=1) - timedelta(days=1)).replace(day=1)


def _data_local(momento, fuso: ZoneInfo) -> date:
    if momento.tzinfo is None:  # o SQLite devolve sem fuso; o valor gravado é UTC
        momento = momento.replace(tzinfo=UTC)
    return momento.astimezone(fuso).date()


def dados_do_relatorio(db: Session, cliente: Cliente, competencia: date, hoje: date, fuso: str = "America/Belem") -> dict[str, Any]:
    """A fotografia da carteira para o relatório do mês `competencia`."""
    competencia = financeiro.primeiro_dia(competencia)
    fim_do_mes = financeiro.ultimo_dia(competencia)
    zona = ZoneInfo(fuso)
    contratos = []
    for c in cliente.contratos:
        if c.fim_vigencia < competencia:
            continue
        limite, _origem = prazos.data_limite_protocolo(c.fim_vigencia, c.data_prevista_prorrogacao)
        contratos.append(
            {
                "orgao": c.orgao.nome, "numero": c.numero, "objeto": c.objeto,
                "inicio_vigencia": c.inicio_vigencia.isoformat(), "fim_vigencia": c.fim_vigencia.isoformat(),
                "data_limite": limite.isoformat(), "dias_restantes": (limite - hoje).days,
                "nivel": prazos.nivel_alerta(limite, hoje).value,
                "valor_mensal": format(c.valor_mensal, "f") if c.valor_mensal is not None else None,
            }
        )  # fmt: skip
    ids = [caso.id for caso in cliente.casos]
    movimentos: dict[int, list[dict[str, str]]] = {}
    if ids:
        for ev in db.scalars(
            select(Evento).where(Evento.entidade == "caso", Evento.acao == "CASO_STATUS_ALTERADO", Evento.entidade_id.in_(ids)).order_by(Evento.id)
        ):
            dia = _data_local(ev.criado_em, zona)
            if competencia <= dia <= fim_do_mes:
                de, para = StatusCaso(ev.detalhes_json["de"]), StatusCaso(ev.detalhes_json["para"])
                movimentos.setdefault(ev.entidade_id, []).append({"data": dia.isoformat(), "de": de.rotulo, "para": para.rotulo})
    casos = []
    concedido = ZERO
    for caso in sorted(cliente.casos, key=lambda x: x.id):
        if caso.data_aditivo is not None and caso.valor_concedido_mensal is not None:
            concedido += caso.valor_concedido_mensal
        if caso.status.final and caso.id not in movimentos:
            continue
        casos.append(
            {
                "id": caso.id, "produto": caso.produto.rotulo,
                "contrato": f"{caso.contrato.orgao.nome} · {caso.contrato.numero}" if caso.contrato else "Carteira",
                "status": caso.status.rotulo,
                # o prazo só interessa enquanto o pedido não foi protocolado
                "data_limite": caso.data_limite_protocolo.isoformat() if caso.data_limite_protocolo and caso.protocolado_em is None else None,
                "valor_pedido_mensal": format(caso.valor_pedido_mensal, "f") if caso.valor_pedido_mensal is not None else None,
                "valor_concedido_mensal": format(caso.valor_concedido_mensal, "f") if caso.valor_concedido_mensal is not None else None,
                "movimentos": movimentos.get(caso.id, []),
            }
        )  # fmt: skip
    avisos = [
        {"data": _data_local(a.criado_em, zona).isoformat(), "tipo": a.tipo.rotulo, "assunto": a.assunto}
        for a in db.scalars(select(Alerta).where(Alerta.cliente_id == cliente.id).order_by(Alerta.id))
        if competencia <= _data_local(a.criado_em, zona) <= fim_do_mes
    ]
    return {
        "cliente": {"razao_social": cliente.razao_social, "cnpj": cliente.cnpj},
        "competencia": competencia.isoformat(),
        "gerado_em": hoje.isoformat(),
        "contratos": contratos,
        "casos": casos,
        "alertas": avisos,
        "resumo": {
            "contratos_vigentes": len(contratos),
            "casos_em_andamento": sum(1 for caso in cliente.casos if not caso.status.final),
            "prazos_ate_90_dias": sum(1 for c in contratos if 0 <= c["dias_restantes"] <= 90),
            "concedido_mensal_acumulado": format(concedido, "f"),
        },
    }


def gerar_relatorio(
    db: Session, cliente: Cliente, competencia: date, hoje: date, *, usuario: Usuario | None = None, fuso: str = "America/Belem"
) -> RelatorioMensal:
    """Gera (uma vez) o relatório do mês. Um relatório já gerado não é refeito: ele é o que
    foi apresentado ao cliente."""
    competencia = financeiro.primeiro_dia(competencia)
    if competencia > financeiro.primeiro_dia(hoje):
        raise ErroDeGestao("Não se gera relatório de mês futuro.")
    existente = db.scalar(select(RelatorioMensal).where(RelatorioMensal.cliente_id == cliente.id, RelatorioMensal.competencia == competencia))
    if existente is not None:
        return existente
    relatorio = RelatorioMensal(
        cliente_id=cliente.id,
        competencia=competencia,
        dados_json=dados_do_relatorio(db, cliente, competencia, hoje, fuso),
        gerado_por_id=usuario.id if usuario else None,
    )
    db.add(relatorio)
    db.flush()
    eventos.registrar(
        db, "RELATORIO_MENSAL_GERADO", usuario=usuario, entidade="cliente", entidade_id=cliente.id,
        detalhes={"relatorio_id": relatorio.id, "competencia": competencia.isoformat()},
    )  # fmt: skip
    db.commit()
    return relatorio


@dataclass
class ResumoMensal:
    mensalidades: list[Cobranca] = field(default_factory=list)
    relatorios: list[RelatorioMensal] = field(default_factory=list)


def rotina_mensal(db: Session, hoje: date, fuso: str = "America/Belem") -> ResumoMensal:
    """Para cada gestão: a mensalidade do mês corrente e o relatório do mês anterior. Pode
    rodar mais de uma vez no mês: nada é gerado em dobro."""
    resumo = ResumoMensal()
    corrente, anterior = financeiro.primeiro_dia(hoje), _mes_anterior(hoje)
    for gestao in db.scalars(select(GestaoContinua).order_by(GestaoContinua.id)):
        cobranca = financeiro.gerar_mensalidade(db, gestao, corrente)
        if cobranca is not None:
            resumo.mensalidades.append(cobranca)
        db.commit()
        vigente_no_anterior = gestao.inicio <= financeiro.ultimo_dia(anterior) and (gestao.fim is None or gestao.fim >= anterior)
        ja_existe = db.scalar(
            select(RelatorioMensal.id).where(RelatorioMensal.cliente_id == gestao.cliente_id, RelatorioMensal.competencia == anterior)
        )
        if vigente_no_anterior and not ja_existe:
            resumo.relatorios.append(gerar_relatorio(db, gestao.cliente, anterior, hoje, fuso=fuso))
    return resumo
