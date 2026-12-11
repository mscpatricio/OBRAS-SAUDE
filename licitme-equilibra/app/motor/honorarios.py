"""Honorários da LICITME (roteiro, M7.5). Mesmas regras do resto do motor: só `Decimal`,
arredondamento na saída, memória com a origem de cada número.

    êxito = percentual × (acréscimo mensal concedido × 12)   ← parcelado
          + percentual × retroativo concedido                ← junto com a 1ª parcela

    comissão = percentual × valor recebido

Percentual, número de parcelas e limite de parcelas são condições comerciais: chegam como
dados (do caso ou da configuração), não estão no código.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import ROUND_DOWN, Decimal

from app.motor.base import (
    CEM,
    CENTAVO,
    DOZE,
    ZERO,
    Data,
    ErroDeCalculo,
    LinhaMemoria,
    Memoria,
    Unidade,
    Valor,
    arredondar,
    com_contexto_do_motor,
    inteiro_positivo,
    somar_meses,
)


@dataclass(frozen=True)
class Parcela:
    numero: int
    vencimento: date
    valor: Decimal


@dataclass(frozen=True)
class ResultadoExito:
    percentual: Decimal
    base_anual: Decimal
    honorario_anual: Decimal
    base_retroativo: Decimal
    honorario_retroativo: Decimal
    total: Decimal
    parcelas: tuple[Parcela, ...]
    memoria: tuple[LinhaMemoria, ...]


def dividir_em_parcelas(total: Decimal, quantidade: int) -> tuple[Decimal, ...]:
    """Parcelas iguais; os centavos que sobram da divisão ficam na primeira. A soma fecha."""
    if quantidade < 1:
        raise ErroDeCalculo("O número de parcelas deve ser pelo menos 1.")
    if total < ZERO:
        raise ErroDeCalculo("Valor a parcelar negativo.")
    total = arredondar(total)
    base = (total / quantidade).quantize(CENTAVO, rounding=ROUND_DOWN)
    primeira = total - base * (quantidade - 1)
    return (primeira, *([base] * (quantidade - 1)))


@com_contexto_do_motor
def calcular_exito(
    *,
    acrescimo_mensal_concedido: Valor,
    percentual: Valor,
    numero_parcelas: Valor,
    maximo_parcelas: Valor,
    primeiro_vencimento: Data,
    retroativo_concedido: Valor | None = None,
) -> ResultadoExito:
    if acrescimo_mensal_concedido.valor <= ZERO:
        raise ErroDeCalculo("O acréscimo mensal concedido deve ser maior que zero para haver êxito.")
    if not (ZERO < percentual.valor <= CEM):
        raise ErroDeCalculo("O percentual de êxito deve ficar entre 0 e 100.")
    if retroativo_concedido is not None and retroativo_concedido.valor < ZERO:
        raise ErroDeCalculo("O retroativo concedido não pode ser negativo.")
    n = inteiro_positivo(numero_parcelas, "Número de parcelas")
    limite = inteiro_positivo(maximo_parcelas, "Limite de parcelas")
    if n > limite:
        raise ErroDeCalculo(f"O êxito pode ser parcelado em até {limite} vezes (pedido: {n}).")

    memoria = Memoria()
    cod_mensal = memoria.entrada("EX_ACRESCIMO_MENSAL", "Acréscimo mensal concedido", acrescimo_mensal_concedido, Unidade.REAIS)
    cod_pct = memoria.entrada("EX_PERCENTUAL", "Percentual de êxito contratado", percentual, Unidade.PERCENTUAL)
    cod_n = memoria.entrada("EX_PARCELAS", "Número de parcelas", numero_parcelas, Unidade.QUANTIDADE)
    memoria.entrada("EX_LIMITE_PARCELAS", "Limite de parcelas", maximo_parcelas, Unidade.QUANTIDADE)
    cod_venc = memoria.data("EX_PRIMEIRO_VENCIMENTO", "Vencimento da primeira parcela", primeiro_vencimento)

    base_anual = acrescimo_mensal_concedido.valor * DOZE
    cod_base = memoria.calculo("EX_BASE_ANUAL", "Acréscimo anual concedido", base_anual, Unidade.REAIS, f"{cod_mensal} × 12", cod_mensal)
    honorario_anual = arredondar(base_anual * percentual.valor / CEM)
    cod_hon = memoria.calculo(
        "EX_HONORARIO_ANUAL", "Êxito sobre o acréscimo anual", honorario_anual, Unidade.REAIS, f"{cod_base} × {cod_pct}", cod_base, cod_pct
    )
    base_retro = retroativo_concedido.valor if retroativo_concedido is not None else ZERO
    honorario_retro = ZERO
    cods_total = [cod_hon]
    if retroativo_concedido is not None and base_retro > ZERO:
        cod_retro = memoria.entrada("EX_RETROATIVO", "Retroativo concedido", retroativo_concedido, Unidade.REAIS)
        honorario_retro = arredondar(base_retro * percentual.valor / CEM)
        cods_total.append(
            memoria.calculo(
                "EX_HONORARIO_RETROATIVO", "Êxito sobre o retroativo", honorario_retro, Unidade.REAIS,
                f"{cod_retro} × {cod_pct}", cod_retro, cod_pct,
            )  # fmt: skip
        )
    total = honorario_anual + honorario_retro
    memoria.calculo("EX_TOTAL", "Êxito total", total, Unidade.REAIS, " + ".join(cods_total), *cods_total)

    parcelas = []
    for i, valor in enumerate(dividir_em_parcelas(honorario_anual, n), start=1):
        operandos = [cod_hon, cod_n, cod_venc]
        formula = f"{cod_hon} ÷ {cod_n}" + (" (com os centavos da divisão)" if i == 1 else "")
        if i == 1 and honorario_retro > ZERO:
            valor += honorario_retro
            operandos.append("EX_HONORARIO_RETROATIVO")
            formula += " + EX_HONORARIO_RETROATIVO"
        vencimento = somar_meses(primeiro_vencimento.valor, i - 1)
        memoria.calculo(f"EX_PARCELA_{i}", f"Parcela {i} de {n}, vencimento em {vencimento:%d/%m/%Y}", valor, Unidade.REAIS, formula, *operandos)
        parcelas.append(Parcela(i, vencimento, valor))
    return ResultadoExito(
        percentual=percentual.valor,
        base_anual=arredondar(base_anual),
        honorario_anual=honorario_anual,
        base_retroativo=arredondar(base_retro),
        honorario_retroativo=honorario_retro,
        total=total,
        parcelas=tuple(parcelas),
        memoria=memoria.linhas,
    )


@com_contexto_do_motor
def calcular_comissao(valor: Decimal, percentual: Decimal) -> Decimal:
    """Comissão = percentual × valor, arredondada. Percentual zero ou valor zero dá zero."""
    if isinstance(valor, float) or isinstance(percentual, float):
        raise ErroDeCalculo("Comissão: use Decimal, nunca float.")
    if valor < ZERO or not (ZERO <= percentual <= CEM):
        raise ErroDeCalculo("Comissão: valor não negativo e percentual entre 0 e 100.")
    return arredondar(valor * percentual / CEM)
