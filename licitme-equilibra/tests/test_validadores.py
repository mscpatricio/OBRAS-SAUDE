from decimal import Decimal

import pytest

from app.dominio.validadores import chave_orgao, cnpj_valido, decimal_br, formatar_brl, formatar_cnpj, limpar_cnpj


@pytest.mark.parametrize("cnpj", ["11.222.333/0001-81", "11222333000181", "12.ABC.345/01DE-35", "12abc34501de35"])
def test_cnpj_valido_numerico_e_alfanumerico(cnpj):
    # 12.ABC.345/01DE-35 é o exemplo de CNPJ alfanumérico divulgado pela Receita Federal
    assert cnpj_valido(cnpj)


@pytest.mark.parametrize(
    "cnpj", ["11.222.333/0001-82", "00000000000000", "1122233300018", "12.ABC.345/01DE-3X", "", "11.222.333/0001-811"]
)
def test_cnpj_invalido(cnpj):
    assert not cnpj_valido(cnpj)


def test_mascara_do_cnpj():
    assert limpar_cnpj("12.abc.345/01de-35") == "12ABC34501DE35"
    assert formatar_cnpj("11222333000181") == "11.222.333/0001-81"
    assert formatar_cnpj("123") == "123"


def test_chave_do_orgao_ignora_acento_caixa_pontuacao_e_preposicao():
    esperado = "secretaria estado saude"
    assert chave_orgao("Secretaria de Estado da Saúde") == esperado
    assert chave_orgao("  SECRETARIA DE ESTADO DE SAUDE ") == esperado
    assert chave_orgao("Secretaria   de Estado da Saúde.") == esperado
    assert chave_orgao("Secretaria Municipal de Saúde") != esperado


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("12.345,67", "12345.67"),
        ("12345,67", "12345.67"),
        ("12345.67", "12345.67"),
        ("R$ 1.234.567,89", "1234567.89"),
        ("1.234.567", "1234567"),
        ("44", "44"),
        ("42,5", "42.5"),
        ("0,125", "0.125"),
    ],
)
def test_decimal_br(texto, esperado):
    assert decimal_br(texto) == Decimal(esperado)


@pytest.mark.parametrize("texto", ["", "abc", "12.345", "1.2.3", "1,2,3", "NaN", "Infinity"])
def test_decimal_br_recusa_invalido_e_ambiguo(texto):
    with pytest.raises(ValueError):
        decimal_br(texto)


def test_formatar_brl_arredonda_meio_para_cima_so_na_saida():
    assert formatar_brl(Decimal("1234567.891")) == "R$ 1.234.567,89"
    assert formatar_brl(Decimal("0.125")) == "R$ 0,13"  # HALF_UP (HALF_EVEN daria 0,12)
    assert formatar_brl(Decimal("2.675")) == "R$ 2,68"
    assert formatar_brl(Decimal("-10")) == "-R$ 10,00"
    assert formatar_brl(None) == "—"
