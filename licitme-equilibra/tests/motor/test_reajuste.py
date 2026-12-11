"""Regra 2.5 — reajuste por índice. Índices fictícios; contas à mão nos comentários."""

from datetime import date

import pytest

from app.dominio.enums import NomeIndice
from app.motor.base import ErroDeCalculo, TipoOrigem, conferir_memoria, origens_primarias
from app.motor.reajuste import PontoIndice, calcular_reajuste
from tests.motor.apoio import D, base, data_doc, data_premissa, doc


def ipca(competencia: date, numero: str, nome: NomeIndice = NomeIndice.IPCA) -> PontoIndice:
    return PontoIndice(nome, competencia, base(numero, f"{nome.value}/{competencia:%Y-%m}", "indices"))


def reajustar(**mudancas):
    padrao = dict(
        valor_atual=doc("85000.10", "valor mensal", 1, "contrato.pdf"),
        indice_inicial=ipca(date(2025, 1, 1), "6000.00"),
        indice_final=ipca(date(2026, 1, 1), "6300.00"),
        data_base=data_doc(date(2025, 1, 15), "data do orçamento estimado", "edital.pdf", 12),
        inicio_dos_efeitos=data_doc(date(2026, 1, 15), "aniversário da data-base"),
        data_provavel_aditivo=data_premissa(date(2026, 3, 15), "apostilamento previsto para 15/03/2026"),
    )
    return calcular_reajuste(**(padrao | mudancas))


def test_reajuste_ipca_anualidade_e_retroativo():
    # Seção 7, caso 5. Índices fictícios: 6.000,00 em jan/2025 e 6.300,00 em jan/2026.
    #   fator = 6.300 ÷ 6.000 = 1,05 (variação de 5%)
    #   valor novo = 85.000,10 × 1,05 = 89.250,105 → 89.250,11 (meio centavo sobe)
    #   acréscimo mensal = 89.250,11 − 85.000,10 = 4.250,01; anual = 51.000,12
    #   Anualidade: data-base 15/01/2025 → efeitos a partir de 15/01/2026 (cumprida).
    #   Retroativo: de 15/01/2026 a 15/03/2026 = 2 meses → 8.500,02
    r = reajustar()

    assert r.fator == D("1.05") and r.variacao_percentual == D("5.00")
    assert r.meses_de_variacao == 12
    assert r.valor_novo == D("89250.11")
    assert r.acrescimo_mensal == D("4250.01")
    assert r.acrescimo_anual == D("51000.12")
    assert r.data_minima_dos_efeitos == date(2026, 1, 15)
    assert r.anualidade_cumprida
    assert r.meses_retroativos == 2
    assert r.retroativo == D("8500.02")
    assert r.alertas == ()


def test_retroativo_com_dias():
    # De 15/01/2026 a 30/03/2026: 2 meses completos + 15 dias = 2,5 meses.
    #   4.250,01 × 2,5 = 10.625,025 → 10.625,03
    r = reajustar(data_provavel_aditivo=data_premissa(date(2026, 3, 30), "apostilamento em 30/03"))
    assert r.meses_retroativos == D("2.5")
    assert r.retroativo == D("10625.03")


def test_anualidade_nao_cumprida_gera_alerta():
    r = reajustar(
        indice_final=ipca(date(2025, 11, 1), "6240.00"),
        inicio_dos_efeitos=data_doc(date(2025, 11, 15), "início pretendido"),
    )
    assert not r.anualidade_cumprida
    assert r.meses_de_variacao == 10
    assert any("Anualidade não cumprida" in a and "15/01/2026" in a for a in r.alertas)
    assert any("cobre 10 meses" in a for a in r.alertas)


def test_indice_em_queda_reduz_o_valor():
    # Índice final de 5.940,00: fator 0,99 → 85.000,10 × 0,99 = 84.150,099 → 84.150,10
    r = reajustar(indice_final=ipca(date(2026, 1, 1), "5940.00"))
    assert r.valor_novo == D("84150.10")
    assert r.acrescimo_mensal == D("-850.00")
    assert "redução do valor do contrato" in r.alertas[0]


def test_memoria_do_reajuste_aponta_para_a_base_curada():
    r = reajustar()
    conferir_memoria(r.memoria)
    folhas = {linha.codigo: linha for linha in origens_primarias(r.memoria, "VALOR_NOVO")}
    assert set(folhas) == {"VALOR_ATUAL", "INDICE_INICIAL", "INDICE_FINAL"}
    assert folhas["INDICE_FINAL"].origem.tipo is TipoOrigem.BASE_CURADA
    assert folhas["INDICE_FINAL"].origem.chave == "IPCA/2026-01"
    assert folhas["VALOR_ATUAL"].origem.documento == "contrato.pdf"


@pytest.mark.parametrize(
    ("chamar", "mensagem"),
    [
        (lambda: ipca(date(2025, 1, 1), "0"), "maior que zero"),
        (lambda: ipca(date(2025, 1, 15), "6000"), "primeiro dia do mês"),
        (lambda: reajustar(valor_atual=doc(0, "valor")), "maior que zero"),
        (lambda: reajustar(indice_final=ipca(date(2026, 1, 1), "6300", NomeIndice.INPC)), "Índices diferentes"),
        (lambda: reajustar(indice_final=ipca(date(2025, 1, 1), "6300")), "posterior à do inicial"),
    ],
)
def test_entradas_invalidas_sao_recusadas(chamar, mensagem):
    with pytest.raises(ErroDeCalculo, match=mensagem):
        chamar()
