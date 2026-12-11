"""Regra 2.6 — Desconto do que já foi pago (revisão por fato extraordinário).

A revisão pede só o que ainda não foi coberto. Da variação de custo apurada, desconta-se a
parcela que reajustes ou repactuações já concedidos cobriram, medida sobre a mesma base:

    variação apurada = custo atual − custo original
    já concedido     = custo original × (fator acumulado das concessões − 1)
                       + concessões informadas em valor
    excedente        = variação apurada − já concedido
    pedido mensal    = máx(0, excedente)

Concessões em percentual se acumulam por multiplicação (um reajuste de 4% seguido de outro de
3% cobre 7,12%), porque cada uma incidiu sobre o valor já corrigido pela anterior.

O desconto aparece em linha própria da memória de cálculo (`DESCONTO`).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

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
)


@dataclass(frozen=True)
class Concessao:
    """Reajuste ou repactuação já concedido sobre os mesmos itens: em percentual ou em valor
    mensal (exatamente um dos dois)."""

    descricao: str
    percentual: Valor | None = None
    valor: Valor | None = None

    def __post_init__(self) -> None:
        if not self.descricao:
            raise ErroDeCalculo("Concessão sem descrição.")
        if (self.percentual is None) == (self.valor is None):
            raise ErroDeCalculo(
                f"Concessão “{self.descricao}”: informe o percentual ou o valor, e só um deles."
            )
        informado = self.percentual if self.percentual is not None else self.valor
        assert informado is not None
        if informado.valor < ZERO:
            raise ErroDeCalculo(f"Concessão “{self.descricao}” não pode ser negativa.")


@dataclass(frozen=True)
class ResultadoRevisao:
    custo_original: Decimal
    custo_atual: Decimal
    variacao_apurada: Decimal
    variacao_percentual: Decimal
    desconto: Decimal  # o que já foi concedido
    percentual_concedido: Decimal
    excedente: Decimal  # pode ser negativo: concessões cobriram mais que a variação
    pedido_mensal: Decimal
    pedido_anual: Decimal
    data_do_fato: date
    data_provavel_aditivo: date
    meses_retroativos: Decimal
    retroativo: Decimal
    alertas: tuple[str, ...]
    memoria: tuple[LinhaMemoria, ...]


@com_contexto_do_motor
def calcular_revisao(
    *,
    custo_original: Valor,
    custo_atual: Valor,
    concessoes: Sequence[Concessao],
    data_do_fato: Data,
    data_provavel_aditivo: Data,
) -> ResultadoRevisao:
    """`custo_original` e `custo_atual` são o custo mensal dos itens atingidos pelo fato
    extraordinário, antes e depois dele. As concessões devem se referir a esses mesmos itens."""
    if custo_original.valor <= ZERO:
        raise ErroDeCalculo("O custo original deve ser maior que zero.")
    if custo_atual.valor <= custo_original.valor:
        raise ErroDeCalculo(
            "O custo atual não é maior que o original: não há variação a rever em favor do cliente."
        )

    memoria = Memoria()
    alertas: list[str] = []
    cod_original = memoria.entrada(
        "CUSTO_ORIGINAL", "Custo mensal original dos itens atingidos", custo_original, Unidade.REAIS
    )
    cod_atual = memoria.entrada(
        "CUSTO_ATUAL", "Custo mensal atual dos itens atingidos", custo_atual, Unidade.REAIS
    )
    variacao = custo_atual.valor - custo_original.valor
    cod_variacao = memoria.calculo(
        "VARIACAO_APURADA",
        "Variação de custo apurada",
        variacao,
        Unidade.REAIS,
        f"{cod_atual} − {cod_original}",
        cod_atual,
        cod_original,
    )
    variacao_percentual = variacao / custo_original.valor * CEM

    fator = Decimal(1)
    em_valor = ZERO
    cods_percentuais: list[str] = []
    cods_valores: list[str] = []
    for numero, concessao in enumerate(concessoes, start=1):
        if concessao.percentual is not None:
            cods_percentuais.append(
                memoria.entrada(
                    f"CONCESSAO/{numero}", concessao.descricao, concessao.percentual, Unidade.PERCENTUAL
                )
            )
            fator *= 1 + concessao.percentual.valor / CEM
        else:
            assert concessao.valor is not None
            cods_valores.append(
                memoria.entrada(f"CONCESSAO/{numero}", concessao.descricao, concessao.valor, Unidade.REAIS)
            )
            em_valor += concessao.valor.valor
    percentual_concedido = (fator - 1) * CEM
    cod_percentual = memoria.calculo(
        "CONCEDIDO_PERCENTUAL",
        "Percentual acumulado já concedido",
        percentual_concedido,
        Unidade.PERCENTUAL,
        "acumulação de " + ", ".join(cods_percentuais) if cods_percentuais else "nenhuma concessão em percentual",
        *cods_percentuais,
    )
    desconto = custo_original.valor * (fator - 1) + em_valor
    memoria.calculo(
        "DESCONTO",
        "Desconto: parcela da variação já coberta por reajuste ou repactuação concedidos",
        desconto,
        Unidade.REAIS,
        " + ".join([f"{cod_original} × {cod_percentual}", *cods_valores]),
        cod_original,
        cod_percentual,
        *cods_valores,
    )
    excedente = variacao - desconto
    cod_excedente = memoria.calculo(
        "EXCEDENTE",
        "Variação ainda não coberta",
        excedente,
        Unidade.REAIS,
        f"{cod_variacao} − DESCONTO",
        cod_variacao,
        "DESCONTO",
    )
    pedido_mensal = arredondar(max(excedente, ZERO))
    cod_pedido = memoria.calculo(
        "PEDIDO_MENSAL",
        "Valor mensal a pedir na revisão",
        pedido_mensal,
        Unidade.REAIS,
        f"máx(0, {cod_excedente})",
        cod_excedente,
    )
    pedido_anual = pedido_mensal * DOZE
    memoria.calculo(
        "PEDIDO_ANUAL",
        "Valor anual a pedir na revisão",
        pedido_anual,
        Unidade.REAIS,
        f"{cod_pedido} × 12",
        cod_pedido,
    )
    if excedente <= ZERO:
        alertas.append(
            "O que já foi concedido cobre toda a variação apurada: não há excedente a pedir."
        )

    meses, retroativo = registrar_retroativo(
        memoria,
        acrescimo_mensal=cod_pedido,
        inicio=data_do_fato,
        fim=data_provavel_aditivo,
        descricao_inicio="Data do fato extraordinário (início do desequilíbrio)",
    )

    return ResultadoRevisao(
        custo_original=custo_original.valor,
        custo_atual=custo_atual.valor,
        variacao_apurada=variacao,
        variacao_percentual=variacao_percentual,
        desconto=arredondar(desconto),
        percentual_concedido=percentual_concedido,
        excedente=arredondar(excedente),
        pedido_mensal=pedido_mensal,
        pedido_anual=pedido_anual,
        data_do_fato=data_do_fato.valor,
        data_provavel_aditivo=data_provavel_aditivo.valor,
        meses_retroativos=meses,
        retroativo=retroativo,
        alertas=tuple(alertas),
        memoria=memoria.linhas,
    )
