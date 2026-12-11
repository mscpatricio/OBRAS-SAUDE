"""Regra 2.2 — repactuação. Valores esperados calculados à mão, nos comentários."""

from dataclasses import replace
from datetime import date

import pytest

from app.motor.base import ErroDeCalculo, TipoOrigem, conferir_memoria, origens_primarias
from app.motor.planilha_in05 import Item, PostoPlanilha
from app.motor.repactuacao import Alteracao, Classificacao, Inclusao, aplicar_cct, calcular_repactuacao
from tests.motor.apoio import D, data_doc, data_premissa, doc, posto_servente

CCT = "cct-2026.pdf"


def cct(numero, campo, pagina=4):
    return doc(numero, campo, pagina, CCT)


ALTERACOES = (
    Alteracao("salario_base", valor=cct("1720", "piso do servente, cláusula 3ª")),
    Alteracao("vale_alimentacao", valor=cct("440", "vale-alimentação, cláusula 12ª", 7)),
)


def repactuar(postos=None, alteracoes=ALTERACOES, **datas):
    padrao = {
        "data_base_cct": data_doc(date(2026, 1, 1), "data-base", CCT),
        "data_provavel_aditivo": data_premissa(date(2026, 4, 1), "aditivo previsto para 01/04/2026"),
        "inicio_do_interregno": data_doc(date(2025, 1, 1), "data-base da CCT da proposta", "proposta.pdf"),
    }
    return calcular_repactuacao(
        postos=postos or [posto_servente()], alteracoes=alteracoes, **(padrao | datas)
    )


def test_repactuacao_simples_10_serventes():
    # Seção 7, caso 1: 10 serventes; piso de R$ 1.600,00 para R$ 1.720,00 (+7,5%);
    # vale-alimentação de R$ 400,00 para R$ 440,00; todo o resto constante.
    #
    # ANTES, por empregado (conta completa em test_planilha_in05.py):            4.271,50
    #
    # DEPOIS, por empregado:
    #   M1   = 1.720,00
    #   2.1  = 8,33% × 1.720 + 11,11% × 1.720 = 143,276 + 191,092          =   334,368
    #   2.2  = 36,80% × (1.720 + 334,368) = 0,368 × 2.054,368              =   756,007424
    #   2.3  = 440 + (220 − 6% × 1.720) = 440 + 116,80                     =   556,80
    #   M2   = 334,368 + 756,007424 + 556,80                               = 1.647,175424
    #   M3   = 4% × 1.720                                                  =    68,80
    #   M4   = 3% × (1.720 + 1.647,175424 + 68,80) = 0,03 × 3.435,975424   =   103,07926272
    #   M5   =                                                                  80,00
    #   M1 a M5                                                            = 3.619,05468672
    #   CI   = 5%                                                          =   180,952734336
    #   Lucro= 10% × 3.800,007421056                                       =   380,0007421056
    #   Custo sem tributos                                                 = 4.180,0081631616
    #   Preço = ÷ 0,9135 = 4.575,8162…                                     → 4.575,82
    #
    # Acréscimo por empregado = 4.575,82 − 4.271,50 = 304,32
    # Mensal (10 serventes) = 3.043,20 · anual = 36.518,40 · retroativo de 3 meses = 9.129,60
    r = repactuar()
    p = r.postos[0]

    assert p.custo_por_empregado_antes == D("4271.50")
    assert p.custo_por_empregado_depois == D("4575.82")
    assert p.acrescimo_por_empregado == D("304.32")
    assert r.planilha_depois.posto("P01").custo_sem_tributos == D("4180.0081631616")
    assert r.acrescimo_mensal == D("3043.20")
    assert r.acrescimo_anual == D("36518.40")
    assert r.meses_retroativos == 3
    assert r.retroativo == D("9129.60")
    # 3.043,20 ÷ 42.715,00 = 7,12443…%
    assert r.percentual.quantize(D("0.0001")) == D("7.1244")
    assert r.interregno_cumprido and r.data_minima_interregno == date(2026, 1, 1)
    assert r.alertas == ()


def test_so_variam_os_itens_da_cct_e_seus_reflexos():
    itens = {i.codigo: i for i in repactuar().postos[0].itens}

    assert itens["1.A"].classificacao is Classificacao.ALTERADO_CCT
    assert itens["2.3.A"].classificacao is Classificacao.ALTERADO_CCT
    assert (itens["2.3.A"].antes, itens["2.3.A"].depois, itens["2.3.A"].diferenca) == (400, 440, 40)
    # Reflexos: incidem sobre o salário com os percentuais da proposta.
    for codigo in ("2.1.A", "2.1.B", "2.2.A", "2.3.B", "3.A", "4.1.A", "6.A", "6.B", "T.ISS", "T.PIS", "T.COFINS"):
        assert itens[codigo].classificacao is Classificacao.REFLEXO, codigo
    assert itens["2.3.B"].diferenca == D("-7.20")  # vale-transporte: 6% de 120 a mais de desconto
    # Insumos não dependem da CCT: ficam como na proposta.
    assert itens["5.A"].classificacao is Classificacao.INALTERADO
    assert itens["5.A"].diferenca == 0


def test_memoria_da_repactuacao_aponta_para_a_cct_e_para_a_proposta():
    r = repactuar()
    conferir_memoria(r.memoria)
    folhas = origens_primarias(r.memoria, "ACRESCIMO_MENSAL")
    documentos = {linha.origem.documento for linha in folhas}
    assert documentos == {"planilha-proposta.pdf", CCT}
    piso_novo = next(linha for linha in folhas if linha.codigo == "DEPOIS:P01/1.A")
    assert (piso_novo.valor, piso_novo.origem.pagina, piso_novo.origem.campo) == (
        D("1720"),
        4,
        "piso do servente, cláusula 3ª",
    )
    # O retroativo depende também da premissa do analista sobre a data do aditivo.
    tipos = {linha.origem.tipo for linha in origens_primarias(r.memoria, "RETROATIVO")}
    assert tipos == {TipoOrigem.DOCUMENTO, TipoOrigem.PREMISSA}


def test_retroativo_com_mes_incompleto():
    # De 01/01/2026 a 16/04/2026: 3 meses completos + 15 dias = 3,5 meses.
    # 3.043,20 × 3,5 = 10.651,20
    r = repactuar(data_provavel_aditivo=data_premissa(date(2026, 4, 16), "aditivo em 16/04"))
    assert r.meses_retroativos == D("3.5")
    assert r.retroativo == D("10651.20")


def test_aditivo_antes_da_data_base_nao_tem_retroativo():
    r = repactuar(data_provavel_aditivo=data_premissa(date(2025, 12, 15), "aditivo antecipado"))
    assert r.meses_retroativos == 0 and r.retroativo == 0


def test_interregno_nao_cumprido_gera_alerta():
    # Proposta com data-base em 01/03/2025: o interregno só se cumpre em 01/03/2026.
    r = repactuar(inicio_do_interregno=data_doc(date(2025, 3, 1), "data-base da proposta", "proposta.pdf"))
    assert not r.interregno_cumprido
    assert r.data_minima_interregno == date(2026, 3, 1)
    assert "Interregno mínimo de 1 ano não cumprido" in r.alertas[0]
    assert r.acrescimo_mensal == D("3043.20")  # o número sai; a decisão é do analista


def test_alteracao_por_funcao_atinge_so_os_postos_daquela_funcao():
    encarregado = replace(posto_servente(salario="2400", quantidade=1, identificador="P02"), funcao="Encarregado")
    so_serventes = (Alteracao("salario_base", valor=cct("1720", "piso do servente"), funcoes=("Servente de limpeza",)),)
    r = repactuar(postos=[posto_servente(), encarregado], alteracoes=so_serventes)
    servente, chefe = r.postos
    assert servente.acrescimo_por_empregado > 0
    assert chefe.acrescimo_por_empregado == 0
    assert all(i.classificacao is Classificacao.INALTERADO for i in chefe.itens)


def test_beneficio_criado_pela_cct():
    # Posto mínimo: salário 1.000 + vale 200 = 1.200; custos indiretos 10% → 1.320,00.
    # A CCT cria auxílio-saúde de R$ 50,00: (1.250) × 1,10 = 1.375,00.
    # Acréscimo de 55,00 por empregado; 2 empregados → 110,00 por mês.
    posto = PostoPlanilha(
        identificador="P01",
        funcao="Recepcionista",
        quantidade=doc(2, "quantidade"),
        itens=(
            Item("1.A", "1", "Salário-base", valor=doc(1000, "salário"), chave="salario_base"),
            Item("2.3.A", "2.3", "Vale-alimentação", valor=doc(200, "vale")),
            Item("6.A", "6", "Custos indiretos", percentual=doc(10, "CI"), base=("M1", "M2")),
        ),
    )
    novo = Inclusao(Item("2.3.Z", "2.3", "Auxílio-saúde", valor=cct("50", "auxílio-saúde, cláusula 15ª", 9)))
    r = calcular_repactuacao(
        postos=[posto],
        alteracoes=(),
        inclusoes=(novo,),
        data_base_cct=data_doc(date(2026, 1, 1), "data-base", CCT),
        data_provavel_aditivo=data_premissa(date(2026, 2, 1), "aditivo em fevereiro"),
        inicio_do_interregno=data_doc(date(2025, 1, 1), "proposta", "proposta.pdf"),
    )
    assert r.acrescimo_mensal == D("110.00")
    assert r.retroativo == D("110.00")
    itens = {i.codigo: i for i in r.postos[0].itens}
    assert itens["2.3.Z"].classificacao is Classificacao.INCLUIDO_CCT
    assert (itens["2.3.Z"].antes, itens["2.3.Z"].depois) == (0, 50)
    assert itens["6.A"].classificacao is Classificacao.REFLEXO


def test_percentual_alterado_pela_cct():
    # A CCT eleva um adicional de 10% para 20% do salário: 1.000 + 20% = 1.200,00.
    posto = PostoPlanilha(
        identificador="P01",
        funcao="Copeira",
        quantidade=doc(1, "quantidade"),
        itens=(
            Item("1.A", "1", "Salário-base", valor=doc(1000, "salário")),
            Item("1.B", "1", "Adicional", percentual=doc(10, "adicional"), base=("1.A",), chave="adicional"),
        ),
    )
    r = repactuar(postos=[posto], alteracoes=(Alteracao("adicional", percentual=cct(20, "adicional")),))
    assert r.acrescimo_mensal == D("100.00")


def test_cct_que_reduz_custo_sai_com_sinal_negativo_e_alerta():
    r = repactuar(alteracoes=(Alteracao("vale_alimentacao", valor=cct("300", "vale-alimentação")),))
    assert r.acrescimo_mensal < 0
    assert "reduz o custo" in r.alertas[0]


def test_planilha_de_valor_zero_nao_tem_o_que_repactuar():
    vazio = PostoPlanilha(
        identificador="P01",
        funcao="Teste",
        quantidade=doc(1, "quantidade"),
        itens=(Item("1.A", "1", "Salário-base", valor=doc(0, "salário"), chave="salario_base"),),
    )
    with pytest.raises(ErroDeCalculo, match="valor mensal zero"):
        repactuar(postos=[vazio], alteracoes=(Alteracao("salario_base", valor=cct(10, "piso")),))


@pytest.mark.parametrize(
    ("alteracoes", "inclusoes", "mensagem"),
    [
        ((), (), "sem nenhuma alteração"),
        ((Alteracao("piso_inexistente", valor=cct(1, "x")),), (), "não atingiu nenhum item"),
        ((Alteracao("salario_base", valor=cct(1, "x"), funcoes=("Vigilante",)),), (), "não atingiu nenhum item"),
        ((Alteracao("salario_base", valor=cct(1, "x")), Alteracao("salario_base", valor=cct(2, "y"))), (), "mais de uma alteração"),
        ((Alteracao("salario_base", percentual=cct(1, "x")),), (), "só valor fixo"),
        ((Alteracao("ci", valor=cct(1, "x")),), (), "não mudam por CCT"),
        ((Alteracao("so_percentual", valor=cct(1, "x")),), (), "só percentual"),
        ((), (Inclusao(Item("9.Z", "6", "Taxa", valor=cct(1, "x"))),), "não inclui itens de custos indiretos"),
        ((), (Inclusao(Item("1.A", "1", "Outro", valor=cct(1, "x"))),), "já existe o item"),
        ((), (Inclusao(Item("2.3.Z", "2.3", "Auxílio", valor=cct(1, "x")), funcoes=("Vigilante",)),), "não atingiu nenhum posto"),
    ],
)
def test_alteracoes_invalidas_sao_recusadas(alteracoes, inclusoes, mensagem):
    posto = PostoPlanilha(
        identificador="P01",
        funcao="Servente de limpeza",
        quantidade=doc(1, "quantidade"),
        itens=(
            Item("1.A", "1", "Salário-base", valor=doc(1000, "salário"), chave="salario_base"),
            Item("2.1.A", "2.1", "13º", percentual=doc(8, "13º"), base=("M1",), chave="so_percentual"),
            Item("6.A", "6", "Custos indiretos", percentual=doc(5, "CI"), base=("M1",), chave="ci"),
        ),
    )
    with pytest.raises(ErroDeCalculo, match=mensagem):
        aplicar_cct([posto], alteracoes, inclusoes)


def test_alteracao_sem_chave_ou_sem_valor_e_recusada():
    with pytest.raises(ErroDeCalculo, match="sem a chave"):
        Alteracao("", valor=cct(1, "x"))
    with pytest.raises(ErroDeCalculo, match="informe o novo valor ou percentual"):
        Alteracao("salario_base")


def test_cct_que_fixa_o_valor_por_dia():
    # A CCT fixa o vale-alimentação em R$ 22,00 por dia; a proposta trazia R$ 400,00 por mês.
    # Com 20 dias por mês (premissa do analista): 22 × 20 = 440,00 — o mesmo caso de
    # test_repactuacao_simples_10_serventes, agora com a multiplicação na memória.
    por_dia = (
        ALTERACOES[0],
        Alteracao("vale_alimentacao", valor=cct("22", "vale-alimentação por dia, cláusula 12ª", 7), quantidade=doc(20, "dias de vale-alimentação por mês")),
    )
    r = repactuar(alteracoes=por_dia)
    assert r.acrescimo_mensal == repactuar().acrescimo_mensal
    linhas = {linha.codigo: linha for linha in r.memoria}
    assert linhas["ANTES:P01/2.3.A"].origem.tipo is TipoOrigem.DOCUMENTO  # proposta: valor mensal
    assert linhas["DEPOIS:P01/2.3.A"].origem.operandos == ("DEPOIS:P01/2.3.A.unit", "DEPOIS:P01/2.3.A.qtd")
    assert linhas["DEPOIS:P01/2.3.A.unit"].origem.documento == CCT
    folhas = {linha.codigo for linha in origens_primarias(r.memoria, "ACRESCIMO_MENSAL")}
    assert {"DEPOIS:P01/2.3.A.unit", "DEPOIS:P01/2.3.A.qtd"} <= folhas


def test_alteracao_de_percentual_preserva_a_quantidade_do_item_e_quantidade_exige_valor():
    base = posto_servente()
    vt = Item(
        "2.3.B", "2.3", "Vale-transporte", valor=doc("11", "VT por dia"), multiplicador=doc(20, "dias de VT"),
        percentual=doc("-6", "desconto do VT"), base=("1.A",), chave="vale_transporte", piso_zero=True,
    )  # fmt: skip
    posto = replace(base, itens=tuple(vt if i.codigo == "2.3.B" else i for i in base.itens))
    novos, _ = aplicar_cct([posto], [Alteracao("vale_transporte", percentual=cct("-5", "desconto do VT"))])
    alterado = next(i for i in novos[0].itens if i.codigo == "2.3.B")
    assert alterado.multiplicador == vt.multiplicador and alterado.percentual.valor == D("-5")
    with pytest.raises(ErroDeCalculo, match="quantidade por mês sem o valor unitário"):
        Alteracao("vale_transporte", percentual=cct("-5", "x"), quantidade=doc(20, "dias"))
