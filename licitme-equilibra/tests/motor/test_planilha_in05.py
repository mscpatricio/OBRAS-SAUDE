"""Regra 2.1 — planilha IN 05/2017. Valores esperados calculados à mão, nos comentários."""

from dataclasses import replace
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction

import pytest

from app.motor.base import ErroDeCalculo, TipoOrigem, conferir_memoria
from app.motor.planilha_in05 import Item, PostoPlanilha, TributoPlanilha, calcular_planilha
from tests.motor.apoio import TRIBUTOS, D, doc, posto_servente


def test_planilha_do_servente_confere_com_o_calculo_a_mao():
    # Por empregado, salário R$ 1.600,00 e vale-alimentação R$ 400,00:
    #   M1   = 1.600,00
    #   2.1  = 8,33% × 1.600 + 11,11% × 1.600 = 133,28 + 177,76            =   311,04
    #   2.2  = 36,80% × (1.600 + 311,04) = 0,368 × 1.911,04                =   703,26272
    #   2.3  = 400 + máx(0, 220 − 6% × 1.600) = 400 + 124                  =   524,00
    #   M2   = 311,04 + 703,26272 + 524                                    = 1.538,30272
    #   M3   = 4% × 1.600                                                  =    64,00
    #   M4   = 3% × (1.600 + 1.538,30272 + 64) = 0,03 × 3.202,30272        =    96,0690816
    #   M5   =                                                                  80,00
    #   M1 a M5                                                            = 3.378,3718016
    #   CI   = 5% × 3.378,3718016                                          =   168,91859008
    #   Lucro= 10% × (3.378,3718016 + 168,91859008)                        =   354,729039168
    #   Custo sem tributos                                                 = 3.902,019430848
    #   Preço = 3.902,019430848 ÷ (1 − 0,0865) = ÷ 0,9135                  = 4.271,5045767…
    #   Por empregado: R$ 4.271,50 · posto com 10: R$ 42.715,00 · ano: R$ 512.580,00
    r = calcular_planilha([posto_servente()])
    p = r.posto("P01")

    assert p.modulos["M1"] == D("1600")
    assert p.modulos["M2.1"] == D("311.04")
    assert p.modulos["M2.2"] == D("703.26272")
    assert p.modulos["M2.3"] == D("524")
    assert p.modulos["M2"] == D("1538.30272")
    assert p.modulos["M3"] == D("64")
    assert p.modulos["M4"] == D("96.0690816")
    assert p.modulos["M4.2"] == 0
    assert p.modulos["M5"] == D("80")
    assert p.modulos["M6.CL"] == D("168.91859008") + D("354.729039168")
    assert p.custo_sem_tributos == D("3902.019430848")
    assert p.custo_por_empregado == D("4271.50")
    assert p.custo_mensal == D("42715.00")
    assert r.total_mensal == D("42715.00")
    assert r.total_anual == D("512580.00")
    assert r.alertas == ()

    # Tributos por dentro: somados, são preço − custo sem tributos = 369,4851458…
    diferenca = sum(t.valor for t in p.tributos) - (p.preco_exato - p.custo_sem_tributos)
    assert abs(diferenca) < D("1e-20")
    iss = next(t for t in p.tributos if t.nome == "ISS")
    assert iss.valor.quantize(D("0.01")) == D("213.58")  # 5% × 4.271,5045767 = 213,5752…

    vt = next(i for i in p.itens if i.chave == "vale_transporte")
    assert vt.valor == D("124") and vt.exibido == D("124.00")


def test_cada_numero_da_planilha_tem_origem():
    r = calcular_planilha([posto_servente()])
    conferir_memoria(r.memoria)
    linhas = {linha.codigo: linha for linha in r.memoria}

    salario = linhas["P01/1.A"]
    assert salario.origem.tipo is TipoOrigem.DOCUMENTO
    assert (salario.origem.documento, salario.origem.pagina, salario.origem.campo) == (
        "planilha-proposta.pdf",
        2,
        "salário-base",
    )
    encargos = linhas["P01/2.2.A"]
    assert encargos.origem.tipo is TipoOrigem.FORMULA
    assert encargos.origem.operandos == ("P01/2.2.A%", "P01/M1", "P01/M2.1")
    assert linhas["P01/2.2.A%"].origem.campo == "encargos"
    vt = linhas["P01/2.3.B"]
    assert vt.origem.formula.startswith("máx(0, ")
    assert vt.origem.operandos == ("P01/2.3.B.fixo", "P01/2.3.B%", "P01/1.A")
    assert linhas["TOTAL_MENSAL"].origem.operandos == ("P01/POSTO",)
    # Toda linha é dado de documento ou fórmula apoiada em outras linhas.
    assert {linha.origem.tipo for linha in r.memoria} == {TipoOrigem.DOCUMENTO, TipoOrigem.FORMULA}


def test_vale_transporte_nao_fica_negativo():
    # Salário de R$ 4.000,00: 6% = 240 > custo de 220 → o item vale zero, não −20.
    r = calcular_planilha([posto_servente(salario="4000")])
    vt = next(i for i in r.posto("P01").itens if i.chave == "vale_transporte")
    assert vt.valor == 0


def test_arredondamento_37_postos_soma_igual_ao_total():
    # 37 postos com centavos e preço "quebrado" pela divisão por 0,9135.
    # Conferência independente com frações exatas: por posto, preço = custo ÷ 0,9135,
    # arredondado a 2 casas (meio para cima) e multiplicado pela quantidade.
    postos, esperado, soma_exata = [], Decimal(0), Fraction(0)
    for i in range(1, 38):
        custo = D(2000 + 17 * i) + D((i * 7) % 100) / 100
        quantidade = 1 + i % 3
        postos.append(
            PostoPlanilha(
                identificador=f"P{i:02d}",
                funcao=f"Função {i}",
                quantidade=doc(quantidade, f"quantidade {i}"),
                itens=(Item("1.A", "1", "Salário-base", valor=doc(custo, f"salário {i}")),),
                tributos=TRIBUTOS,
            )
        )
        exato = Fraction(custo) / Fraction(9135, 10000)
        centavos = Decimal(exato.numerator * 100) / Decimal(exato.denominator)
        unitario = centavos.quantize(D("1"), rounding=ROUND_HALF_UP) / 100
        esperado += unitario * quantidade
        soma_exata += exato * quantidade

    r = calcular_planilha(postos)

    soma_dos_postos = sum(p.custo_mensal for p in r.postos)
    assert abs(soma_dos_postos - r.total_mensal) <= D("0.01")
    assert soma_dos_postos == r.total_mensal == esperado
    assert all(p.custo_mensal == p.custo_por_empregado * p.quantidade for p in r.postos)
    assert all(p.custo_por_empregado == p.custo_por_empregado.quantize(D("0.01")) for p in r.postos)
    # Por que o total é a soma das parcelas arredondadas: arredondar só o total exato daria
    # outro número, e a planilha entregue não fecharia.
    total_ingenuo = (Decimal(soma_exata.numerator) / Decimal(soma_exata.denominator)).quantize(
        D("0.01"), rounding=ROUND_HALF_UP
    )
    assert abs(total_ingenuo - soma_dos_postos) > D("0.01")

    # Dois postos conferidos à mão:
    #   P01: custo 2.017,07 ÷ 0,9135 = 2.208,0678… → 2.208,07; 2 empregados → 4.416,14
    #   P02: custo 2.034,14 ÷ 0,9135 = 2.226,7542… → 2.226,75; 3 empregados → 6.680,25
    assert r.posto("P01").custo_mensal == D("4416.14")
    assert r.posto("P02").custo_mensal == D("6680.25")


def test_arredondamento_meio_centavo_sobe():
    # Custo de 100,005 sem tributos: ROUND_HALF_UP dá 100,01 (o arredondamento bancário daria 100,00).
    posto = PostoPlanilha(
        identificador="P01",
        funcao="Teste",
        quantidade=doc(3, "quantidade"),
        itens=(Item("1.A", "1", "Salário-base", valor=doc("100.005", "salário")),),
    )
    r = calcular_planilha([posto])
    assert r.posto("P01").custo_por_empregado == D("100.01")
    assert r.total_mensal == D("300.03")


def test_conferencia_com_o_valor_contratado():
    confere = replace(posto_servente(), valor_contratado_por_empregado=doc("4271.50", "valor unitário", 1, "contrato.pdf"))
    r = calcular_planilha([confere])
    assert r.posto("P01").diferenca_para_contratado == 0
    assert r.alertas == ()

    diverge = replace(posto_servente(), valor_contratado_por_empregado=doc("4300.00", "valor unitário", 1, "contrato.pdf"))
    r = calcular_planilha([diverge])
    assert r.posto("P01").diferenca_para_contratado == D("-28.50")
    assert "não reproduz o valor contratado" in r.alertas[0]


def test_prefixo_separa_duas_planilhas_na_memoria():
    r = calcular_planilha([posto_servente()], prefixo="ANTES:")
    assert {linha.codigo.split(":")[0] for linha in r.memoria} == {"ANTES"}
    conferir_memoria(r.memoria)


@pytest.mark.parametrize(
    ("montar", "mensagem"),
    [
        (lambda: Item("1.A", "9", "x", valor=doc(1, "x")), "grupo desconhecido"),
        (lambda: Item("M1", "1", "x", valor=doc(1, "x")), "inválido ou reservado"),
        (lambda: Item("a/b", "1", "x", valor=doc(1, "x")), "inválido ou reservado"),
        (lambda: Item("T.ISS", "1", "x", valor=doc(1, "x")), "reservado"),
        (lambda: Item("1.A", "1", "x"), "informe valor fixo, percentual ou ambos"),
        (lambda: Item("1.A", "1", "x", percentual=doc(1, "x")), "percentual sem base"),
        (lambda: Item("1.A", "1", "x", valor=doc(1, "x"), base=("M1",)), "base de incidência sem percentual"),
        (lambda: TributoPlanilha("", doc(5, "x")), "Nome de tributo inválido"),
        (lambda: TributoPlanilha("ISS", doc(-1, "x")), "Alíquota negativa"),
        (lambda: replace(posto_servente(), identificador="P:1"), "Identificador de posto inválido"),
        (lambda: replace(posto_servente(), quantidade=doc("2.5", "q")), "inteiro maior que zero"),
        (lambda: replace(posto_servente(), quantidade=doc(0, "q")), "inteiro maior que zero"),
        (lambda: replace(posto_servente(), itens=()), "planilha sem itens"),
        (
            lambda: replace(posto_servente(), itens=(Item("1.A", "1", "a", valor=doc(1, "a")), Item("1.A", "1", "b", valor=doc(1, "b")))),
            "mesmo código",
        ),
        (lambda: replace(posto_servente(), tributos=(*TRIBUTOS, TRIBUTOS[0])), "tributo repetido"),
    ],
)
def test_entradas_invalidas_sao_recusadas(montar, mensagem):
    with pytest.raises(ErroDeCalculo, match=mensagem):
        montar()


def test_base_tem_de_vir_antes_do_item():
    # 13º (grupo 2.1) não pode incidir sobre o módulo 2, que ainda não está fechado.
    circular = replace(
        posto_servente(),
        itens=(
            Item("1.A", "1", "Salário-base", valor=doc(1000, "salário")),
            Item("2.1.A", "2.1", "13º", percentual=doc(10, "13º"), base=("M2",)),
        ),
    )
    with pytest.raises(ErroDeCalculo, match="não existe ou ainda não foi calculada"):
        calcular_planilha([circular])


def test_planilha_recusa_aliquotas_de_100_por_cento_e_postos_repetidos():
    absurdo = replace(posto_servente(), tributos=(TributoPlanilha("ISS", doc(100, "ISS")),))
    with pytest.raises(ErroDeCalculo, match="menor que 100%"):
        calcular_planilha([absurdo])
    with pytest.raises(ErroDeCalculo, match="mesmo identificador"):
        calcular_planilha([posto_servente(), posto_servente()])
    with pytest.raises(ErroDeCalculo, match="Planilha sem postos"):
        calcular_planilha([])
    with pytest.raises(ErroDeCalculo, match="Não há posto"):
        calcular_planilha([posto_servente()]).posto("P99")


def test_planilha_sem_tributos_e_item_com_uma_unica_base():
    posto = PostoPlanilha(
        identificador="P01",
        funcao="Teste",
        quantidade=doc(2, "quantidade"),
        itens=(
            Item("1.A", "1", "Salário-base", valor=doc(1000, "salário")),
            Item("6.A", "6", "Custos indiretos", percentual=doc(10, "CI"), base=("M1",)),
        ),
    )
    r = calcular_planilha([posto])
    # 1.000 + 10% = 1.100,00 por empregado; 2 empregados = 2.200,00
    assert r.total_mensal == D("2200.00")
    conferir_memoria(r.memoria)


def test_valor_unitario_vezes_quantidade_por_mes():
    # Vale-alimentação de R$ 22,00 por dia × 20 dias = R$ 440,00: mesmo resultado do valor
    # mensal fixo de R$ 440,00, mas com as duas entradas e a multiplicação na memória.
    def com_va(item):
        base = posto_servente()
        return replace(base, itens=tuple(item if i.codigo == "2.3.A" else i for i in base.itens))

    por_dia = Item("2.3.A", "2.3", "Vale-alimentação", valor=doc("22", "VA por dia", 2, "cct.pdf"), multiplicador=doc(20, "dias de VA"))
    mensal = Item("2.3.A", "2.3", "Vale-alimentação", valor=doc("440", "VA"))
    r = calcular_planilha([com_va(por_dia)])
    assert r.posto("P01").modulos["M2.3"] == D("564")  # 440 + 124
    assert r.total_mensal == calcular_planilha([com_va(mensal)]).total_mensal

    conferir_memoria(r.memoria)
    linhas = {linha.codigo: linha for linha in r.memoria}
    assert linhas["P01/2.3.A.unit"].valor == D("22") and linhas["P01/2.3.A.unit"].origem.documento == "cct.pdf"
    assert linhas["P01/2.3.A.qtd"].valor == D("20")
    assert linhas["P01/2.3.A"].valor == D("440")
    assert linhas["P01/2.3.A"].origem.operandos == ("P01/2.3.A.unit", "P01/2.3.A.qtd")


def test_valor_unitario_vezes_quantidade_tambem_na_parcela_fixa_com_percentual():
    # Vale-transporte: 2 passagens de R$ 5,50 × 20 dias = 220,00, menos 6% do salário.
    base = posto_servente()
    vt = Item(
        "2.3.B", "2.3", "Vale-transporte", valor=doc("11", "VT por dia"), multiplicador=doc(20, "dias de VT"),
        percentual=doc("-6", "desconto do VT"), base=("1.A",), piso_zero=True,
    )  # fmt: skip
    r = calcular_planilha([replace(base, itens=tuple(vt if i.codigo == "2.3.B" else i for i in base.itens))])
    linhas = {linha.codigo: linha for linha in r.memoria}
    assert linhas["P01/2.3.B.fixo"].valor == D("220")
    assert linhas["P01/2.3.B.fixo"].origem.operandos == ("P01/2.3.B.unit", "P01/2.3.B.qtd")
    assert linhas["P01/2.3.B"].valor == D("124")
    assert r.total_mensal == D("42715.00")


@pytest.mark.parametrize(
    ("montar", "mensagem"),
    [
        (lambda: Item("5.A", "5", "x", percentual=doc(1, "p"), base=("M1",), multiplicador=doc(2, "q")), "sem valor unitário"),
        (lambda: Item("5.A", "5", "x", valor=doc(1, "v"), multiplicador=doc(0, "q")), "maior que zero"),
        (lambda: Item("5.A.unit", "5", "x", valor=doc(1, "v")), "reservado"),
        (lambda: Item("5.A.qtd", "5", "x", valor=doc(1, "v")), "reservado"),
    ],
)
def test_quantidade_por_mes_invalida_e_recusada(montar, mensagem):
    with pytest.raises(ErroDeCalculo, match=mensagem):
        montar()
