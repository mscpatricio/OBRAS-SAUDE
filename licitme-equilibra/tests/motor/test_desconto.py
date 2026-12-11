"""Regra 2.6 — desconto do que já foi pago. Contas à mão nos comentários."""

from datetime import date

import pytest

from app.motor.base import ErroDeCalculo, Unidade, conferir_memoria
from app.motor.desconto import Concessao, calcular_revisao
from tests.motor.apoio import D, data_doc, data_premissa, doc


def reajuste(percentual: str, descricao: str = "Reajuste por IPCA concedido em 2025") -> Concessao:
    return Concessao(descricao, percentual=doc(percentual, "percentual concedido", 2, "termo-de-apostilamento.pdf"))


def rever(concessoes, atual="55750.00"):
    return calcular_revisao(
        custo_original=doc("50000.00", "custo dos insumos na proposta", 3),
        custo_atual=doc(atual, "custo atual dos insumos", 1, "notas-fiscais.pdf"),
        concessoes=concessoes,
        data_do_fato=data_doc(date(2026, 2, 1), "data do fato", "laudo.pdf"),
        data_provavel_aditivo=data_premissa(date(2026, 6, 1), "aditivo previsto para 01/06/2026"),
    )


def test_so_o_excedente_e_pedido():
    # Seção 7, caso 6: os insumos subiram de R$ 50.000,00 para R$ 55.750,00 (11,5%),
    # e 4% já foram concedidos por reajuste.
    #   variação apurada = 55.750,00 − 50.000,00 = 5.750,00
    #   já concedido     = 50.000,00 × 4%        = 2.000,00
    #   excedente        = 5.750,00 − 2.000,00   = 3.750,00 por mês (7,5% da base)
    #   anual = 45.000,00 · retroativo de 01/02 a 01/06/2026 (4 meses) = 15.000,00
    r = rever([reajuste("4")])

    assert r.variacao_apurada == D("5750.00") and r.variacao_percentual == D("11.5")
    assert r.desconto == D("2000.00") and r.percentual_concedido == D("4.00")
    assert r.excedente == D("3750.00")
    assert r.pedido_mensal == D("3750.00")
    assert r.pedido_anual == D("45000.00")
    assert r.meses_retroativos == 4 and r.retroativo == D("15000.00")
    assert r.alertas == ()
    # Pedir a variação inteira seria cobrar duas vezes os 4%.
    assert r.pedido_mensal < r.variacao_apurada


def test_desconto_tem_linha_propria_na_memoria():
    r = rever([reajuste("4")])
    conferir_memoria(r.memoria)
    linhas = {linha.codigo: linha for linha in r.memoria}
    desconto = linhas["DESCONTO"]
    assert desconto.valor == D("2000.00") and desconto.unidade is Unidade.REAIS
    assert "já coberta por reajuste ou repactuação" in desconto.descricao
    assert linhas["EXCEDENTE"].origem.operandos == ("VARIACAO_APURADA", "DESCONTO")
    assert linhas["CONCESSAO/1"].origem.documento == "termo-de-apostilamento.pdf"


def test_concessoes_sucessivas_se_acumulam():
    # Reajustes de 4% e depois 3%: 1,04 × 1,03 = 1,0712 → 7,12% já concedidos.
    #   já concedido = 50.000,00 × 7,12% = 3.560,00 → excedente = 5.750,00 − 3.560,00 = 2.190,00
    r = rever([reajuste("4"), reajuste("3", "Reajuste de 2026")])
    assert r.percentual_concedido == D("7.12")
    assert r.desconto == D("3560.00")
    assert r.pedido_mensal == D("2190.00")


def test_concessao_informada_em_valor():
    # Repactuação que já acrescentou R$ 500,00 por mês nesses itens, além do reajuste de 4%.
    #   já concedido = 2.000,00 + 500,00 = 2.500,00 → excedente = 3.250,00
    repactuacao = Concessao("Repactuação de 2025", valor=doc("500.00", "acréscimo concedido", 1, "aditivo-1.pdf"))
    r = rever([reajuste("4"), repactuacao])
    assert r.desconto == D("2500.00")
    assert r.pedido_mensal == D("3250.00")


def test_sem_concessoes_pede_a_variacao_inteira():
    r = rever([])
    assert r.desconto == 0 and r.pedido_mensal == D("5750.00")


def test_concessao_que_cobre_tudo_nao_deixa_pedido():
    # 12% já concedidos = 6.000,00 > variação de 5.750,00: nada a pedir, e nunca valor negativo.
    r = rever([reajuste("12")])
    assert r.excedente == D("-250.00")
    assert r.pedido_mensal == 0 and r.pedido_anual == 0 and r.retroativo == 0
    assert "não há excedente a pedir" in r.alertas[0]


@pytest.mark.parametrize(
    ("chamar", "mensagem"),
    [
        (lambda: Concessao("", percentual=doc(1, "x")), "sem descrição"),
        (lambda: Concessao("x"), "só um deles"),
        (lambda: Concessao("x", percentual=doc(1, "x"), valor=doc(1, "x")), "só um deles"),
        (lambda: Concessao("x", percentual=doc(-1, "x")), "não pode ser negativa"),
        (lambda: rever([], atual="50000.00"), "não há variação a rever"),
        (
            lambda: calcular_revisao(
                custo_original=doc(0, "x"),
                custo_atual=doc(1, "x"),
                concessoes=[],
                data_do_fato=data_doc(date(2026, 1, 1), "x"),
                data_provavel_aditivo=data_doc(date(2026, 2, 1), "x"),
            ),
            "custo original deve ser maior que zero",
        ),
    ],
)
def test_entradas_invalidas_sao_recusadas(chamar, mensagem):
    with pytest.raises(ErroDeCalculo, match=mensagem):
        chamar()
