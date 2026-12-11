"""Honorários: êxito parcelado e comissões. Valores fictícios; contas à mão nos comentários."""

from datetime import date
from decimal import Decimal

import pytest

from app.motor.base import ErroDeCalculo, conferir_memoria
from app.motor.honorarios import calcular_comissao, calcular_exito, dividir_em_parcelas
from tests.motor.apoio import D, data_premissa, doc, premissa


def exito(**mudancas):
    padrao = dict(
        acrescimo_mensal_concedido=doc("3043.20", "acréscimo mensal concedido", 1, "termo aditivo"),
        percentual=premissa("8", "percentual de êxito contratado"),
        numero_parcelas=premissa("3", "parcelas"),
        maximo_parcelas=premissa("3", "limite de parcelas"),
        primeiro_vencimento=data_premissa(date(2027, 3, 11), "10 dias depois do aditivo"),
        retroativo_concedido=doc("3043.20", "retroativo concedido", 1, "termo aditivo"),
    )
    return calcular_exito(**(padrao | mudancas))


def test_exito_com_retroativo_em_tres_parcelas():
    #   base anual = 3.043,20 × 12 = 36.518,40
    #   êxito anual = 8% × 36.518,40 = 2.921,472 → 2.921,47
    #   em 3 parcelas: 2.921,47 ÷ 3 = 973,8233… → 973,82 cada; a 1ª leva o centavo: 973,83
    #   êxito do retroativo = 8% × 3.043,20 = 243,456 → 243,46, junto com a 1ª parcela
    #   parcelas: 1.217,29 (11/03) + 973,82 (11/04) + 973,82 (11/05) = 3.164,93
    r = exito()
    assert r.base_anual == D("36518.40") and r.honorario_anual == D("2921.47")
    assert r.base_retroativo == D("3043.20") and r.honorario_retroativo == D("243.46")
    assert r.total == D("3164.93") and r.percentual == D("8")
    assert [(p.numero, p.vencimento, p.valor) for p in r.parcelas] == [
        (1, date(2027, 3, 11), D("1217.29")),
        (2, date(2027, 4, 11), D("973.82")),
        (3, date(2027, 5, 11), D("973.82")),
    ]
    assert sum(p.valor for p in r.parcelas) == r.total
    conferir_memoria(r.memoria)
    assert {linha.codigo for linha in r.memoria} >= {"EX_BASE_ANUAL", "EX_HONORARIO_RETROATIVO", "EX_TOTAL", "EX_PARCELA_3"}


def test_exito_sem_retroativo_em_parcela_unica():
    #   8% × (1.000,00 × 12) = 960,00, de uma vez
    for retroativo in (None, doc("0", "zero")):
        r = exito(acrescimo_mensal_concedido=doc("1000.00", "acréscimo"), numero_parcelas=premissa("1", "à vista"), retroativo_concedido=retroativo)
        assert r.total == r.honorario_anual == D("960.00") and r.honorario_retroativo == D(0)
        assert [(p.vencimento, p.valor) for p in r.parcelas] == [(date(2027, 3, 11), D("960.00"))]


def test_vencimento_em_dia_que_nao_existe_cai_no_fim_do_mes():
    r = exito(primeiro_vencimento=data_premissa(date(2027, 1, 31), "fim de janeiro"))
    assert [p.vencimento for p in r.parcelas] == [date(2027, 1, 31), date(2027, 2, 28), date(2027, 3, 31)]


@pytest.mark.parametrize(
    "mudanca, trecho",
    [
        (dict(acrescimo_mensal_concedido=doc("0", "zero")), "maior que zero"),
        (dict(percentual=premissa("0", "pct")), "entre 0 e 100"),
        (dict(percentual=premissa("101", "pct")), "entre 0 e 100"),
        (dict(retroativo_concedido=doc("-1", "negativo")), "negativo"),
        (dict(numero_parcelas=premissa("4", "parcelas")), "até 3 vezes"),
        (dict(numero_parcelas=premissa("1.5", "parcelas")), "inteiro"),
    ],
)
def test_exito_recusa_entradas_invalidas(mudanca, trecho):
    with pytest.raises(ErroDeCalculo, match=trecho):
        exito(**mudanca)


def test_dividir_em_parcelas_fecha_a_soma():
    assert dividir_em_parcelas(D("100.00"), 3) == (D("33.34"), D("33.33"), D("33.33"))
    assert dividir_em_parcelas(D("0.02"), 3) == (D("0.02"), D("0.00"), D("0.00"))
    assert dividir_em_parcelas(D("50"), 1) == (D("50.00"),)
    with pytest.raises(ErroDeCalculo):
        dividir_em_parcelas(D("10"), 0)
    with pytest.raises(ErroDeCalculo):
        dividir_em_parcelas(D("-1"), 2)


def test_comissao():
    #   5% × 1.217,29 = 60,8645 → 60,86;  15% × 2.921,47 = 438,2205 → 438,22
    assert calcular_comissao(D("1217.29"), D("5")) == D("60.86")
    assert calcular_comissao(D("2921.47"), D("15")) == D("438.22")
    assert calcular_comissao(D("100"), D("0")) == D("0.00")
    for valor, pct in ((D("-1"), D("5")), (D("10"), D("101")), (10.0, D("5")), (D("10"), 5.0)):
        with pytest.raises(ErroDeCalculo):
            calcular_comissao(valor, pct)
    assert isinstance(calcular_comissao(Decimal("10"), Decimal("5")), Decimal)
