"""Peças comuns do motor: número com origem, memória de cálculo, arredondamento e períodos."""

import json
from datetime import date
from decimal import Decimal

import pytest

from app.dominio.enums import Escala
from app.motor.base import (
    Data,
    ErroDeCalculo,
    LinhaMemoria,
    Memoria,
    Origem,
    TipoOrigem,
    Unidade,
    Valor,
    arredondar,
    conferir_memoria,
    formatar_memoria,
    formatar_numero,
    meses_e_dias,
    meses_fracionados,
    origens_primarias,
    para_decimal,
    para_json,
    somar_meses,
)
from tests.motor.apoio import CONFERIDO, D, base, data_premissa, doc


def test_float_nunca_entra_no_motor():
    with pytest.raises(ErroDeCalculo, match="nunca float"):
        para_decimal(0.1)
    with pytest.raises(ErroDeCalculo, match="nunca float"):
        para_decimal(True)
    with pytest.raises(ErroDeCalculo, match="nunca float"):
        Valor(1600.0, Origem.de_premissa("teste"))
    with pytest.raises(ErroDeCalculo, match="não é um número"):
        para_decimal("mil e seiscentos")
    with pytest.raises(ErroDeCalculo, match="tipo não aceito"):
        para_decimal(None)
    with pytest.raises(ErroDeCalculo, match="número inválido"):
        para_decimal(Decimal("NaN"))
    assert para_decimal("1600.50") == D("1600.50")
    assert para_decimal(7) == 7


def test_arredondamento_e_meio_para_cima():
    assert arredondar(D("0.005")) == D("0.01")
    assert arredondar(D("0.015")) == D("0.02")
    assert arredondar(D("2.675")) == D("2.68")
    assert arredondar(D("0.125")) == D("0.13")  # o arredondamento bancário daria 0,12
    assert arredondar(D("-0.005")) == D("-0.01")
    assert arredondar(D("10")) == D("10.00")


def test_todo_valor_precisa_de_origem():
    with pytest.raises(ErroDeCalculo, match="precisa de uma Origem"):
        Valor(D("1"), "planilha")
    with pytest.raises(ErroDeCalculo, match="precisa de uma Origem"):
        Data(date(2026, 1, 1), None)
    with pytest.raises(ErroDeCalculo, match="Data inválida"):
        Data("2026-01-01", Origem.de_premissa("x"))


@pytest.mark.parametrize(
    ("montar", "mensagem"),
    [
        (lambda: Origem.de_documento("", 1, "campo"), "exige o documento e o campo"),
        (lambda: Origem.de_documento("doc.pdf", 1, ""), "exige o documento e o campo"),
        (lambda: Origem.de_documento("doc.pdf", 0, "campo"), "exige a página"),
        (lambda: Origem.de_documento("doc.pdf", True, "campo"), "exige a página"),
        (lambda: Origem.de_base_curada("", "chave", "fonte", CONFERIDO), "exige tabela, chave e fonte"),
        (lambda: Origem.de_base_curada("indices", "IPCA", "", CONFERIDO), "exige tabela, chave e fonte"),
        (lambda: Origem.de_base_curada("indices", "IPCA", "IBGE", None), "ainda não foi conferido"),
        (lambda: Origem.de_formula(""), "exige a fórmula"),
        (lambda: Origem.de_premissa(""), "exige a descrição"),
    ],
)
def test_origem_incompleta_e_recusada(montar, mensagem):
    with pytest.raises(ErroDeCalculo, match=mensagem):
        montar()


def test_descricao_das_origens():
    assert Origem.de_documento("cct.pdf", 4, "piso").descrever() == "cct.pdf, p. 4, campo “piso”"
    assert Origem.de_base_curada("indices", "IPCA/2026-01", "IBGE", CONFERIDO).descrever() == (
        "base curada: indices/IPCA/2026-01 — fonte: IBGE (conferido em 15/01/2026)"
    )
    assert Origem.de_formula("A × B", "A", "B").descrever() == "fórmula: A × B"
    assert Origem.de_premissa("aditivo em abril").descrever() == "premissa do analista: aditivo em abril"


def test_memoria_so_aceita_formula_apoiada_em_linhas_existentes():
    m = Memoria()
    m.entrada("A", "Salário", doc(1000, "salário"), Unidade.REAIS)
    m.calculo("B", "Dobro", D(2000), Unidade.REAIS, "A × 2", "A")
    assert "A" in m and "Z" not in m
    assert m.valor("B") == 2000

    with pytest.raises(ErroDeCalculo, match="não estão na memória: Z"):
        m.calculo("C", "Solto", D(1), Unidade.REAIS, "Z × 2", "Z")
    with pytest.raises(ErroDeCalculo, match="Linha duplicada"):
        m.entrada("A", "De novo", doc(1, "x"), Unidade.REAIS)
    assert [linha.codigo for linha in m.linhas] == ["A", "B"]

    outra = Memoria()
    outra.incorporar(m.linhas)
    assert outra.linhas == m.linhas


def test_conferir_memoria_reprova_arvore_aberta():
    a = LinhaMemoria("A", "a", D(1), Unidade.REAIS, Origem.de_premissa("x"))
    b = LinhaMemoria("B", "b", D(2), Unidade.REAIS, Origem.de_formula("A × 2", "A"))
    conferir_memoria([a, b])
    with pytest.raises(ErroDeCalculo, match="cita A, que não a antecede"):
        conferir_memoria([b, a])
    with pytest.raises(ErroDeCalculo, match="Linha duplicada"):
        conferir_memoria([a, a])


def test_origens_primarias_percorre_a_arvore():
    m = Memoria()
    m.entrada("SAL", "Salário", doc(1000, "salário"), Unidade.REAIS)
    m.entrada("PCT", "Percentual", doc(10, "adicional"), Unidade.PERCENTUAL)
    m.entrada("FORA", "Não usado", doc(5, "outro"), Unidade.REAIS)
    m.calculo("ADIC", "Adicional", D(100), Unidade.REAIS, "PCT × SAL", "PCT", "SAL")
    m.calculo("TOTAL", "Total", D(1100), Unidade.REAIS, "SAL + ADIC", "SAL", "ADIC")
    assert [linha.codigo for linha in origens_primarias(m.linhas, "TOTAL")] == ["SAL", "PCT"]
    assert [linha.codigo for linha in origens_primarias(m.linhas, "SAL")] == ["SAL"]
    with pytest.raises(ErroDeCalculo, match="Não há linha XYZ"):
        origens_primarias(m.linhas, "XYZ")


def test_valor_exibido_arredonda_so_dinheiro():
    origem = Origem.de_premissa("x")
    assert LinhaMemoria("A", "a", D("10.005"), Unidade.REAIS, origem).exibido == D("10.01")
    assert LinhaMemoria("A", "a", D("1.047619"), Unidade.QUANTIDADE, origem).exibido == D("1.047619")
    assert LinhaMemoria("A", "a", date(2026, 1, 1), Unidade.DATA, origem).exibido == date(2026, 1, 1)


@pytest.mark.parametrize(
    ("valor", "unidade", "esperado"),
    [
        (D("42715"), Unidade.REAIS, "R$ 42.715,00"),
        (D("-3350.005"), Unidade.REAIS, "R$ -3.350,01"),
        (D("36.80"), Unidade.PERCENTUAL, "36,8%"),
        (D("5"), Unidade.PERCENTUAL, "5%"),
        (D("1.05"), Unidade.FATOR, "1,05"),
        (D("1.2"), Unidade.QUANTIDADE, "1,2"),
        (D("6300"), Unidade.INDICE, "6.300"),
        (D("3.5"), Unidade.MESES, "3,5 meses"),
        (D("44"), Unidade.HORAS, "44 h"),
        (D("6"), Unidade.DIAS, "6 dias"),
        (date(2026, 4, 1), Unidade.DATA, "01/04/2026"),
    ],
)
def test_numero_no_padrao_brasileiro(valor, unidade, esperado):
    assert formatar_numero(LinhaMemoria("A", "a", valor, unidade, Origem.de_premissa("x"))) == esperado


def test_memoria_em_texto_mostra_valor_e_origem():
    m = Memoria()
    m.entrada("SAL", "Salário-base", doc("1600", "salário-base", 2), Unidade.REAIS)
    m.calculo("DOZE", "Salário anual", D("19200"), Unidade.REAIS, "SAL × 12", "SAL")
    assert formatar_memoria(m.linhas).splitlines() == [
        "[SAL] Salário-base = R$ 1.600,00",
        "    planilha-proposta.pdf, p. 2, campo “salário-base”",
        "[DOZE] Salário anual = R$ 19.200,00",
        "    fórmula: SAL × 12  ← SAL",
    ]


@pytest.mark.parametrize(
    ("dia", "meses", "esperado"),
    [
        (date(2026, 1, 1), 12, date(2027, 1, 1)),
        (date(2026, 1, 31), 1, date(2026, 2, 28)),
        (date(2024, 2, 29), 12, date(2025, 2, 28)),
        (date(2026, 11, 15), 3, date(2027, 2, 15)),
        (date(2026, 3, 15), -3, date(2025, 12, 15)),
    ],
)
def test_somar_meses(dia, meses, esperado):
    assert somar_meses(dia, meses) == esperado


@pytest.mark.parametrize(
    ("inicio", "fim", "esperado"),
    [
        (date(2026, 1, 1), date(2026, 4, 1), (3, 0)),
        (date(2026, 1, 1), date(2026, 4, 16), (3, 15)),
        (date(2026, 1, 15), date(2026, 3, 10), (1, 23)),
        (date(2026, 1, 31), date(2026, 2, 28), (1, 0)),
        (date(2025, 11, 20), date(2026, 2, 20), (3, 0)),
        (date(2026, 4, 1), date(2026, 4, 1), (0, 0)),
        (date(2026, 4, 1), date(2026, 1, 1), (0, 0)),
    ],
)
def test_meses_e_dias(inicio, fim, esperado):
    assert meses_e_dias(inicio, fim) == esperado


def test_meses_fracionados_usa_mes_comercial():
    assert meses_fracionados(date(2026, 1, 1), date(2026, 4, 16)) == D("3.5")
    assert meses_fracionados(date(2026, 1, 1), date(2026, 1, 1)) == 0


def test_para_json_preserva_a_exatidao_e_e_serializavel():
    m = Memoria()
    m.entrada("A", "Alíquota", base("8.8", "CBS/2033"), Unidade.PERCENTUAL)
    m.data("D", "Data do aditivo", data_premissa(date(2026, 4, 1), "abril"))
    convertido = para_json({"linhas": m.linhas, "escala": Escala.E6X1, "nada": None, "n": 3, "ok": True})

    assert json.loads(json.dumps(convertido)) == convertido
    linha, data = convertido["linhas"]
    assert linha["valor"] == "8.8" and linha["unidade"] == "%"
    assert linha["origem"]["tipo"] == "base_curada" and linha["origem"]["conferido_em"] == "2026-01-15"
    assert data["valor"] == "2026-04-01" and data["origem"]["tipo"] == TipoOrigem.PREMISSA.value
    assert convertido["escala"] == "6x1"
    assert para_json(D("1E+2")) == "100"
    with pytest.raises(ErroDeCalculo, match="sem representação em JSON"):
        para_json(object())
