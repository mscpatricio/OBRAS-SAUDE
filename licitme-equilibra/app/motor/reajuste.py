"""Regra 2.5 — Reajuste por índice.

    valor novo = valor atual × (índice final ÷ índice inicial)

A data-base é a do orçamento estimado ou a que o contrato fixar. Os números-índice vêm da base
curada (tabela `indices`), cada um com fonte e data de conferência.

Anualidade: os efeitos do reajuste só começam 12 meses depois da data-base. Se a data de início
dos efeitos informada for anterior, o cálculo sai com alerta.

    retroativo = acréscimo mensal × meses do início dos efeitos até a data provável do
                 apostilamento (meses completos + dias ÷ 30)
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.dominio.enums import NomeIndice
from app.motor.base import (
    CEM,
    DOZE,
    ZERO,
    Data,
    ErroDeCalculo,
    com_contexto_do_motor,
    LinhaMemoria,
    Memoria,
    Unidade,
    Valor,
    arredondar,
    registrar_retroativo,
    somar_meses,
)

MESES_DE_ANUALIDADE = 12


@dataclass(frozen=True)
class PontoIndice:
    """Número-índice de uma competência (primeiro dia do mês de referência)."""

    nome: NomeIndice
    competencia: date
    numero: Valor

    def __post_init__(self) -> None:
        if self.numero.valor <= ZERO:
            raise ErroDeCalculo(f"Número-índice de {self.nome} deve ser maior que zero.")
        if self.competencia.day != 1:
            raise ErroDeCalculo("A competência do índice é o primeiro dia do mês de referência.")


@dataclass(frozen=True)
class ResultadoReajuste:
    indice: NomeIndice
    competencia_inicial: date
    competencia_final: date
    meses_de_variacao: int
    fator: Decimal
    variacao_percentual: Decimal
    valor_atual: Decimal
    valor_novo: Decimal
    acrescimo_mensal: Decimal
    acrescimo_anual: Decimal
    data_base: date
    data_minima_dos_efeitos: date
    anualidade_cumprida: bool
    inicio_dos_efeitos: date
    data_provavel_aditivo: date
    meses_retroativos: Decimal
    retroativo: Decimal
    alertas: tuple[str, ...]
    memoria: tuple[LinhaMemoria, ...]


@com_contexto_do_motor
def calcular_reajuste(
    *,
    valor_atual: Valor,
    indice_inicial: PontoIndice,
    indice_final: PontoIndice,
    data_base: Data,
    inicio_dos_efeitos: Data,
    data_provavel_aditivo: Data,
) -> ResultadoReajuste:
    if valor_atual.valor <= ZERO:
        raise ErroDeCalculo("O valor atual do contrato deve ser maior que zero.")
    if indice_inicial.nome is not indice_final.nome:
        raise ErroDeCalculo(
            f"Índices diferentes: inicial {indice_inicial.nome.value}, "
            f"final {indice_final.nome.value}."
        )
    if indice_final.competencia <= indice_inicial.competencia:
        raise ErroDeCalculo("A competência do índice final deve ser posterior à do inicial.")

    nome = indice_inicial.nome.value
    memoria = Memoria()
    alertas: list[str] = []
    cod_valor = memoria.entrada("VALOR_ATUAL", "Valor mensal vigente", valor_atual, Unidade.REAIS)
    cod_i0 = memoria.entrada(
        "INDICE_INICIAL",
        f"{nome} de {indice_inicial.competencia:%m/%Y}",
        indice_inicial.numero,
        Unidade.INDICE,
    )
    cod_i1 = memoria.entrada(
        "INDICE_FINAL",
        f"{nome} de {indice_final.competencia:%m/%Y}",
        indice_final.numero,
        Unidade.INDICE,
    )
    fator = indice_final.numero.valor / indice_inicial.numero.valor
    cod_fator = memoria.calculo(
        "FATOR", "Fator de reajuste", fator, Unidade.FATOR, f"{cod_i1} ÷ {cod_i0}", cod_i1, cod_i0
    )
    variacao = (fator - 1) * CEM
    memoria.calculo(
        "VARIACAO",
        f"Variação do {nome} no período",
        variacao,
        Unidade.PERCENTUAL,
        f"({cod_fator} − 1) × 100",
        cod_fator,
    )
    valor_novo = arredondar(valor_atual.valor * fator)
    cod_novo = memoria.calculo(
        "VALOR_NOVO",
        "Valor mensal reajustado",
        valor_novo,
        Unidade.REAIS,
        f"{cod_valor} × {cod_fator}",
        cod_valor,
        cod_fator,
    )
    acrescimo_mensal = arredondar(valor_novo - valor_atual.valor)
    cod_mensal = memoria.calculo(
        "ACRESCIMO_MENSAL",
        "Acréscimo mensal do reajuste",
        acrescimo_mensal,
        Unidade.REAIS,
        f"{cod_novo} − {cod_valor}",
        cod_novo,
        cod_valor,
    )
    acrescimo_anual = acrescimo_mensal * DOZE
    memoria.calculo(
        "ACRESCIMO_ANUAL",
        "Acréscimo anual do reajuste",
        acrescimo_anual,
        Unidade.REAIS,
        f"{cod_mensal} × 12",
        cod_mensal,
    )
    if acrescimo_mensal < ZERO:
        alertas.append("O índice caiu no período: o resultado é redução do valor do contrato.")

    meses_de_variacao = (
        (indice_final.competencia.year - indice_inicial.competencia.year) * 12
        + indice_final.competencia.month
        - indice_inicial.competencia.month
    )
    if meses_de_variacao < MESES_DE_ANUALIDADE:
        alertas.append(
            f"A variação do índice cobre {meses_de_variacao} meses, menos que os 12 da anualidade."
        )

    cod_base = memoria.data("DATA_BASE", "Data-base do reajuste", data_base)
    data_minima = somar_meses(data_base.valor, MESES_DE_ANUALIDADE)
    memoria.calculo(
        "ANUALIDADE_DATA_MINIMA",
        "Data a partir da qual o reajuste pode produzir efeitos",
        data_minima,
        Unidade.DATA,
        f"{cod_base} + 12 meses",
        cod_base,
    )
    anualidade_cumprida = inicio_dos_efeitos.valor >= data_minima
    if not anualidade_cumprida:
        alertas.append(
            f"Anualidade não cumprida: os efeitos começariam em "
            f"{inicio_dos_efeitos.valor:%d/%m/%Y}, antes de {data_minima:%d/%m/%Y}."
        )

    meses, retroativo = registrar_retroativo(
        memoria,
        acrescimo_mensal=cod_mensal,
        inicio=inicio_dos_efeitos,
        fim=data_provavel_aditivo,
        descricao_inicio="Início dos efeitos financeiros do reajuste",
    )

    return ResultadoReajuste(
        indice=indice_inicial.nome,
        competencia_inicial=indice_inicial.competencia,
        competencia_final=indice_final.competencia,
        meses_de_variacao=meses_de_variacao,
        fator=fator,
        variacao_percentual=variacao,
        valor_atual=valor_atual.valor,
        valor_novo=valor_novo,
        acrescimo_mensal=acrescimo_mensal,
        acrescimo_anual=acrescimo_anual,
        data_base=data_base.valor,
        data_minima_dos_efeitos=data_minima,
        anualidade_cumprida=anualidade_cumprida,
        inicio_dos_efeitos=inicio_dos_efeitos.valor,
        data_provavel_aditivo=data_provavel_aditivo.valor,
        meses_retroativos=meses,
        retroativo=retroativo,
        alertas=tuple(alertas),
        memoria=memoria.linhas,
    )
