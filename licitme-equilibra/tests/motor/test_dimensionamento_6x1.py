"""Regra 2.3 — dimensionamento 6x1 → 5x2. Parâmetros fictícios; contas à mão nos comentários."""

from dataclasses import replace
from datetime import date

import pytest

from app.dominio.enums import Escala
from app.motor.base import Data, ErroDeCalculo, Origem, TipoOrigem, conferir_memoria, origens_primarias
from app.motor.dimensionamento_6x1 import (
    Cenario,
    FaixaJornada,
    Motivo,
    MotivoDaEscolha,
    ParametrosHorasExtras,
    ParametrosJornada,
    PostoDimensionamento,
    Situacao,
    calcular_dimensionamento,
)
from tests.motor.apoio import CONFERIDO, D, base, data_premissa, doc

# Transição fictícia: 44 h em 6 dias até o fim de 2026; 42 h em 5 dias em 2027;
# 40 h em 5 dias a partir de 2028.
PARAMETROS = ParametrosJornada(
    faixas=(
        FaixaJornada(date(2000, 1, 1), base(44, "jornada_maxima_ate_2026"), base(6, "dias_trabalho_ate_2026")),
        FaixaJornada(date(2027, 1, 1), base(42, "jornada_maxima_2027"), base(5, "dias_trabalho_2027")),
        FaixaJornada(date(2028, 1, 1), base(40, "jornada_maxima_2028"), base(5, "dias_trabalho_2028")),
    ),
)
EM_2027 = data_premissa(date(2027, 6, 1), "dimensionamento para junho de 2027")


def portaria(**mudancas) -> PostoDimensionamento:
    padrao = dict(
        identificador="PORT",
        funcao="Porteiro",
        escala=Escala.E6X1,
        quantidade_postos=doc(5, "postos de portaria"),
        trabalhadores_por_posto=doc(1, "porteiros por posto"),
        horas_cobertura_semana=doc(44, "horas de cobertura"),
        dias_cobertura_semana=doc(6, "dias de cobertura"),
        custo_mensal_por_empregado=doc("4271.50", "custo por empregado"),
    )
    return PostoDimensionamento(**(padrao | mudancas))


def vigilancia() -> PostoDimensionamento:
    return PostoDimensionamento(
        identificador="VIG",
        funcao="Vigilante",
        escala=Escala.E12X36,
        quantidade_postos=doc(2, "postos de vigilância"),
        trabalhadores_por_posto=doc(4, "vigilantes por posto"),
        horas_cobertura_semana=doc(168, "horas de cobertura"),
        dias_cobertura_semana=doc(7, "dias de cobertura"),
        custo_mensal_por_empregado=doc("6000.00", "custo por empregado"),
    )


def horas_extras(fator="2.0", limite="10") -> ParametrosHorasExtras:
    return ParametrosHorasExtras(
        valor_hora_normal=doc("10.00", "valor da hora"),
        adicional_percentual=doc(50, "adicional de hora extra", 5, "cct.pdf"),
        semanas_por_mes=base(5, "semanas_por_mes"),
        fator_de_custo=doc(fator, "fator de custo"),
        limite_semanal_por_trabalhador=base(limite, "limite_horas_extras_semana"),
    )


def dimensionar(*postos, parametros=PARAMETROS, quando=EM_2027):
    return calcular_dimensionamento(postos=postos, parametros=parametros, data_referencia=quando)


def test_portaria_6x1_com_jornada_de_42_horas():
    # Seção 7, caso 2: posto de portaria de segunda a sábado (6 dias, 44 h), 1 trabalhador
    # em 6x1, jornada nova de 42 h.
    #   por horas: 44 ÷ 42 = 1,0476…        por dias: 6 ÷ 5 = 1,2
    #   necessários = máx(1,0476…, 1,2) = 1,2 → acréscimo de 0,2 trabalhador por posto
    # Com 5 postos: 0,2 × 5 = 1 trabalhador; custo = 1 × 4.271,50 = 4.271,50 por mês.
    #   antes: 5 trabalhadores, 21.357,50 · depois: 6 trabalhadores, 25.629,00
    r = dimensionar(portaria())
    linha = r.linhas[0]

    assert r.jornada_maxima_semanal == 42
    assert linha.necessarios_por_posto == D("1.2")
    assert linha.acrescimo_trabalhadores == D("1.0")
    assert linha.acrescimo_trabalhadores / linha.quantidade_postos == D("0.2")
    assert linha.situacao is Situacao.COM_IMPACTO and linha.motivo is None
    assert (linha.escala_atual, linha.escala_nova) == (Escala.E6X1, Escala.E5X2)
    assert (linha.trabalhadores_antes, linha.trabalhadores_depois) == (5, 6)
    assert (linha.custo_antes, linha.custo_depois) == (D("21357.50"), D("25629.00"))
    assert linha.acrescimo_mensal == D("4271.50")
    assert linha.cenario_adotado is Cenario.CONTRATACAO
    assert linha.motivo_da_escolha is MotivoDaEscolha.UNICO_CENARIO
    assert r.acrescimo_mensal == D("4271.50")
    assert r.acrescimo_anual == D("51258.00")
    assert r.alertas == ()


def test_posto_12x36_fica_sem_impacto():
    # Seção 7, caso 3: posto de 24 h com 4 vigilantes em 12x36 → nenhum acréscimo.
    r = dimensionar(vigilancia())
    linha = r.linhas[0]

    assert linha.situacao is Situacao.SEM_IMPACTO
    assert linha.motivo is Motivo.ESCALA_NAO_ALCANCADA
    assert linha.acrescimo_trabalhadores == 0 and linha.acrescimo_mensal == 0
    assert (linha.escala_atual, linha.escala_nova) == (Escala.E12X36, Escala.E12X36)
    assert (linha.trabalhadores_antes, linha.trabalhadores_depois) == (8, 8)
    assert linha.custo_antes == linha.custo_depois == D("48000.00")  # 8 × 6.000,00
    assert linha.cenario_adotado is None
    assert r.acrescimo_mensal == 0 and r.acrescimo_anual == 0


def test_tabela_posto_a_posto_soma_so_os_postos_com_impacto():
    r = dimensionar(portaria(), vigilancia(), portaria(identificador="OUTRA", escala=Escala.OUTRA))
    assert [linha.situacao for linha in r.linhas] == [
        Situacao.COM_IMPACTO,
        Situacao.SEM_IMPACTO,
        Situacao.SEM_IMPACTO,
    ]
    assert r.acrescimo_mensal == D("4271.50")
    conferir_memoria(r.memoria)
    assert next(linha for linha in r.memoria if linha.codigo == "ACRESCIMO_MENSAL").origem.operandos == (
        "PORT/ACRESCIMO",
    )


def test_jornada_segue_a_faixa_da_data_de_referencia():
    # Em 2028 a jornada é de 40 h: 44 ÷ 40 = 1,1, ainda menor que 6 ÷ 5 = 1,2.
    r = dimensionar(portaria(), quando=data_premissa(date(2028, 3, 1), "março de 2028"))
    assert r.jornada_maxima_semanal == 40
    assert r.linhas[0].necessarios_por_posto == D("1.2")

    # Posto 5x2 de 44 h em 5 dias, em 2028: máx(44 ÷ 40, 5 ÷ 5) = 1,1 → 0,1 por posto.
    # 10 postos → 1 trabalhador → 4.271,50.
    cinco_por_dois = portaria(
        identificador="ADM",
        escala=Escala.E5X2,
        dias_cobertura_semana=doc(5, "dias"),
        quantidade_postos=doc(10, "postos"),
    )
    r = dimensionar(cinco_por_dois, quando=data_premissa(date(2028, 3, 1), "março de 2028"))
    assert r.linhas[0].necessarios_por_posto == D("1.1")
    assert r.acrescimo_mensal == D("4271.50")
    assert r.linhas[0].escala_nova is Escala.E5X2

    # Em 2026 ainda vale o regime antigo (44 h em 6 dias): nenhum dos dois postos tem impacto.
    #   5x2: máx(44 ÷ 44, 5 ÷ 6) = 1          6x1: máx(44 ÷ 44, 6 ÷ 6) = 1
    r = dimensionar(cinco_por_dois, portaria(), quando=data_premissa(date(2026, 6, 1), "junho de 2026"))
    assert (r.jornada_maxima_semanal, r.dias_trabalho_semana) == (44, 6)
    assert [linha.situacao for linha in r.linhas] == [Situacao.SEM_IMPACTO, Situacao.SEM_IMPACTO]
    assert [linha.motivo for linha in r.linhas] == [Motivo.EFETIVO_JA_ATENDE, Motivo.EFETIVO_JA_ATENDE]
    assert r.acrescimo_mensal == 0


def test_efetivo_que_ja_atende_fica_sem_impacto():
    # Dois porteiros revezando no mesmo posto: 2 ≥ 1,2.
    r = dimensionar(portaria(trabalhadores_por_posto=doc(2, "porteiros por posto")))
    linha = r.linhas[0]
    assert linha.situacao is Situacao.SEM_IMPACTO and linha.motivo is Motivo.EFETIVO_JA_ATENDE
    assert linha.necessarios_por_posto == D("1.2")
    assert linha.acrescimo_mensal == 0


def posto_5x2(he: ParametrosHorasExtras | None) -> PostoDimensionamento:
    # 21 postos administrativos, 44 h em 5 dias, 1 trabalhador, custo de R$ 4.200,00.
    return portaria(
        identificador="ADM",
        funcao="Recepcionista",
        escala=Escala.E5X2,
        quantidade_postos=doc(21, "postos"),
        dias_cobertura_semana=doc(5, "dias"),
        custo_mensal_por_empregado=doc("4200.00", "custo por empregado"),
        horas_extras=he,
    )


def test_cenario_de_horas_extras_mais_caro_adota_contratacao():
    # Contratação: máx(44 ÷ 42, 5 ÷ 5) = 44/42 → acréscimo de 2/42 por posto;
    #   21 postos → 1 trabalhador → 4.200,00 por mês.
    # Horas extras: 44 − 42 = 2 h por semana por posto;
    #   2 × 21 postos × 5 semanas × R$ 10,00 × 1,5 × fator 2,0 = 6.300,00 por mês.
    r = dimensionar(posto_5x2(horas_extras(fator="2.0")))
    linha = r.linhas[0]
    assert linha.custo_contratacao == D("4200.00")
    assert linha.cenario_horas_extras.custo_mensal == D("6300.00")
    assert linha.cenario_horas_extras.horas_extras_semana_por_trabalhador == 2
    assert linha.cenario_horas_extras.respeita_nova_jornada
    assert linha.cenario_adotado is Cenario.CONTRATACAO
    assert linha.motivo_da_escolha is MotivoDaEscolha.MENOR_CUSTO
    assert linha.acrescimo_mensal == D("4200.00")
    conferir_memoria(r.memoria)


def test_cenario_de_horas_extras_mais_barato_e_adotado():
    # Com fator 1,2: 2 × 21 × 5 × 10,00 × 1,5 × 1,2 = 3.780,00 < 4.200,00.
    r = dimensionar(posto_5x2(horas_extras(fator="1.2")))
    linha = r.linhas[0]
    assert linha.cenario_horas_extras.custo_mensal == D("3780.00")
    assert linha.cenario_adotado is Cenario.HORAS_EXTRAS
    assert linha.motivo_da_escolha is MotivoDaEscolha.MENOR_CUSTO
    assert linha.acrescimo_mensal == D("3780.00")
    assert linha.acrescimo_trabalhadores == 0
    assert linha.trabalhadores_depois == linha.trabalhadores_antes == 21
    assert linha.custo_depois == D("88200.00") + D("3780.00")
    assert r.acrescimo_mensal == D("3780.00")


def test_horas_extras_acima_do_limite_nao_sao_adotadas_mesmo_mais_baratas():
    r = dimensionar(posto_5x2(horas_extras(fator="1.2", limite="1")))
    linha = r.linhas[0]
    assert not linha.cenario_horas_extras.respeita_nova_jornada
    assert linha.cenario_adotado is Cenario.CONTRATACAO
    assert linha.motivo_da_escolha is MotivoDaEscolha.HORAS_EXTRAS_ACIMA_DO_LIMITE
    assert linha.acrescimo_mensal == D("4200.00")


def test_horas_extras_nao_resolvem_posto_de_seis_dias():
    # Hora extra cobre horas, não o sexto dia: quem trabalha 6 dias continua em 6x1.
    r = dimensionar(portaria(horas_extras=horas_extras(fator="0.1")))
    linha = r.linhas[0]
    assert linha.cenario_horas_extras.custo_mensal < linha.custo_contratacao
    assert not linha.cenario_horas_extras.respeita_nova_jornada
    assert linha.cenario_adotado is Cenario.CONTRATACAO
    assert linha.motivo_da_escolha is MotivoDaEscolha.HORAS_EXTRAS_EXIGEM_MAIS_DE_CINCO_DIAS


def test_carencia_dos_terceirizados():
    # Promulgação fictícia em 01/03/2026 + 12 meses → a regra vale a partir de 01/03/2027.
    com_carencia = replace(
        PARAMETROS,
        data_promulgacao=Data(date(2026, 3, 1), Origem.de_base_curada("normas", "promulgacao", "fonte fictícia", CONFERIDO)),
        carencia_terceirizados_meses=base(12, "carencia_terceirizados_meses"),
    )
    antes = dimensionar(portaria(), vigilancia(), parametros=com_carencia, quando=data_premissa(date(2027, 2, 1), "fevereiro de 2027"))
    assert antes.exigivel_desde == date(2027, 3, 1)
    assert [linha.motivo for linha in antes.linhas] == [Motivo.REGRA_AINDA_NAO_EXIGIVEL, Motivo.ESCALA_NAO_ALCANCADA]
    assert antes.acrescimo_mensal == 0
    assert "nenhum posto tem impacto ainda" in antes.alertas[0]
    conferir_memoria(antes.memoria)

    depois = dimensionar(portaria(), parametros=com_carencia, quando=data_premissa(date(2027, 3, 1), "março de 2027"))
    assert depois.acrescimo_mensal == D("4271.50") and depois.alertas == ()


def test_parametros_legais_vem_da_base_curada():
    r = dimensionar(portaria())
    folhas = {linha.codigo: linha for linha in origens_primarias(r.memoria, "ACRESCIMO_MENSAL")}
    assert folhas["JORNADA_MAXIMA"].origem.tipo is TipoOrigem.BASE_CURADA
    assert folhas["JORNADA_MAXIMA"].origem.conferido_em == CONFERIDO
    assert folhas["DIAS_TRABALHO"].origem.tipo is TipoOrigem.BASE_CURADA
    assert folhas["PORT/HORAS_COBERTURA"].origem.tipo is TipoOrigem.DOCUMENTO


@pytest.mark.parametrize(
    ("montar", "mensagem"),
    [
        (lambda: FaixaJornada(date(2027, 1, 1), base(0, "j"), base(5, "d")), "maior que zero"),
        (lambda: FaixaJornada(date(2027, 1, 1), base(42, "j"), base(8, "d")), "entre 1 e 7"),
        (lambda: ParametrosJornada(faixas=()), "ao menos uma faixa"),
        (lambda: replace(PARAMETROS, faixas=(PARAMETROS.faixas[0], PARAMETROS.faixas[0])), "mesma data de início"),
        (lambda: replace(PARAMETROS, carencia_terceirizados_meses=base(12, "c")), "exige a data de promulgação"),
        (
            lambda: replace(PARAMETROS, data_promulgacao=data_premissa(date(2026, 1, 1), "x"), carencia_terceirizados_meses=base("1.5", "c")),
            "número inteiro de meses",
        ),
        (lambda: portaria(identificador="A/B"), "Identificador de posto inválido"),
        (lambda: portaria(quantidade_postos=doc(0, "q")), "inteiro maior que zero"),
        (lambda: portaria(trabalhadores_por_posto=doc(0, "t")), "trabalhadores por posto"),
        (lambda: portaria(horas_cobertura_semana=doc(169, "h")), "horas de cobertura"),
        (lambda: portaria(dias_cobertura_semana=doc(8, "d")), "dias de cobertura"),
        (lambda: portaria(custo_mensal_por_empregado=doc(0, "c")), "custo por empregado"),
        (lambda: dimensionar(), "sem postos"),
        (lambda: dimensionar(portaria(), portaria()), "mesmo identificador"),
        (lambda: dimensionar(portaria(), quando=data_premissa(date(1999, 1, 1), "1999")), "Não há jornada máxima cadastrada"),
    ],
)
def test_entradas_invalidas_sao_recusadas(montar, mensagem):
    with pytest.raises(ErroDeCalculo, match=mensagem):
        montar()


# ------------------------------------------------------------------ Fase 6: totais e conferência do efetivo


def test_totais_do_contrato_antes_e_depois():
    # Portaria: 5 postos × 1 = 5 trabalhadores → 6; custo 21.357,50 → 25.629,00.
    # Vigilância 12x36 (sem impacto): 2 postos × 4 = 8 trabalhadores; custo 48.000,00.
    #   efetivo: 13 → 14 (acréscimo de 1) · custo: 69.357,50 → 73.629,00
    #   percentual: 4.271,50 ÷ 69.357,50 = 6,1586…%
    r = dimensionar(portaria(), vigilancia())
    assert (r.trabalhadores_antes, r.trabalhadores_depois, r.acrescimo_trabalhadores) == (13, 14, 1)
    assert (r.custo_mensal_antes, r.custo_mensal_depois) == (D("69357.50"), D("73629.00"))
    assert r.custo_mensal_depois - r.custo_mensal_antes == r.acrescimo_mensal
    assert round(r.percentual, 4) == D("6.1587")
    memoria = {linha.codigo: linha for linha in r.memoria}
    assert memoria["EFETIVO_ATUAL"].origem.operandos == ("PORT/EFETIVO_ATUAL", "VIG/EFETIVO_ATUAL")
    assert memoria["ACRESCIMO_TRABALHADORES"].origem.operandos == ("PORT/ACRESCIMO_TRABALHADORES",)
    assert memoria["CUSTO_MENSAL_DEPOIS"].valor == D("73629.00") and memoria["PERCENTUAL"].valor == r.percentual
    conferir_memoria(r.memoria)


def test_horas_extras_adotadas_nao_acrescentam_trabalhadores_ao_total():
    # Posto 5x2 em que as horas extras custam menos: o custo sobe, o efetivo não.
    r = dimensionar(posto_5x2(horas_extras(fator="1.2")))
    assert r.linhas[0].cenario_adotado is Cenario.HORAS_EXTRAS
    assert r.acrescimo_trabalhadores == 0 and r.trabalhadores_depois == r.trabalhadores_antes
    assert r.custo_mensal_depois == r.custo_mensal_antes + r.acrescimo_mensal and r.acrescimo_mensal > 0
    memoria = {linha.codigo: linha for linha in r.memoria}
    assert memoria["ACRESCIMO_TRABALHADORES"].origem.operandos == ()


def test_efetivo_informado_confere_com_os_empregados_da_planilha():
    # 5 postos × 1 trabalhador = 5 = empregados da planilha: passa e fica na memória.
    r = dimensionar(portaria(empregados_na_planilha=doc(5, "quantidade de empregados")))
    linha = next(x for x in r.memoria if x.codigo == "PORT/EMPREGADOS_PLANILHA")
    assert linha.valor == 5 and linha.origem.tipo is TipoOrigem.DOCUMENTO
    # 5 × 1 ≠ 6: o motor recusa, em vez de dimensionar um efetivo que a planilha não paga.
    with pytest.raises(ErroDeCalculo, match=r"5 posto\(s\) × 1 trabalhador\(es\) por posto = 5, mas a planilha da proposta tem 6"):
        dimensionar(portaria(empregados_na_planilha=doc(6, "quantidade de empregados")))
