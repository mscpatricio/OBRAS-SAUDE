"""Indicadores (M7.7): dossiês por mês, tempo médio por etapa, taxa de deferimento, valor
concedido e receita por linha. Tudo lido do log de eventos, dos casos e das cobranças, e
somado em `Decimal`."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Caso, Cobranca, Evento
from app.dominio.enums import Produto, StatusCaso, StatusCobranca
from app.motor.base import CEM, DOZE, ZERO, somar_meses
from app.servicos.financeiro import valor_pago

S = StatusCaso
DECISOES = (S.DEFERIDO, S.DEFERIDO_PARCIAL, S.INDEFERIDO)
COM_VALOR_CONCEDIDO = (S.DEFERIDO, S.DEFERIDO_PARCIAL, S.ADITIVO_PUBLICADO, S.EXITO_COBRADO)
SEGUNDOS_POR_DIA = Decimal(86400)
DECIMO = Decimal("0.1")


@dataclass(frozen=True)
class TempoDeEtapa:
    etapa: StatusCaso
    media_dias: Decimal
    passagens: int


@dataclass(frozen=True)
class ReceitaDaLinha:
    produto: Produto
    faturado: Decimal
    recebido: Decimal


@dataclass(frozen=True)
class Indicadores:
    dossies_por_mes: list[tuple[date, int]]  # últimos 12 meses, do mais antigo ao atual
    dossies_total: int
    tempos: list[TempoDeEtapa]
    decididos: int
    deferidos: int
    parciais: int
    indeferidos: int
    taxa_deferimento: Decimal | None  # % de deferidos (no todo ou em parte) entre os decididos
    concedido_mensal: Decimal
    concedido_anual: Decimal
    retroativo_concedido: Decimal
    receita: list[ReceitaDaLinha]
    faturado_total: Decimal
    recebido_total: Decimal


def _com_fuso(momento: datetime) -> datetime:
    return momento if momento.tzinfo is not None else momento.replace(tzinfo=UTC)


def calcular(db: Session, hoje: date, fuso: str = "America/Belem") -> Indicadores:
    zona = ZoneInfo(fuso)
    entregas: dict[date, int] = {}
    ultima_decisao: dict[int, StatusCaso] = {}
    entrou_em: dict[int, tuple[StatusCaso, datetime]] = {}
    segundos: dict[StatusCaso, Decimal] = {}
    passagens: dict[StatusCaso, int] = {}
    eventos = db.scalars(
        select(Evento)
        .where(Evento.entidade == "caso", Evento.acao.in_(("CASO_ABERTO", "CASO_STATUS_ALTERADO", "CASO_ENCERRADO_SEM_PROTOCOLO")))
        .order_by(Evento.id)
    )
    for ev in eventos:
        quando, caso_id = _com_fuso(ev.criado_em), ev.entidade_id
        if ev.acao == "CASO_ABERTO":
            entrou_em[caso_id] = (S.RASCUNHO, quando)
            continue
        anterior = entrou_em.get(caso_id)
        if anterior is not None:
            etapa, desde = anterior
            segundos[etapa] = segundos.get(etapa, ZERO) + Decimal((quando - desde).total_seconds())
            passagens[etapa] = passagens.get(etapa, 0) + 1
        if ev.acao == "CASO_ENCERRADO_SEM_PROTOCOLO":
            entrou_em.pop(caso_id, None)
            continue
        para = S(ev.detalhes_json["para"])
        entrou_em[caso_id] = (para, quando)
        if para is S.ENTREGUE:
            mes = quando.astimezone(zona).date().replace(day=1)
            entregas[mes] = entregas.get(mes, 0) + 1
        if para in DECISOES:
            ultima_decisao[caso_id] = para

    mes_atual = hoje.replace(day=1)
    meses = [somar_meses(mes_atual, -n) for n in range(11, -1, -1)]
    tempos = [
        TempoDeEtapa(etapa, (segundos[etapa] / passagens[etapa] / SEGUNDOS_POR_DIA).quantize(DECIMO, rounding=ROUND_HALF_UP), passagens[etapa])
        for etapa in S
        if passagens.get(etapa)
    ]
    decisoes = list(ultima_decisao.values())
    deferidos, parciais, indeferidos = (decisoes.count(d) for d in DECISOES)
    decididos = len(decisoes)
    taxa = ((Decimal(deferidos + parciais) * CEM) / decididos).quantize(DECIMO, rounding=ROUND_HALF_UP) if decididos else None

    concedido = retroativo = ZERO
    for caso in db.scalars(select(Caso).where(Caso.status.in_(COM_VALOR_CONCEDIDO))):
        concedido += caso.valor_concedido_mensal or ZERO
        retroativo += caso.retroativo_concedido or ZERO

    faturado: dict[Produto, Decimal] = {}
    recebido: dict[Produto, Decimal] = {}
    for c in db.scalars(select(Cobranca).where(Cobranca.status != StatusCobranca.CANCELADA)):
        linha = c.caso.produto if c.caso is not None else Produto.P6
        faturado[linha] = faturado.get(linha, ZERO) + c.valor
        recebido[linha] = recebido.get(linha, ZERO) + valor_pago(c)
    receita = [ReceitaDaLinha(p, faturado[p], recebido[p]) for p in Produto if p in faturado]
    return Indicadores(
        dossies_por_mes=[(m, entregas.get(m, 0)) for m in meses],
        dossies_total=sum(entregas.values()),
        tempos=tempos,
        decididos=decididos,
        deferidos=deferidos,
        parciais=parciais,
        indeferidos=indeferidos,
        taxa_deferimento=taxa,
        concedido_mensal=concedido,
        concedido_anual=concedido * DOZE,
        retroativo_concedido=retroativo,
        receita=receita,
        faturado_total=sum(faturado.values(), ZERO),
        recebido_total=sum(recebido.values(), ZERO),
    )
