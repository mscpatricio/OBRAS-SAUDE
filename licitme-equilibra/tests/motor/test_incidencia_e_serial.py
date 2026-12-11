"""Base de incidência proposta por conferência aritmética e ida e volta da entrada em JSON."""

import json
from dataclasses import replace
from datetime import date

import pytest

from app.motor.base import ErroDeCalculo, Origem, Valor, para_json
from app.motor.incidencia import (
    FIXO,
    PERCENTUAL,
    RubricaLida,
    bases_candidatas,
    codigos_das_rubricas,
    propor_incidencias,
)
from app.motor.repactuacao import Alteracao, calcular_repactuacao
from app.motor.serial import repactuacao_de_json, repactuacao_para_json
from tests.motor.apoio import D, base, data_doc, data_premissa, doc, posto_servente


def rub(codigo, grupo, valor, percentual=None):
    return RubricaLida(codigo, grupo, f"Rubrica {codigo}", doc(valor, codigo), doc(percentual, codigo + "%") if percentual else None)


# A planilha do servente como sai do documento: percentual e valor impresso, sem a base.
PLANILHA = [
    rub("1.A", "1", "1600.00"),
    rub("2.1.A", "2.1", "133.28", "8.33"),  # 8,33% × 1.600
    rub("2.1.B", "2.1", "177.76", "11.11"),  # 11,11% × 1.600
    rub("2.2.A", "2.2", "703.26", "36.80"),  # 36,80% × (1.600 + 311,04) = 703,26272
    rub("2.3.A", "2.3", "400.00"),
    rub("2.3.B", "2.3", "124.00", "-6.00"),  # 220 − 6% × 1.600: nenhuma base pura dá 124
    rub("3.A", "3", "64.00", "4.00"),  # 4% × 1.600
    rub("4.1.A", "4.1", "96.07", "3.00"),  # 3% × (1.600 + 1.538,30272 + 64)
    rub("5.A", "5", "80.00"),
    rub("6.A", "6", "168.92", "5.00"),  # 5% × 3.378,3718016
    rub("6.B", "6", "354.73", "10.00"),  # 10% × (3.378,3718016 + 168,91859008)
]


def test_codigos_pela_posicao_no_grupo():
    assert codigos_das_rubricas(["1", "2.1", "2.1", "2.3", "1"]) == ("1.A", "2.1.A", "2.1.B", "2.3.A", "1.B")
    with pytest.raises(ErroDeCalculo, match="mais de 26"):
        codigos_das_rubricas(["5"] * 27)


def test_propoe_a_base_que_reproduz_o_valor_da_planilha():
    p = {i.codigo: i for i in propor_incidencias(PLANILHA)}
    assert p["1.A"].forma == FIXO and p["1.A"].resolvida
    assert (p["2.1.A"].forma, p["2.1.A"].base) == (PERCENTUAL, ("M1",))
    assert p["2.2.A"].base == ("M1", "M2.1")  # com M1 só, daria 588,80
    assert p["3.A"].base == ("M1",)
    assert p["4.1.A"].base == ("M1", "M2", "M3")
    assert p["6.A"].base == ("M1", "M2", "M3", "M4", "M5")
    assert p["6.B"].base == ("M1", "M2", "M3", "M4", "M5", "6.A")
    assert all(p[c].resolvida and not p[c].observacao for c in p if c != "2.3.B")
    # vale-transporte: a rubrica fica para o analista
    assert not p["2.3.B"].resolvida and p["2.3.B"].forma == FIXO and "Nenhuma base usual" in p["2.3.B"].observacao
    assert p["2.3.B"].conferem == ()


def test_mais_de_uma_base_reproduz_o_valor_propoe_a_menor_e_avisa():
    # Sem módulo 3, "M1 + M2" e "M1 + M2 + M3" somam o mesmo: 10% de 1.000 nos dois casos.
    planilha = [rub("1.A", "1", "1000.00"), rub("4.1.A", "4.1", "100.00", "10")]
    (_, reposicao) = propor_incidencias(planilha)
    assert reposicao.base == ("M1",) and len(reposicao.conferem) == 5
    assert "5 bases reproduzem" in reposicao.observacao


def test_bases_candidatas_respeitam_a_ordem_dos_modulos():
    um, dois = rub("1.A", "1", "1000"), rub("1.B", "1", "200")
    assert bases_candidatas("1", []) == ()
    assert bases_candidatas("1", [um]) == (("1.A",),)  # adicional sobre o salário-base
    assert bases_candidatas("2.1", [um]) == (("M1",),)
    assert bases_candidatas("2.1", [um, dois]) == (("M1",), ("1.A",), ("1.B",))
    assert bases_candidatas("2.2", [um]) == (("M1",), ("M1", "M2.1"))
    assert bases_candidatas("3", [um])[-1] == ("M1", "M2")
    seis = bases_candidatas("6", [um, rub("6.A", "6", "50", "5")])
    assert seis[-1] == ("M1", "M2", "M3", "M4", "M5", "6.A") and ("M1", "M2", "M3", "M4", "M5") in seis


def test_adicional_do_modulo_1_incide_sobre_o_salario_base():
    planilha = [rub("1.A", "1", "1600.00"), rub("1.B", "1", "320.00", "20"), rub("2.1.A", "2.1", "159.94", "8.33")]
    _, adicional, decimo = propor_incidencias(planilha)
    assert adicional.base == ("1.A",)
    assert decimo.base == ("M1",)  # 8,33% × 1.920 = 159,936


def test_rubricas_invalidas():
    with pytest.raises(ErroDeCalculo, match="grupo desconhecido"):
        rub("9.A", "9", "1")
    with pytest.raises(ErroDeCalculo, match="mesmo código"):
        propor_incidencias([rub("1.A", "1", "1"), rub("1.A", "1", "2")])


# ------------------------------------------------------------------ JSON


def _entrada():
    posto = replace(posto_servente(), valor_contratado_por_empregado=doc("4271.50", "valor por empregado"))
    return {
        "postos": [posto],
        "alteracoes": [
            Alteracao("salario_base", valor=doc("1720", "piso", 1, "cct.pdf"), funcoes=("Servente de limpeza",)),
            Alteracao("vale_alimentacao", valor=doc("22", "VA por dia", 2, "cct.pdf"), quantidade=Valor(D("20"), Origem.de_premissa("20 dias de VA por mês"))),
        ],
        "data_base_cct": data_doc(date(2027, 1, 1), "data-base", "cct.pdf"),
        "data_provavel_aditivo": data_premissa(date(2027, 2, 1), "aditivo previsto"),
        "inicio_do_interregno": data_doc(date(2025, 11, 10), "data do orçamento"),
    }


def test_entrada_vai_a_json_e_volta_identica():
    entrada = _entrada()
    gravado = json.loads(json.dumps(repactuacao_para_json(**entrada)))  # passa pelo banco como JSON
    de_volta = repactuacao_de_json(gravado)
    assert de_volta["postos"] == entrada["postos"]
    assert de_volta["alteracoes"] == entrada["alteracoes"]
    assert de_volta["data_base_cct"] == entrada["data_base_cct"]
    assert para_json(calcular_repactuacao(**de_volta)) == para_json(calcular_repactuacao(**entrada))


def test_origem_da_base_curada_sobrevive_a_ida_e_volta():
    entrada = _entrada()
    posto = entrada["postos"][0]
    entrada["postos"] = [replace(posto, quantidade=base(10, "quantidade"))]
    de_volta = repactuacao_de_json(json.loads(json.dumps(repactuacao_para_json(**entrada))))
    assert de_volta["postos"][0].quantidade.origem == entrada["postos"][0].quantidade.origem


@pytest.mark.parametrize("estrago", ["sem_postos", "sem_quantidade", "sem_aliquota", "numero_invalido"])
def test_entrada_gravada_corrompida_e_recusada(estrago):
    gravado = repactuacao_para_json(**_entrada())
    if estrago == "sem_postos":
        del gravado["postos"]
    elif estrago == "sem_quantidade":
        gravado["postos"][0]["quantidade"] = None
    elif estrago == "sem_aliquota":
        gravado["postos"][0]["tributos"][0]["aliquota"] = None
    else:
        gravado["postos"][0]["itens"][0]["valor"]["valor"] = "mil e seiscentos"
    with pytest.raises(ErroDeCalculo):
        repactuacao_de_json(gravado)


# ------------------------------------------------------------------ Fase 6: 6x1 e tributário


def _entrada_6x1():
    from app.dominio.enums import Escala
    from app.motor.dimensionamento_6x1 import FaixaJornada, ParametrosHorasExtras, ParametrosJornada, PostoDimensionamento

    posto = PostoDimensionamento(
        identificador="P01",
        funcao="Porteiro",
        escala=Escala.E5X2,
        quantidade_postos=doc(2, "postos"),
        trabalhadores_por_posto=doc(1, "trabalhadores por posto"),
        horas_cobertura_semana=doc(44, "horas de cobertura"),
        dias_cobertura_semana=doc(5, "dias de cobertura"),
        custo_mensal_por_empregado=doc("4000.00", "custo por empregado"),
        horas_extras=ParametrosHorasExtras(
            valor_hora_normal=doc("10.00", "hora normal"),
            adicional_percentual=doc(50, "adicional"),
            semanas_por_mes=doc("4.345", "semanas por mês"),
            fator_de_custo=doc("1.8", "fator de custo"),
            limite_semanal_por_trabalhador=base(10, "limite_horas_extras_semana"),
        ),
        empregados_na_planilha=doc(2, "quantidade de empregados"),
    )
    faixas = (
        FaixaJornada(date(2000, 1, 1), base(44, "jornada_antiga"), base(6, "dias_antigos")),
        FaixaJornada(date(2027, 1, 1), base(40, "jornada_nova"), base(5, "dias_novos")),
    )
    return {
        "postos": [posto, replace(posto, identificador="P02", horas_extras=None, empregados_na_planilha=None)],
        "parametros": ParametrosJornada(faixas, data_doc(date(2026, 5, 1), "promulgação"), base(6, "carencia_terceirizados")),
        "data_referencia": data_premissa(date(2027, 6, 1), "referência"),
    }


def test_entrada_do_6x1_vai_a_json_e_volta_identica():
    from app.motor.dimensionamento_6x1 import ParametrosJornada, calcular_dimensionamento
    from app.motor.serial import dimensionamento_de_json, dimensionamento_para_json

    entrada = _entrada_6x1()
    gravado = json.loads(json.dumps(dimensionamento_para_json(**entrada)))
    de_volta = dimensionamento_de_json(gravado)
    assert de_volta == entrada
    assert para_json(calcular_dimensionamento(**de_volta)) == para_json(calcular_dimensionamento(**entrada))
    # sem carência cadastrada, os dois parâmetros voltam vazios
    sem = entrada | {"parametros": ParametrosJornada(entrada["parametros"].faixas)}
    assert dimensionamento_de_json(json.loads(json.dumps(dimensionamento_para_json(**sem)))) == sem
    for estrago in ("postos", "parametros", "data_referencia"):
        with pytest.raises(ErroDeCalculo, match="formato inválido"):
            dimensionamento_de_json({k: v for k, v in gravado.items() if k != estrago})
    gravado["postos"][0]["horas_extras"]["fator_de_custo"] = None
    with pytest.raises(ErroDeCalculo, match="fator de custo"):
        dimensionamento_de_json(gravado)


def test_entrada_do_tributario_vai_a_json_e_volta_identica():
    from app.dominio.enums import Tributo
    from app.motor.serial import tributario_de_json, tributario_para_json
    from app.motor.tributario import AliquotaAno, AliquotaPlanilha, Componente, Natureza, calcular_tributario

    entrada = {
        "base": doc("100000.00", "valor mensal"),
        "aliquotas_da_planilha": [AliquotaPlanilha(t, doc(v, t.value)) for t, v in ((Tributo.ISS, "5"), (Tributo.PIS, "0.65"), (Tributo.COFINS, "3"))],
        "tabela": [AliquotaAno(t, 2033, base(v, f"{t.value}/2033", "aliquotas_tributarias")) for t, v in zip(Tributo, ("0", "0", "0", "8.8", "17.7"), strict=True)],
        "ano_referencia": 2033,
        "componentes": [
            Componente("Folha", doc("70000", "módulos 1 a 4"), Natureza.FOLHA),
            Componente("Materiais", doc("3000", "módulo 5"), Natureza.INSUMO_TRIBUTADO, doc(10, "empregados")),
        ],
    }
    gravado = json.loads(json.dumps(tributario_para_json(**entrada)))
    de_volta = tributario_de_json(gravado)
    assert de_volta == entrada
    assert para_json(calcular_tributario(**de_volta)) == para_json(calcular_tributario(**entrada))
    gravado["tabela"][0]["aliquota"] = None
    with pytest.raises(ErroDeCalculo, match="alíquota do ano"):
        tributario_de_json(gravado)
    with pytest.raises(ErroDeCalculo, match="formato inválido"):
        tributario_de_json({"base": gravado["base"]})
