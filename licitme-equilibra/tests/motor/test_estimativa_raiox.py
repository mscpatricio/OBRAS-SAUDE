"""Regra 2.8 — estimativa do Raio-X. Premissas fictícias; contas à mão nos comentários."""

import pytest

from app.dominio.enums import Escala
from app.motor.base import ErroDeCalculo, TipoOrigem, conferir_memoria, origens_primarias
from app.motor.estimativa_raiox import (
    ROTULO,
    CenariosDeJornada,
    Faixa,
    Instrumento,
    PostoEstimativa,
    Tripla,
    estimar,
    valor_mensal_de_referencia,
)
from tests.motor.apoio import D, doc, premissa


def faixa(minimo: str, provavel: str, maximo: str, nome: str = "premissa") -> Faixa:
    return Faixa(premissa(minimo, f"{nome} (mínimo)"), premissa(provavel, f"{nome} (provável)"), premissa(maximo, f"{nome} (máximo)"))


def jornada(minimo="44", provavel="42", maximo="40", dias="5") -> CenariosDeJornada:
    return CenariosDeJornada(
        premissa(minimo, "jornada no cenário mínimo"), premissa(provavel, "jornada no cenário provável"),
        premissa(maximo, "jornada no cenário máximo"), premissa(dias, "dias de trabalho por semana"),
    )  # fmt: skip


def posto(ident: str, escala: Escala, postos: str, por_posto: str, dias: str, horas: str) -> PostoEstimativa:
    return PostoEstimativa(
        ident, escala, premissa(postos, f"{ident}: postos"), premissa(por_posto, f"{ident}: trabalhadores por posto"),
        premissa(dias, f"{ident}: dias de cobertura"), premissa(horas, f"{ident}: horas de cobertura"),
    )  # fmt: skip


VALOR = doc("42715.00", "valor mensal", 1, "PNCP")
MAO_DE_OBRA = faixa("60", "70", "80", "participação da mão de obra")
CCT = faixa("4", "6", "8", "variação da CCT")
PORTARIA = posto("P1", Escala.E6X1, "4", "1", "6", "44")  # 4 postos, 1 trabalhador cada, seg. a sáb.
VIGIA = posto("P2", Escala.E12X36, "2", "4", "7", "168")  # 2 postos 24 h, 4 vigilantes cada


def test_repactuacao_em_tres_cenarios():
    #   mínimo   = 42.715,00 × 60% × 4% = 1.025,16  → anual 12.301,92
    #   provável = 42.715,00 × 70% × 6% = 1.794,03  → anual 21.528,36
    #   máximo   = 42.715,00 × 80% × 8% = 2.733,76  → anual 32.805,12
    r = estimar(valor_mensal=VALOR, participacao_mao_de_obra=MAO_DE_OBRA, variacao_cct=CCT)
    rep = r.de(Instrumento.REPACTUACAO)
    assert r.rotulo == ROTULO == "ESTIMATIVA"
    assert rep.cabivel and rep.mensal == Tripla(D("1025.16"), D("1794.03"), D("2733.76"))
    assert rep.anual == Tripla(D("12301.92"), D("21528.36"), D("32805.12"))
    # sem postos nem índice, os outros instrumentos ficam "não estimados" e não entram no total
    assert not r.de(Instrumento.REVISAO_6X1).cabivel and "jornada" in r.de(Instrumento.REVISAO_6X1).observacao
    sem_postos = estimar(valor_mensal=VALOR, participacao_mao_de_obra=MAO_DE_OBRA, jornada=jornada())
    assert "Postos e escalas não informados" in sem_postos.de(Instrumento.REVISAO_6X1).observacao
    assert not r.de(Instrumento.REAJUSTE).cabivel
    assert r.total_mensal == rep.mensal and r.total_anual == rep.anual
    assert r.valor_mensal == D("42715.00") and "sem os documentos" in r.alertas[0]


def test_revisao_6x1_quando_os_dias_de_cobertura_mandam():
    # Total de trabalhadores = 4 × 1 + 2 × 4 = 12.
    # Portaria (6x1): necessários por posto = max(44 ÷ jornada, 6 ÷ 5). Com 44, 42 ou 40 h a
    # razão de horas (1; 1,0476; 1,1) fica abaixo de 6 ÷ 5 = 1,2 → 1,2 nos três cenários.
    #   acréscimo = 4 postos × (1,2 − 1) = 0,8 trabalhador. O posto 12x36 não entra.
    # Custo por trabalhador = 42.715 × participação ÷ 12:
    #   mínimo 2.135,75 → 0,8 × 2.135,75      = 1.708,60
    #   provável 2.491,708333… → 0,8 × …      = 1.993,37 (1.993,3667)
    #   máximo 2.847,666666… → 0,8 × …        = 2.278,13 (2.278,1333)
    r = estimar(valor_mensal=VALOR, participacao_mao_de_obra=MAO_DE_OBRA, postos=[PORTARIA, VIGIA], jornada=jornada())
    rev = r.de(Instrumento.REVISAO_6X1)
    assert rev.cabivel and rev.mensal == Tripla(D("1708.60"), D("1993.37"), D("2278.13"))
    assert rev.anual == Tripla(D("20503.20"), D("23920.44"), D("27337.56"))
    assert not r.de(Instrumento.REPACTUACAO).cabivel and "variação da CCT" in r.de(Instrumento.REPACTUACAO).observacao
    assert r.total_mensal == rev.mensal


def test_revisao_6x1_quando_as_horas_mandam():
    # Um posto com 2 trabalhadores, 7 dias, 88 h de cobertura; contrato só com ele (2 trabalhadores).
    #   dias: 7 ÷ 5 = 1,4 (abaixo dos 2 atuais).
    #   horas: 88 ÷ 44 = 2 → acréscimo 0;  88 ÷ 42 = 2,095238… → 0,095238…;  88 ÷ 40 = 2,2 → 0,2
    #   custo por trabalhador = 10.000 × 50% ÷ 2 = 2.500,00 (participação igual nos três cenários)
    #   mínimo 0;  provável 0,0952380952… × 2.500 = 238,10;  máximo 0,2 × 2.500 = 500,00
    r = estimar(
        valor_mensal=doc("10000.00", "valor mensal"),
        participacao_mao_de_obra=faixa("50", "50", "50"),
        postos=[posto("A", Escala.E6X1, "1", "2", "7", "88")],
        jornada=jornada(),
    )
    assert r.de(Instrumento.REVISAO_6X1).mensal == Tripla(D("0.00"), D("238.10"), D("500.00"))


def test_postos_que_ja_comportam_a_jornada_ficam_sem_impacto():
    folgado = posto("A", Escala.E6X1, "3", "2", "6", "44")  # necessários 1,2 < 2 atuais
    r = estimar(valor_mensal=VALOR, participacao_mao_de_obra=MAO_DE_OBRA, postos=[folgado], jornada=jornada())
    rev = r.de(Instrumento.REVISAO_6X1)
    assert not rev.cabivel and "sem impacto" in rev.observacao and r.total_mensal == Tripla(D(0), D(0), D(0))
    so_12x36 = estimar(valor_mensal=VALOR, participacao_mao_de_obra=MAO_DE_OBRA, postos=[VIGIA], jornada=jornada())
    assert "Nenhum posto em escala 6x1" in so_12x36.de(Instrumento.REVISAO_6X1).observacao


def test_reajuste_e_total_somam_os_instrumentos_cabiveis():
    #   reajuste: 42.715 × 3% = 1.281,45;  × 4,5% = 1.922,175 → 1.922,18;  × 6% = 2.562,90
    #   total mínimo   = 1.025,16 + 1.708,60 + 1.281,45 = 4.015,21
    #   total provável = 1.794,03 + 1.993,37 + 1.922,18 = 5.709,58
    #   total máximo   = 2.733,76 + 2.278,13 + 2.562,90 = 7.574,79
    r = estimar(
        valor_mensal=VALOR, participacao_mao_de_obra=MAO_DE_OBRA, variacao_cct=CCT,
        postos=[PORTARIA, VIGIA], jornada=jornada(), variacao_indice=faixa("3", "4.5", "6"),
    )  # fmt: skip
    assert r.de(Instrumento.REAJUSTE).mensal == Tripla(D("1281.45"), D("1922.18"), D("2562.90"))
    assert r.total_mensal == Tripla(D("4015.21"), D("5709.58"), D("7574.79"))
    assert r.total_anual == Tripla(D("48182.52"), D("68514.96"), D("90897.48"))


def test_memoria_fechada_e_com_origem_de_cada_premissa():
    r = estimar(
        valor_mensal=VALOR, participacao_mao_de_obra=MAO_DE_OBRA, variacao_cct=CCT,
        postos=[PORTARIA, VIGIA], jornada=jornada(), variacao_indice=faixa("3", "4.5", "6"),
    )  # fmt: skip
    conferir_memoria(r.memoria)
    folhas = origens_primarias(r.memoria, "R6X1_MENSAL_PROV")
    assert {f.origem.tipo for f in folhas} == {TipoOrigem.DOCUMENTO, TipoOrigem.PREMISSA}
    codigos = {f.codigo for f in folhas}
    assert {"EST_VALOR_MENSAL", "PREM_MAO_DE_OBRA_PROV", "PREM_JORNADA_PROV", "PREM_DIAS_TRABALHO", "POSTO_P1_HORAS"} <= codigos
    assert "PREM_CCT_PROV" not in codigos  # a CCT não entra na conta da 6x1


def test_sem_participacao_nada_que_dependa_dela_e_estimado():
    r = estimar(valor_mensal=VALOR, variacao_cct=CCT, postos=[PORTARIA], jornada=jornada(), variacao_indice=faixa("5", "5", "5"))
    assert not r.de(Instrumento.REPACTUACAO).cabivel and not r.de(Instrumento.REVISAO_6X1).cabivel
    assert r.total_mensal == r.de(Instrumento.REAJUSTE).mensal == Tripla(D("2135.75"), D("2135.75"), D("2135.75"))
    sem_jornada = estimar(valor_mensal=VALOR, participacao_mao_de_obra=MAO_DE_OBRA, postos=[PORTARIA])
    assert "jornada" in sem_jornada.de(Instrumento.REVISAO_6X1).observacao


@pytest.mark.parametrize(
    "mudanca, trecho",
    [
        (dict(valor_mensal=doc("0", "zero")), "maior que zero"),
        (dict(participacao_mao_de_obra=faixa("60", "70", "101")), "100%"),
        (dict(postos=[PORTARIA, PORTARIA], jornada=jornada()), "mesmo identificador"),
    ],
)
def test_entradas_invalidas(mudanca, trecho):
    padrao = dict(valor_mensal=VALOR, participacao_mao_de_obra=MAO_DE_OBRA)
    with pytest.raises(ErroDeCalculo, match=trecho):
        estimar(**(padrao | mudanca))


def test_faixas_e_postos_invalidos():
    with pytest.raises(ErroDeCalculo, match="mínimo ≤ provável ≤ máximo"):
        faixa("6", "5", "8")
    with pytest.raises(ErroDeCalculo, match="mínimo ≤ provável ≤ máximo"):
        faixa("-1", "5", "8")
    with pytest.raises(ErroDeCalculo, match="a do cenário mínimo é a maior"):
        jornada("40", "42", "44")
    with pytest.raises(ErroDeCalculo, match="Dias de trabalho"):
        jornada(dias="8")
    with pytest.raises(ErroDeCalculo, match="inteiro maior que zero"):
        posto("A", Escala.E6X1, "0", "1", "6", "44")
    with pytest.raises(ErroDeCalculo, match="trabalhadores por posto"):
        posto("A", Escala.E6X1, "1", "0", "6", "44")
    with pytest.raises(ErroDeCalculo, match="dias de cobertura"):
        posto("A", Escala.E6X1, "1", "1", "8", "44")
    with pytest.raises(ErroDeCalculo, match="horas de cobertura"):
        posto("A", Escala.E6X1, "1", "1", "6", "169")


def test_valor_mensal_de_referencia():
    #   512.580,00 ÷ 12 = 42.715,00;   100.000,00 ÷ 7 = 14.285,714… → 14.285,71
    assert valor_mensal_de_referencia(D("512580.00"), 12) == D("42715.00")
    assert valor_mensal_de_referencia(D("100000"), 7) == D("14285.71")
    for valor, meses in ((D("0"), 12), (D("100"), 0), (D("100"), True), (100.0, 12), (D("100"), 1.5)):
        with pytest.raises(ErroDeCalculo):
            valor_mensal_de_referencia(valor, meses)
