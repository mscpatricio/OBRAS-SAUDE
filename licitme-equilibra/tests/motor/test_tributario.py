"""Regra 2.4 — tributário IBS/CBS. Alíquotas fictícias; contas à mão nos comentários."""

from datetime import date

import pytest

from app.dominio.enums import Tributo
from app.motor.base import ErroDeCalculo, Origem, TipoOrigem, Valor, conferir_memoria, origens_primarias
from app.motor.tributario import (
    AliquotaAno,
    AliquotaNaoCadastrada,
    AliquotaPlanilha,
    Componente,
    Natureza,
    Sentido,
    calcular_tributario,
)
from tests.motor.apoio import CONFERIDO, D, base, doc

DA_PLANILHA = (
    AliquotaPlanilha(Tributo.ISS, doc("5", "ISS", 3)),
    AliquotaPlanilha(Tributo.PIS, doc("0.65", "PIS", 3)),
    AliquotaPlanilha(Tributo.COFINS, doc("3", "Cofins", 3)),
)


def ano(numero: int, **aliquotas: str) -> list[AliquotaAno]:
    return [
        AliquotaAno(Tributo(nome), numero, base(valor, f"{nome}/{numero}", "aliquotas_tributarias"))
        for nome, valor in aliquotas.items()
    ]


# Tabela fictícia: 2027 em transição (ISS ainda cheio) e 2033 com o regime novo completo.
TABELA = [
    *ano(2027, ISS="5", PIS="0", COFINS="0", CBS="8.8", IBS="0.1"),
    *ano(2033, ISS="0", PIS="0", COFINS="0", CBS="8.8", IBS="17.7"),
]


def composicao(folha: str, insumos: str) -> tuple[Componente, ...]:
    return (
        Componente("Folha de salários, encargos e benefícios", doc(folha, "módulos 1 a 4"), Natureza.FOLHA),
        Componente("Materiais e equipamentos", doc(insumos, "módulo 5"), Natureza.INSUMO_TRIBUTADO),
    )


def calcular(componentes=None, ano_referencia=2033, tabela=TABELA, planilha=DA_PLANILHA, valor="100000.00"):
    return calcular_tributario(
        base=doc(valor, "valor mensal", 1, "contrato.pdf"),
        aliquotas_da_planilha=planilha,
        tabela=tabela,
        ano_referencia=ano_referencia,
        componentes=componentes if componentes is not None else composicao("70000", "30000"),
    )


def test_credito_incide_so_sobre_os_insumos_tributados():
    # Seção 7, caso 4: contrato de R$ 100.000,00 por mês; 70% folha, 30% insumos tributados.
    #   Antes:  5% + 0,65% + 3% = 8,65% → 8.650,00
    #   Depois: CBS 8,8% + IBS 17,7% = 26,5% (fictícias) → débito de 26.500,00
    #   Crédito: 26,5% × 30.000,00 = 7.950,00 — só sobre os insumos.
    #            (Se a folha gerasse crédito, seriam 26,5% × 100.000 = 26.500,00.)
    #   Carga depois = 26.500,00 − 7.950,00 = 18.550,00 → 18,55% da base
    #   Ajuste = 18.550,00 − 8.650,00 = +9.900,00 por mês; 118.800,00 por ano
    r = calcular()

    assert r.aliquota_antes == D("8.65") and r.carga_antes == D("8650.00")
    assert r.aliquota_depois == D("26.5") and r.debito_depois == D("26500.00")
    assert r.base_de_credito == D("30000.00")
    assert r.aliquota_de_credito == D("26.5")
    assert r.credito == D("7950.00")
    assert r.carga_depois == D("18550.00")
    assert (r.carga_efetiva_antes, r.carga_efetiva_depois) == (D("8.65"), D("18.55"))
    assert r.ajuste_mensal == D("9900.00")
    assert r.ajuste_anual == D("118800.00")
    assert r.sentido is Sentido.ACRESCIMO
    assert r.alertas == ()


def test_folha_nao_gera_credito():
    # Contrato só de mão de obra: crédito zero, carga depois = débito inteiro.
    so_folha = (Componente("Folha", doc("100000", "módulos 1 a 4"), Natureza.FOLHA),)
    r = calcular(so_folha)
    assert r.base_de_credito == 0 and r.credito == 0
    assert r.carga_depois == D("26500.00")
    assert r.ajuste_mensal == D("17850.00")  # 26.500,00 − 8.650,00

    # Custos classificados como "outro" também não geram crédito.
    com_outro = (*composicao("70000", "20000"), Componente("Seguros", doc("10000", "seguros"), Natureza.OUTRO))
    assert calcular(com_outro).credito == D("5300.00")  # 26,5% × 20.000,00


def test_reducao_de_carga_e_mostrada_com_sinal_negativo():
    # Contrato intensivo em insumos: 20% folha, 80% insumos tributados.
    #   Crédito = 26,5% × 80.000,00 = 21.200,00 → carga depois = 5.300,00
    #   Ajuste = 5.300,00 − 8.650,00 = −3.350,00 por mês (redução); −40.200,00 por ano
    r = calcular(composicao("20000", "80000"))
    assert r.carga_depois == D("5300.00")
    assert r.ajuste_mensal == D("-3350.00")
    assert r.ajuste_anual == D("-40200.00")
    assert r.sentido is Sentido.REDUCAO
    assert "redução de preço de 3350.00" in r.alertas[0]


def test_ajuste_neutro():
    # Sem insumos e com a mesma carga nominal de antes (8,65% só de CBS): ajuste zero.
    tabela = ano(2030, ISS="0", PIS="0", COFINS="0", CBS="8.65", IBS="0")
    r = calcular((), ano_referencia=2030, tabela=tabela)
    assert r.ajuste_mensal == 0 and r.sentido is Sentido.NEUTRO


def test_ano_de_transicao_soma_o_iss_que_ainda_existe():
    # 2027 fictício: ISS 5% continua; CBS 8,8% e IBS 0,1% entram; PIS e Cofins saem.
    #   Débito = (5 + 8,8 + 0,1)% × 100.000 = 13.900,00
    #   Crédito = (8,8 + 0,1)% × 30.000 = 2.670,00 — o ISS não gera crédito
    #   Carga depois = 11.230,00 → ajuste = 11.230,00 − 8.650,00 = +2.580,00
    r = calcular(ano_referencia=2027)
    assert r.debito_depois == D("13900.00")
    assert r.aliquota_de_credito == D("8.9")
    assert r.credito == D("2670.00")
    assert r.ajuste_mensal == D("2580.00")


def test_sem_aliquota_cadastrada_o_calculo_para():
    with pytest.raises(AliquotaNaoCadastrada, match="2029: ISS, PIS, COFINS, CBS, IBS"):
        calcular(ano_referencia=2029)
    sem_ibs = ano(2029, ISS="5", PIS="0", COFINS="0", CBS="8.8")
    with pytest.raises(AliquotaNaoCadastrada, match="2029: IBS"):
        calcular(ano_referencia=2029, tabela=sem_ibs)


def test_aliquota_nao_conferida_nao_entra_no_calculo():
    with pytest.raises(ErroDeCalculo, match="ainda não foi conferido"):
        Valor(D("8.8"), Origem.de_base_curada("aliquotas_tributarias", "CBS/2033", "LC 214/2025", None))


def test_memoria_do_tributario():
    r = calcular()
    conferir_memoria(r.memoria)
    folhas = {linha.codigo: linha for linha in origens_primarias(r.memoria, "AJUSTE_MENSAL")}
    assert folhas["DEPOIS/CBS%"].origem.tipo is TipoOrigem.BASE_CURADA
    assert folhas["DEPOIS/CBS%"].origem.conferido_em == CONFERIDO
    assert folhas["ANTES/ISS%"].origem.tipo is TipoOrigem.DOCUMENTO
    # A folha aparece na memória, mas não está na árvore do crédito.
    credito = {linha.codigo for linha in origens_primarias(r.memoria, "DEPOIS/CREDITO")}
    assert "CUSTO/2" in credito and "CUSTO/1" not in credito
    assert any(linha.codigo == "CUSTO/1" for linha in r.memoria)


@pytest.mark.parametrize(
    ("chamar", "mensagem"),
    [
        (lambda: AliquotaPlanilha(Tributo.CBS, doc(1, "x")), "formada por ISS, PIS e Cofins"),
        (lambda: AliquotaPlanilha(Tributo.ISS, doc(-1, "x")), "Alíquota negativa"),
        (lambda: AliquotaAno(Tributo.IBS, 2033, base(-1, "x")), "Alíquota negativa"),
        (lambda: Componente("x", doc(-1, "x"), Natureza.FOLHA), "negativo"),
        (lambda: calcular(valor="0"), "maior que zero"),
        (lambda: calcular(planilha=()), "Informe as alíquotas"),
        (lambda: calcular(planilha=(DA_PLANILHA[0], DA_PLANILHA[0])), "Tributo repetido"),
        (lambda: calcular(tabela=[*TABELA, *ano(2033, ISS="2")]), "mais de uma alíquota de ISS"),
        (lambda: calcular(composicao("80000", "30000")), "mais que a base"),
    ],
)
def test_entradas_invalidas_sao_recusadas(chamar, mensagem):
    with pytest.raises(ErroDeCalculo, match=mensagem):
        chamar()


def test_data_de_conferencia_aparece_na_descricao_da_origem():
    origem = Origem.de_base_curada("aliquotas_tributarias", "CBS/2033", "fonte fictícia", date(2026, 1, 15))
    assert "conferido em 15/01/2026" in origem.descrever()


# ------------------------------------------------------------------ Fase 6: rubricas por empregado e totais


def test_componente_por_empregado_e_multiplicado_pelo_motor():
    # Rubricas como na planilha da proposta: valor por empregado × 10 empregados.
    #   folha: 7.000,00 × 10 = 70.000,00 · insumos: 3.000,00 × 10 = 30.000,00
    # O resultado é o mesmo do caso 4 (crédito de 7.950,00; ajuste de +9.900,00).
    dez = doc(10, "quantidade de empregados")
    r = calcular(
        (
            Componente("Folha", doc("7000", "módulos 1 a 4"), Natureza.FOLHA, dez),
            Componente("Materiais", doc("3000", "módulo 5"), Natureza.INSUMO_TRIBUTADO, dez),
        )
    )
    assert r.base_de_credito == D("30000.00") and r.credito == D("7950.00") and r.ajuste_mensal == D("9900.00")
    assert [(c.unitario, c.quantidade, c.valor) for c in r.componentes] == [(7000, 10, 70000), (3000, 10, 30000)]
    memoria = {linha.codigo: linha for linha in r.memoria}
    assert memoria["CUSTO/2"].origem.operandos == ("CUSTO/2/UNITARIO", "CUSTO/2/QTD")
    assert memoria["CUSTO/2/QTD"].origem.tipo is TipoOrigem.DOCUMENTO
    conferir_memoria(r.memoria)
    # sem quantidade, o valor já é o total do mês
    assert [c.quantidade for c in calcular().componentes] == [None, None]
    with pytest.raises(ErroDeCalculo, match="Quantidade de “Materiais”"):
        Componente("Materiais", doc("3000", "módulo 5"), Natureza.INSUMO_TRIBUTADO, doc("2.5", "quantidade"))


def test_valor_mensal_com_o_ajuste_e_percentual():
    # Caso 4: 100.000,00 + 9.900,00 = 109.900,00; 9.900 ÷ 100.000 = 9,9%.
    r = calcular()
    assert r.base_ajustada == D("109900.00") and r.percentual == D("9.9")
    memoria = {linha.codigo: linha for linha in r.memoria}
    assert memoria["BASE_AJUSTADA"].origem.operandos == ("BASE", "AJUSTE_MENSAL")
    assert memoria["ANTES/CARGA_EFETIVA"].valor == D("8.65") and memoria["PERCENTUAL"].valor == D("9.9")
