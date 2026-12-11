"""Regra 2.7 — Prazos.

O pedido de reequilíbrio deve ser protocolado durante a vigência e antes da prorrogação
(Lei 14.133/2021, art. 131, parágrafo único). Por isso:

    data-limite de protocolo = véspera do fim da vigência
                               ou véspera da assinatura prevista da prorrogação,
                               o que vier antes.

Alertas a 90, 60 e 30 dias da data-limite.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum

# Prazo de decisão do órgão para pedidos tributários, contado do protocolo
# (LC 214/2025, art. 376, § 1º). Parâmetro: o valor oficial é o da base curada conferida.
DIAS_DECISAO_TRIBUTARIA = 90


class OrigemPrazo(StrEnum):
    """De qual dado do contrato a data-limite foi derivada (rastreabilidade)."""

    FIM_VIGENCIA = "fim_vigencia"
    PRORROGACAO_PREVISTA = "data_prevista_prorrogacao"


class NivelAlerta(StrEnum):
    VENCIDO = "vencido"
    VERMELHO = "vermelho"  # até 30 dias
    LARANJA = "laranja"  # até 60 dias
    AMARELO = "amarelo"  # até 90 dias
    VERDE = "verde"


@dataclass(frozen=True)
class PrazoProtocolo:
    data_limite: date
    origem: OrigemPrazo
    dias_restantes: int
    nivel: NivelAlerta


def data_limite_protocolo(
    fim_vigencia: date, data_prevista_prorrogacao: date | None = None
) -> tuple[date, OrigemPrazo]:
    """Véspera do fim da vigência ou da prorrogação prevista, o que vier antes."""
    um_dia = timedelta(days=1)
    if data_prevista_prorrogacao is not None and data_prevista_prorrogacao < fim_vigencia:
        return data_prevista_prorrogacao - um_dia, OrigemPrazo.PRORROGACAO_PREVISTA
    return fim_vigencia - um_dia, OrigemPrazo.FIM_VIGENCIA


def nivel_alerta(data_limite: date, hoje: date) -> NivelAlerta:
    """Classifica a urgência. No próprio dia da data-limite ainda dá para protocolar."""
    dias = (data_limite - hoje).days
    if dias < 0:
        return NivelAlerta.VENCIDO
    if dias <= 30:
        return NivelAlerta.VERMELHO
    if dias <= 60:
        return NivelAlerta.LARANJA
    if dias <= 90:
        return NivelAlerta.AMARELO
    return NivelAlerta.VERDE


def prazo_protocolo(
    fim_vigencia: date, hoje: date, data_prevista_prorrogacao: date | None = None
) -> PrazoProtocolo:
    limite, origem = data_limite_protocolo(fim_vigencia, data_prevista_prorrogacao)
    return PrazoProtocolo(
        data_limite=limite,
        origem=origem,
        dias_restantes=(limite - hoje).days,
        nivel=nivel_alerta(limite, hoje),
    )


def prazo_decisao_tributaria(data_protocolo: date, dias: int = DIAS_DECISAO_TRIBUTARIA) -> date:
    """Último dia do prazo de decisão do órgão: exclui o dia do protocolo e inclui o do vencimento."""
    return data_protocolo + timedelta(days=dias)
