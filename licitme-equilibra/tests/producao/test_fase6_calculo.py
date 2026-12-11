"""Fase 6 — o cálculo da revisão 6x1 (P3) e da revisão tributária (P4), pelo serviço e pela tela.

O que se prova aqui: o cálculo só usa parâmetro da base curada conferido por uma pessoa; o
que o analista informa vira premissa com fonte; mudar a base curada envelhece o cálculo; e
resultado que não é acréscimo não segue para a redação. Todos os valores são FICTÍCIOS."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from app.base_curada import parametros as base_curada
from app.db.models import Posto
from app.dominio.enums import Escala, ParametroLegal, Produto, StatusCaso, Tributo
from app.motor import VERSAO_MOTOR
from app.servicos import calculo as servico_calculo
from app.servicos.calculo import ErroDeCalculoDoCaso
from tests.producao import apoio

D = Decimal
S = StatusCaso


def _caso(db, config, cliente, novo_orgao, analista, produto):
    return apoio.caso_em_calculo(db, config, cliente, novo_orgao, analista, documentos=apoio.DOCUMENTOS_SEM_CCT, produto=produto)


# ================================================================== 6x1 (P3): serviço


def test_6x1_o_calculo_guarda_entrada_saida_e_origem_de_cada_numero(db, caso_6x1_calculando, analista):
    caso = caso_6x1_calculando
    calculo = apoio.calcular_6x1(db, caso, analista)
    assert (calculo.modulo, calculo.versao_motor, calculo.autor_id) == ("dimensionamento_6x1", VERSAO_MOTOR, analista.id)
    resumo = calculo.saida_json["resumo"]
    assert (D(resumo["acrescimo_mensal"]), D(resumo["acrescimo_anual"]), D(resumo["custo_mensal_depois"])) == (D("8543.00"), D("102516.00"), D("51258.00"))
    assert (D(resumo["trabalhadores_antes"]), D(resumo["trabalhadores_depois"]), D(resumo["percentual"])) == (D(10), D(12), D(20))
    assert (resumo["data_referencia"], resumo["exigivel_desde"]) == ("2027-01-01", "2026-11-01")
    assert (caso.valor_pedido_mensal, caso.valor_pedido_anual) == (D("8543.00"), D("102516.00"))
    # entrada gravada: os documentos usados, com hash, e o que o analista informou
    assert {d["nome"] for d in calculo.entrada_json["documentos"].values()} == {"planilha_proposta.pdf", "contrato.pdf"}
    assert all(len(d["sha256"]) == 64 for d in calculo.entrada_json["documentos"].values())
    assert calculo.entrada_json["parametros"]["fonte_cobertura"] == "Termo de referência fictício, item 5.2"
    # rastreabilidade: planilha (documento + página), base curada (fonte + conferência) e premissa do analista
    origens = " | ".join(linha["origem"]["texto"] for linha in calculo.saida_json["memoria"])
    for trecho in ("planilha_proposta.pdf", apoio.FONTE_FICTICIA, "informado pelo analista — fonte: Termo de referência fictício, item 5.2"):
        assert trecho in origens, trecho
    # refazer o cálculo gravado dá o mesmo resultado, e não há pendência
    refeito = servico_calculo.refazer(calculo)
    assert (refeito.acrescimo_mensal, refeito.trabalhadores_depois) == (D("8543.00"), D(12))
    assert servico_calculo.pendencias_do_calculo(calculo, servico_calculo.ler_documentos(caso)) == []


def test_6x1_nao_calcula_com_jornada_que_ninguem_conferiu(db, config, cliente, novo_orgao, usuarios):
    analista = usuarios["analista"]
    caso = _caso(db, config, cliente, novo_orgao, analista, Produto.P3)
    with pytest.raises(ErroDeCalculoDoCaso, match="Não há faixa de jornada conferida na base curada"):
        servico_calculo.ler_documentos(caso)
    apoio.cadastrar_jornada(db, analista, conferir=False)
    with pytest.raises(ErroDeCalculoDoCaso) as erro:
        servico_calculo.ler_documentos(caso)
    mensagem = str(erro.value)
    assert "ainda não conferido na base curada" in mensagem and "jornada vigente desde 01/11/2026" in mensagem
    assert ParametroLegal.LIMITE_HORAS_EXTRAS_SEMANA.rotulo in mensagem and "Base curada → Jornada e parâmetros legais" in mensagem
    assert servico_calculo.ultimo_calculo(db, caso) is None


def test_6x1_carencia_exige_promulgacao_e_prazo_juntos(db, config, cliente, novo_orgao, usuarios):
    analista = usuarios["analista"]
    apoio.cadastrar_jornada(db, analista, com_carencia=False)
    promulgacao = base_curada.salvar_parametro(
        db, chave=ParametroLegal.PROMULGACAO_JORNADA, numero=None, data=apoio.PROMULGACAO_DE_TESTE, fonte=apoio.FONTE_FICTICIA, usuario=analista
    )
    base_curada.conferir_parametro(db, promulgacao, analista, apoio.HOJE)
    caso = _caso(db, config, cliente, novo_orgao, analista, Produto.P3)
    with pytest.raises(ErroDeCalculoDoCaso, match="exige os dois parâmetros na base curada"):
        servico_calculo.ler_documentos(caso)


def test_6x1_sem_carencia_vale_a_faixa_da_data_de_referencia(db, config, cliente, novo_orgao, usuarios):
    analista = usuarios["analista"]
    apoio.cadastrar_jornada(db, analista, com_carencia=False)
    caso = _caso(db, config, cliente, novo_orgao, analista, Produto.P3)
    calculo = apoio.calcular_6x1(db, caso, analista)
    assert calculo.saida_json["resumo"]["exigivel_desde"] is None  # sem prazo de adaptação, não há data própria do contrato
    assert D(calculo.saida_json["resumo"]["acrescimo_mensal"]) == D("8543.00")


@pytest.mark.parametrize(
    ("mudanca", "mensagem"),
    [
        ({"fonte_cobertura": "TR"}, "Informe de onde vêm os dados de cobertura dos postos"),
        ({"data_referencia": None}, "Informe a data de referência do dimensionamento."),
        ({"grupos": {"0": {"escala": ""}}}, "P01 \\(Servente de limpeza\\): escolha a escala do posto."),
        ({"grupos": {"0": {"postos": None}}}, "P01 \\(Servente de limpeza\\): informe postos de trabalho."),
        ({"grupos": {"0": {"dias": None}}}, "informe dias de cobertura por semana"),
        ({"grupos": {"0": {"trabalhadores": "2"}}}, "= 20, mas a planilha da proposta tem 10 empregado"),  # 10 postos × 2 ≠ 10 da planilha: quem confere é o motor
        ({"comparar_he": True, "he_fonte": "CCT fictícia, cláusula 12"}, "Cenário de horas extras: informe o adicional de hora extra"),
        ({"comparar_he": True}, "Informe de onde vêm os dados do cenário de horas extras"),
        (
            {"comparar_he": True, "he_fonte": "CCT fictícia, cláusula 12", "he_adicional": "50", "he_semanas": "4.345", "he_fator": "1.8"},
            "informe o valor da hora normal para o cenário de horas extras",
        ),
    ],
)
def test_6x1_o_que_falta_informar_impede_o_calculo(db, caso_6x1_calculando, analista, mudanca, mensagem):
    caso = caso_6x1_calculando
    parametros = apoio.parametros_6x1(servico_calculo.ler_documentos(caso))
    for chave, valor in mudanca.items():
        if chave == "grupos":
            for grupo, campos in valor.items():
                parametros["grupos"][grupo].update(campos)
        else:
            parametros[chave] = valor
    with pytest.raises(ErroDeCalculoDoCaso, match=mensagem):
        servico_calculo.calcular(db, caso, parametros, analista, apoio.HOJE)
    assert servico_calculo.ultimo_calculo(db, caso) is None


def test_6x1_cenario_de_horas_extras_exige_o_limite_conferido(db, config, cliente, novo_orgao, usuarios):
    analista = usuarios["analista"]
    apoio.cadastrar_jornada(db, analista, com_limite=False)
    caso = _caso(db, config, cliente, novo_orgao, analista, Produto.P3)
    with pytest.raises(ErroDeCalculoDoCaso, match="exige o limite semanal de horas extras conferido na base curada"):
        apoio.calcular_6x1(db, caso, analista, comparar_he=True)
    assert D(apoio.calcular_6x1(db, caso, analista).saida_json["resumo"]["acrescimo_mensal"]) == D("8543.00")  # sem o cenário, calcula


def test_6x1_horas_extras_so_sao_adotadas_quando_respeitam_a_jornada_e_custam_menos(db, caso_6x1_calculando, analista):
    caso = caso_6x1_calculando
    # posto 6x1 com cobertura em 6 dias: hora extra não resolve o sexto dia; fica a contratação
    linha = apoio.calcular_6x1(db, caso, analista, comparar_he=True).saida_json["linhas"][0]
    assert (linha["cenario_adotado"], linha["motivo_da_escolha"]) == ("contratacao", "horas_extras_nao_resolvem_os_dias_de_trabalho")
    assert linha["cenario_horas_extras"]["respeita_nova_jornada"] is False and D(linha["acrescimo_mensal"]) == D("8543.00")
    # o mesmo posto já em 5x2, cobrindo 44 h em 5 dias: 4 h extras por semana cabem no limite e custam menos
    parametros = apoio.parametros_6x1(servico_calculo.ler_documentos(caso), comparar_he=True)
    parametros["grupos"]["0"].update(escala="5x2", dias="5")
    calculo = servico_calculo.calcular(db, caso, parametros, analista, apoio.HOJE)
    linha = calculo.saida_json["linhas"][0]
    assert linha["cenario_adotado"] == "horas_extras" and linha["cenario_horas_extras"]["respeita_nova_jornada"] is True
    assert (D(linha["custo_contratacao"]), D(linha["cenario_horas_extras"]["custo_mensal"]), D(linha["acrescimo_mensal"])) == (
        D("4271.50"), D("3519.45"), D("3519.45"),
    )  # fmt: skip
    resumo = calculo.saida_json["resumo"]
    assert (D(resumo["acrescimo_mensal"]), D(resumo["trabalhadores_depois"])) == (D("3519.45"), D(10))  # hora extra não contrata ninguém
    assert caso.valor_pedido_mensal == D("3519.45")
    origens = " | ".join(m["origem"]["texto"] for m in calculo.saida_json["memoria"])
    assert "informado pelo analista — fonte: Convenção coletiva fictícia, cláusula 12" in origens
    assert ParametroLegal.LIMITE_HORAS_EXTRAS_SEMANA.rotulo in origens


@pytest.mark.parametrize(("escala", "referencia"), [("12x36", apoio.REFERENCIA_6X1), ("6x1", date(2026, 10, 1))])
def test_6x1_sem_impacto_nao_ha_o_que_pedir(db, caso_6x1_calculando, analista, escala, referencia):
    """Escala fora do alcance da mudança, ou data de referência anterior à exigibilidade: o
    resultado é zero, fica registrado e o caso não segue para a redação."""
    caso = caso_6x1_calculando
    parametros = apoio.parametros_6x1(servico_calculo.ler_documentos(caso))
    parametros["grupos"]["0"]["escala"] = escala
    parametros["data_referencia"] = referencia.isoformat()
    calculo = servico_calculo.calcular(db, caso, parametros, analista, apoio.HOJE)
    assert D(calculo.saida_json["resumo"]["acrescimo_mensal"]) == 0 and calculo.saida_json["linhas"][0]["motivo"]
    assert caso.valor_pedido_mensal == 0
    faltas = servico_calculo.pendencias_do_calculo(calculo, servico_calculo.ler_documentos(caso))
    assert faltas == ["O resultado não é um acréscimo: nenhum posto tem impacto na data de referência, e não há o que pedir."]
    with pytest.raises(ErroDeCalculoDoCaso, match="O cálculo não pode ser concluído"):
        servico_calculo.concluir_calculo(db, caso, analista, apoio.HOJE)
    assert caso.status is S.CALCULANDO


def test_6x1_mudar_a_base_curada_envelhece_o_calculo(db, caso_6x1_calculado, usuarios):
    caso, analista = caso_6x1_calculado, usuarios["analista"]
    calculo = servico_calculo.ultimo_calculo(db, caso)
    assert servico_calculo.pendencias_do_calculo(calculo, servico_calculo.ler_documentos(caso)) == []
    # alguém corrige a fonte do limite de horas extras e confere de novo: o cálculo gravado não vale mais
    limite = base_curada.parametros(db)[ParametroLegal.LIMITE_HORAS_EXTRAS_SEMANA]
    base_curada.salvar_parametro(
        db, chave=ParametroLegal.LIMITE_HORAS_EXTRAS_SEMANA, numero=D("8"), data=None, fonte="Outra fonte fictícia, de teste", usuario=analista
    )
    with pytest.raises(ErroDeCalculoDoCaso, match="ainda não conferido na base curada"):  # alterado e não conferido: nem lê
        servico_calculo.concluir_calculo(db, caso, analista, apoio.HOJE)
    base_curada.conferir_parametro(db, limite, usuarios["admin"], apoio.HOJE)
    faltas = servico_calculo.pendencias_do_calculo(calculo, servico_calculo.ler_documentos(caso))
    assert faltas == ["Os documentos ou os parâmetros da base curada mudaram depois do cálculo: calcule de novo."]
    with pytest.raises(ErroDeCalculoDoCaso, match="calcule de novo"):
        servico_calculo.concluir_calculo(db, caso, analista, apoio.HOJE)
    apoio.calcular_6x1(db, caso, analista)
    servico_calculo.concluir_calculo(db, caso, analista, apoio.HOJE)
    assert caso.status is S.REDIGINDO


def test_6x1_a_tela_sugere_escala_e_cobertura_do_cadastro_do_contrato(db, caso_6x1_calculando):
    caso = caso_6x1_calculando
    assert servico_calculo.parametros_propostos(servico_calculo.ler_documentos(caso))["grupos"]["0"]["escala"] is None
    db.add(
        Posto(
            contrato_id=caso.contrato_id, funcao="  servente de LIMPEZA ", quantidade=10, jornada_semanal=D("44"), escala=Escala("6x1"),
            dias_cobertura_semana=6, horas_cobertura_semana=D("44.00"), salario_base=D("1600.00"),
        )  # fmt: skip
    )
    db.commit()
    db.refresh(caso.contrato)
    proposto = servico_calculo.parametros_propostos(servico_calculo.ler_documentos(caso))["grupos"]["0"]
    assert (proposto["escala"], proposto["horas"], proposto["dias"]) == ("6x1", "44", "6")
    assert proposto["postos"] is None and proposto["trabalhadores"] is None  # isso o analista informa, com a fonte


# ================================================================== 6x1 (P3): tela


def test_6x1_tela_mostra_a_base_curada_calcula_e_reaproveita_o_que_foi_informado(navegador, db, caso_6x1_calculando):
    caso = caso_6x1_calculando
    n = navegador("analista")
    tela = n.get(f"/casos/{caso.id}/calculo").text
    for trecho in (
        "Dimensionamento dos postos (6x1)", "Jornada na base curada", "01/11/2026", apoio.FONTE_FICTICIA, "Servente de limpeza",
        "prazo de adaptação dos terceirizados", "Limite de horas extras", "nenhum número desta tela vem da IA",
    ):  # fmt: skip
        assert trecho in tela, trecho
    assert "Resultado do motor" not in tela and "Concluir o cálculo" not in tela
    resposta = n.post(f"/casos/{caso.id}/calculo", apoio.formulario_6x1(servico_calculo.ler_documentos(caso)))
    assert resposta.status_code == 303 and resposta.headers["location"] == f"/casos/{caso.id}/calculo#resultado"
    tela = n.get(f"/casos/{caso.id}/calculo").text
    for trecho in (
        "Resultado do motor", "8.543,00", "102.516,00", "51.258,00", "6x1 → 5x2", "Com impacto: ", "exigível para o contrato desde",
        "Concluir o cálculo e ir para a redação", "Calcular de novo",
        'value="Termo de referência fictício, item 5.2"', 'value="2027-01-01"',  # o que o analista informou volta na tela
    ):  # fmt: skip
        assert trecho in tela, trecho
    detalhe = n.get(f"/casos/{caso.id}").text
    assert "R$ 8.543,00" in detalhe and f"/casos/{caso.id}/calculo" in detalhe


def test_6x1_tela_com_cenario_de_horas_extras(navegador, db, caso_6x1_calculando):
    caso = caso_6x1_calculando
    n = navegador("analista")
    form = apoio.formulario_6x1(servico_calculo.ler_documentos(caso), comparar_he=True)
    assert n.post(f"/casos/{caso.id}/calculo", form).status_code == 303
    calculo = servico_calculo.ultimo_calculo(db, caso)
    assert calculo.entrada_json["parametros"]["he_semanas"] == "4.345" and calculo.entrada_json["parametros"]["grupos"]["0"]["hora_normal"] == "7.50"
    tela = n.get(f"/casos/{caso.id}/calculo").text
    assert "contratação R$ 8.543,00 × horas extras R$ 3.519,45" in tela and 'value="4,345"' in tela and "checked" in tela


def test_6x1_erro_na_tela_devolve_o_que_foi_digitado(navegador, db, caso_6x1_calculando):
    caso = caso_6x1_calculando
    n = navegador("analista")
    form = apoio.formulario_6x1(servico_calculo.ler_documentos(caso))
    resposta = n.post(f"/casos/{caso.id}/calculo", {**form, "fonte_cobertura": "TR"})
    assert resposta.status_code == 422 and "Informe de onde vêm os dados de cobertura dos postos" in resposta.text
    assert 'value="2027-01-01"' in resposta.text and 'value="44"' in resposta.text
    resposta = n.post(f"/casos/{caso.id}/calculo", {**form, "postos_0": "dez"})
    assert resposta.status_code == 422 and "postos de trabalho" in resposta.text
    resposta = n.post(f"/casos/{caso.id}/calculo", {**form, "trabalhadores_0": "2"})
    assert resposta.status_code == 422 and "mas a planilha da proposta tem 10 empregado" in resposta.text  # a conferência com a planilha é do motor
    assert servico_calculo.ultimo_calculo(db, caso) is None


def test_6x1_tela_sem_base_curada_conferida_diz_o_que_falta(navegador, db, config, cliente, novo_orgao, usuarios):
    caso = _caso(db, config, cliente, novo_orgao, usuarios["analista"], Produto.P3)
    n = navegador("analista")
    tela = n.get(f"/casos/{caso.id}/calculo").text
    assert "O cálculo ainda não pode ser montado." in tela and "Não há faixa de jornada conferida na base curada" in tela
    assert 'href="/jornada"' in tela and 'name="fonte_cobertura"' not in tela
    resposta = n.post(f"/casos/{caso.id}/calculo", {"fonte_cobertura": "Termo de referência"})
    assert resposta.status_code == 422 and "Não há faixa de jornada conferida" in resposta.text


def test_6x1_resultado_sem_impacto_nao_oferece_concluir(navegador, db, caso_6x1_calculando):
    caso = caso_6x1_calculando
    n = navegador("analista")
    form = apoio.formulario_6x1(servico_calculo.ler_documentos(caso)) | {"escala_0": "12x36"}
    assert n.post(f"/casos/{caso.id}/calculo", form).status_code == 303
    tela = n.get(f"/casos/{caso.id}/calculo").text
    assert "O cálculo não pode ser concluído:" in tela and "não há o que pedir" in tela
    assert "Concluir o cálculo e ir para a redação" not in tela and "Calcular de novo" in tela
    n.post(f"/casos/{caso.id}/calculo/concluir")  # forçar pela URL também não passa
    db.refresh(caso)
    assert caso.status is S.CALCULANDO
    assert "O cálculo não pode ser concluído" in n.get(f"/casos/{caso.id}/calculo").text


# ================================================================== tributário (P4): serviço


def test_tributario_o_calculo_guarda_entrada_saida_e_origem_de_cada_numero(db, caso_tributario_calculando, analista):
    caso = caso_tributario_calculando
    leitura = servico_calculo.ler_documentos(caso)
    assert (leitura.anos, leitura.municipios, leitura.aguardando, leitura.ignorados) == ([2027], [], 0, [])
    assert {t.value: D(campo.valor) for t, campo in leitura.aliquotas.items()} == {"ISS": D("5"), "PIS": D("0.65"), "COFINS": D("3")}
    calculo = apoio.calcular_tributario(db, caso, analista)
    assert (calculo.modulo, calculo.versao_motor) == ("tributario", VERSAO_MOTOR)
    r = calculo.saida_json["resumo"]
    esperado = {
        "base": "42715.00", "carga_antes": "3694.85", "debito_depois": "6407.25", "base_de_credito": "800.00", "credito": "80.00",
        "carga_depois": "6327.25", "ajuste_mensal": "2632.40", "ajuste_anual": "31588.80", "base_ajustada": "45347.40",
    }  # fmt: skip
    assert {campo: D(r[campo]) for campo in esperado} == {campo: D(valor) for campo, valor in esperado.items()}
    assert (r["ano_referencia"], r["sentido"]) == (2027, "acrescimo")
    assert (caso.valor_pedido_mensal, caso.valor_pedido_anual) == (D("2632.40"), D("31588.80"))
    # só "Uniformes e materiais" (módulo 5) entra como insumo tributado na proposta da tela
    assert [c["descricao"] for c in calculo.saida_json["componentes"] if c["natureza"] == "insumo_tributado"] == ["Uniformes e materiais"]
    origens = " | ".join(linha["origem"]["texto"] for linha in calculo.saida_json["memoria"])
    for trecho in ("planilha_proposta.pdf", apoio.FONTE_FICTICIA, "CBS de 2027"):
        assert trecho in origens, trecho
    refeito = servico_calculo.refazer(calculo)
    assert refeito.ajuste_mensal == D("2632.40")
    assert servico_calculo.pendencias_do_calculo(calculo, servico_calculo.ler_documentos(caso)) == []


def test_tributario_so_usa_aliquota_conferida_e_do_ano_escolhido(db, config, cliente, novo_orgao, usuarios):
    analista = usuarios["analista"]
    caso = _caso(db, config, cliente, novo_orgao, analista, Produto.P4)
    leitura = servico_calculo.ler_documentos(caso)
    with pytest.raises(ErroDeCalculoDoCaso, match="Escolha o ano de referência das alíquotas."):
        servico_calculo.calcular(db, caso, servico_calculo.parametros_propostos(leitura), analista, apoio.HOJE)
    with pytest.raises(ErroDeCalculoDoCaso, match="Não há alíquota conferida para 2027 na base curada \\(Base curada → Alíquotas tributárias\\)\\.$"):
        apoio.calcular_tributario(db, caso, analista)
    pendentes = apoio.cadastrar_aliquotas(db, analista, conferir=False)
    with pytest.raises(ErroDeCalculoDoCaso, match="Há alíquota cadastrada aguardando conferência."):
        apoio.calcular_tributario(db, caso, analista)
    # conferidas só quatro das cinco: o motor recusa o ano incompleto
    for aliquota in pendentes[:-1]:
        base_curada.conferir_aliquota(db, aliquota, usuarios["admin"], apoio.HOJE)
    with pytest.raises(ErroDeCalculoDoCaso, match="IBS"):
        apoio.calcular_tributario(db, caso, analista)
    base_curada.conferir_aliquota(db, pendentes[-1], usuarios["admin"], apoio.HOJE)
    assert D(apoio.calcular_tributario(db, caso, analista).saida_json["resumo"]["ajuste_mensal"]) == D("2632.40")
    assert servico_calculo.ler_documentos(caso).aguardando == 0


def test_tributario_aliquota_do_municipio_prevalece_sobre_a_geral(db, caso_tributario_calculando, usuarios):
    caso, analista = caso_tributario_calculando, usuarios["analista"]
    local = base_curada.salvar_aliquota(
        db, None, tributo=Tributo.ISS, ano=apoio.ANO_TRIBUTARIO, valor=D("2"), municipio="Macapá-AP", observacao="", fonte=apoio.FONTE_FICTICIA, usuario=analista
    )
    base_curada.conferir_aliquota(db, local, analista, apoio.HOJE)
    leitura = servico_calculo.ler_documentos(caso)
    assert leitura.municipios == ["Macapá-AP"]
    parametros = apoio.parametros_tributario(leitura) | {"municipio": "Santana-AP"}
    with pytest.raises(ErroDeCalculoDoCaso, match="Não há alíquota conferida para o município “Santana-AP”"):
        servico_calculo.calcular(db, caso, parametros, analista, apoio.HOJE)
    calculo = servico_calculo.calcular(db, caso, apoio.parametros_tributario(leitura) | {"municipio": "macapá-ap"}, analista, apoio.HOJE)
    r = calculo.saida_json["resumo"]
    # ISS 2 + CBS 9 + IBS 1 = 12% de 42.715,00 = 5.125,80; menos o crédito de 80,00
    assert (D(r["aliquota_depois"]), D(r["debito_depois"]), D(r["carga_depois"]), D(r["ajuste_mensal"])) == (D(12), D("5125.80"), D("5045.80"), D("1350.95"))
    assert "ISS de 2027 (Macapá-AP)" in " | ".join(m["origem"]["texto"] for m in calculo.saida_json["memoria"])
    # sem município, continua valendo a alíquota geral
    assert D(apoio.calcular_tributario(db, caso, analista).saida_json["resumo"]["ajuste_mensal"]) == D("2632.40")


def test_tributario_a_natureza_das_rubricas_e_do_analista_e_muda_o_credito(db, caso_tributario_calculando, analista):
    caso = caso_tributario_calculando
    leitura = servico_calculo.ler_documentos(caso)
    por_descricao = {c.descricao: c.chave for c in leitura.componentes}
    parametros = apoio.parametros_tributario(leitura)
    assert parametros["naturezas"][por_descricao["Uniformes e materiais"]] == "insumo_tributado"
    assert parametros["naturezas"][por_descricao["Salário-base"]] == "folha" and parametros["naturezas"][por_descricao["Lucro"]] == "outro"
    # o analista entende que "Uniformes e materiais" não gera crédito: a carga nova fica inteira
    parametros["naturezas"][por_descricao["Uniformes e materiais"]] = "outro"
    r = servico_calculo.calcular(db, caso, parametros, analista, apoio.HOJE).saida_json["resumo"]
    assert (D(r["base_de_credito"]), D(r["credito"]), D(r["ajuste_mensal"])) == (0, 0, D("2712.40"))
    parametros["naturezas"][por_descricao["Lucro"]] = ""
    with pytest.raises(ErroDeCalculoDoCaso, match="P01 6.B Lucro: escolha a natureza do custo."):
        servico_calculo.calcular(db, caso, parametros, analista, apoio.HOJE)


@pytest.mark.parametrize(
    ("aliquotas", "ajuste", "pendencia"),
    [
        ((("ISS", "2"), ("PIS", "0"), ("COFINS", "0"), ("CBS", "1"), ("IBS", "1")), "-2002.25", "O resultado é uma redução de preço"),
        ((("ISS", "8.65"), ("PIS", "0"), ("COFINS", "0"), ("CBS", "0"), ("IBS", "0")), "0.00", "O resultado é neutro"),
    ],
)
def test_tributario_reducao_ou_resultado_neutro_nao_segue_para_a_redacao(db, config, cliente, novo_orgao, usuarios, aliquotas, ajuste, pendencia):
    """O motor mostra o resultado como ele é. O sistema não redige pedido de acréscimo sem acréscimo."""
    analista = usuarios["analista"]
    apoio.cadastrar_aliquotas(db, analista, aliquotas=[(Tributo(t), v) for t, v in aliquotas])
    caso = _caso(db, config, cliente, novo_orgao, analista, Produto.P4)
    calculo = apoio.calcular_tributario(db, caso, analista)
    assert D(calculo.saida_json["resumo"]["ajuste_mensal"]) == D(ajuste)
    faltas = servico_calculo.pendencias_do_calculo(calculo, servico_calculo.ler_documentos(caso))
    assert len(faltas) == 1 and faltas[0].startswith(pendencia)
    with pytest.raises(ErroDeCalculoDoCaso, match="O cálculo não pode ser concluído"):
        servico_calculo.concluir_calculo(db, caso, analista, apoio.HOJE)
    assert caso.status is S.CALCULANDO


def test_tributario_mudar_qualquer_aliquota_conferida_envelhece_o_calculo(db, caso_tributario_calculado, usuarios):
    caso, analista = caso_tributario_calculado, usuarios["analista"]
    calculo = servico_calculo.ultimo_calculo(db, caso)
    # entra na base a alíquota de outro ano: a tabela conferida mudou, o cálculo precisa ser refeito
    apoio.cadastrar_aliquotas(db, analista, ano=2028, aliquotas=((Tributo.CBS, "9.3"),))
    faltas = servico_calculo.pendencias_do_calculo(calculo, servico_calculo.ler_documentos(caso))
    assert faltas == ["Os documentos ou os parâmetros da base curada mudaram depois do cálculo: calcule de novo."]
    with pytest.raises(ErroDeCalculoDoCaso, match="calcule de novo"):
        servico_calculo.concluir_calculo(db, caso, analista, apoio.HOJE)
    apoio.calcular_tributario(db, caso, analista)
    servico_calculo.concluir_calculo(db, caso, analista, apoio.HOJE)
    assert caso.status is S.REDIGINDO


# ================================================================== tributário (P4): tela


def test_tributario_tela_mostra_a_proposta_calcula_e_reaproveita(navegador, db, caso_tributario_calculando):
    caso = caso_tributario_calculando
    n = navegador("analista")
    tela = n.get(f"/casos/{caso.id}/calculo").text
    for trecho in (
        "Cálculo da revisão tributária", "R$ 42.715,00", "ISS", "0,65%", "Ano de referência", '<option value="2027"', "Alíquotas gerais",
        "Uniformes e materiais", "Insumo tributado (materiais, equipamentos, serviços) — gera crédito", "nenhum número desta tela vem da IA",
    ):  # fmt: skip
        assert trecho in tela, trecho
    assert "Resultado do motor" not in tela
    resposta = n.post(f"/casos/{caso.id}/calculo", apoio.formulario_tributario(servico_calculo.ler_documentos(caso)))
    assert resposta.status_code == 303 and resposta.headers["location"] == f"/casos/{caso.id}/calculo#resultado"
    tela = n.get(f"/casos/{caso.id}/calculo").text
    for trecho in (
        "Resultado do motor", "2.632,40", "31.588,80", "45.347,40", "8,65% → 14,81%", "6.407,25", "6.327,25", "Crédito de CBS e IBS (10%)",
        "Concluir o cálculo e ir para a redação", '<option value="2027" selected',
    ):  # fmt: skip
        assert trecho in tela, trecho
    assert "R$ 2.632,40" in n.get(f"/casos/{caso.id}").text


def test_tributario_erros_na_tela(navegador, db, caso_tributario_calculando):
    caso = caso_tributario_calculando
    n = navegador("analista")
    form = apoio.formulario_tributario(servico_calculo.ler_documentos(caso))
    resposta = n.post(f"/casos/{caso.id}/calculo", {**form, "ano_referencia": ""})
    assert resposta.status_code == 422 and "Escolha o ano de referência das alíquotas." in resposta.text
    resposta = n.post(f"/casos/{caso.id}/calculo", {**form, "ano_referencia": "2031"})
    assert resposta.status_code == 422 and "Não há alíquota conferida para 2031" in resposta.text
    # a natureza escolhida continua marcada na volta
    resposta = n.post(f"/casos/{caso.id}/calculo", {**form, "ano_referencia": "", "natureza_0_8": "outro"})
    assert resposta.status_code == 422 and '<option value="outro" selected' in resposta.text.split('id="natureza_0_8"')[1].split("</select>")[0]
    assert servico_calculo.ultimo_calculo(db, caso) is None


def test_tributario_tela_sem_aliquota_conferida_aponta_a_base_curada(navegador, db, config, cliente, novo_orgao, usuarios):
    analista = usuarios["analista"]
    apoio.cadastrar_aliquotas(db, analista, conferir=False)
    caso = _caso(db, config, cliente, novo_orgao, analista, Produto.P4)
    tela = navegador("analista").get(f"/casos/{caso.id}/calculo").text
    assert "Não há alíquota conferida na base curada" in tela and "5 aguardando conferência" in tela and 'href="/aliquotas"' in tela
    assert 'name="ano_referencia"' not in tela


def test_tributario_reducao_aparece_na_tela_e_nao_oferece_concluir(navegador, db, config, cliente, novo_orgao, usuarios):
    analista = usuarios["analista"]
    apoio.cadastrar_aliquotas(db, analista, aliquotas=((Tributo.ISS, "2"), (Tributo.PIS, "0"), (Tributo.COFINS, "0"), (Tributo.CBS, "1"), (Tributo.IBS, "1")))
    caso = _caso(db, config, cliente, novo_orgao, analista, Produto.P4)
    n = navegador("analista")
    assert n.post(f"/casos/{caso.id}/calculo", apoio.formulario_tributario(servico_calculo.ler_documentos(caso))).status_code == 303
    tela = n.get(f"/casos/{caso.id}/calculo").text
    assert "O resultado é uma redução de preço" in tela and "Concluir o cálculo e ir para a redação" not in tela
    n.post(f"/casos/{caso.id}/calculo/concluir")
    db.refresh(caso)
    assert caso.status is S.CALCULANDO


# ================================================================== perfis e etapas


@pytest.mark.parametrize("fixture", ["caso_6x1_calculando", "caso_tributario_calculando"])
def test_comercial_e_financeiro_nao_calculam_p3_nem_p4(request, navegador, fixture):
    caso = request.getfixturevalue(fixture)
    for perfil in ("comercial", "financeiro"):
        n = navegador(perfil)
        assert n.get(f"/casos/{caso.id}/calculo").status_code == 403
        assert n.post(f"/casos/{caso.id}/calculo", {}).status_code == 403


@pytest.mark.parametrize("fixture", ["caso_6x1_calculado", "caso_tributario_calculado"])
def test_depois_de_concluido_o_calculo_fica_so_para_leitura(request, navegador, db, analista, fixture):
    caso = request.getfixturevalue(fixture)
    servico_calculo.concluir_calculo(db, caso, analista, apoio.HOJE)
    n = navegador("analista")
    tela = n.get(f"/casos/{caso.id}/calculo").text
    assert "Resultado do motor" in tela and "Calcular de novo" not in tela and '<fieldset class="min-w-0" disabled>' in tela
    resposta = n.post(f"/casos/{caso.id}/calculo", {})
    assert resposta.status_code == 422 and "O caso não está na etapa de cálculo." in resposta.text


# ================================================================== leitura da planilha: casos de borda


def _planilha(caso):
    from app.dominio.enums import TipoDocumento

    return next(d for d in caso.documentos if d.tipo is TipoDocumento.PLANILHA_PROPOSTA)


def _mudar_planilha(db, caso, mudar) -> None:
    """Altera a estrutura extraída da planilha (o JSON é regravado inteiro para o banco notar)."""
    import copy

    planilha = _planilha(caso)
    estrutura = copy.deepcopy(planilha.extraido_json)
    mudar(estrutura)
    planilha.extraido_json = estrutura
    db.commit()


def test_tributario_tributo_fora_da_carga_anterior_e_avisado_e_nao_entra_na_conta(navegador, db, caso_tributario_calculando, analista):
    caso = caso_tributario_calculando
    _mudar_planilha(db, caso, lambda e: e["postos"][0]["tributos"].append({"nome": "CPRB"}))
    leitura = servico_calculo.ler_documentos(caso)
    assert leitura.ignorados == ["CPRB"] and set(leitura.aliquotas) == {Tributo.ISS, Tributo.PIS, Tributo.COFINS}
    calculo = apoio.calcular_tributario(db, caso, analista)
    assert calculo.saida_json["conferencia"] == [{"tipo": "tributo_ignorado", "nome": "CPRB"}]
    assert D(calculo.saida_json["resumo"]["ajuste_mensal"]) == D("2632.40")  # a conta não muda
    tela = navegador("analista").get(f"/casos/{caso.id}/calculo").text
    assert "A planilha traz também CPRB" in tela and "A planilha traz o tributo “CPRB”" in tela
    # na auditoria vira alerta para o analista, não bloqueio
    from app.auditor import checagens

    achados = checagens._somas_do_tributario(caso, calculo, servico_calculo.refazer(calculo))
    assert [(a["gravidade"], a["codigo"]) for a in achados] == [(checagens.ALERTA, "conferencia")] and "CPRB" in achados[0]["titulo"]


def test_tributario_planilha_sem_iss_pis_ou_cofins_nao_calcula(db, caso_tributario_calculando):
    caso = caso_tributario_calculando

    def trocar(estrutura):
        tributos = estrutura["postos"][0]["tributos"]
        next(t for t in tributos if t["nome"].upper().startswith("COFINS"))["nome"] = "Contribuição diversa"

    _mudar_planilha(db, caso, trocar)
    with pytest.raises(ErroDeCalculoDoCaso, match="não traz a alíquota de: COFINS"):
        servico_calculo.ler_documentos(caso)


@pytest.mark.parametrize("fixture", ["caso_6x1_calculando", "caso_tributario_calculando"])
def test_planilha_sem_postos_ou_sem_rubricas_nao_calcula(request, db, fixture):
    caso = request.getfixturevalue(fixture)
    if fixture == "caso_tributario_calculando":
        _mudar_planilha(db, caso, lambda e: e["postos"][0].update(rubricas=[]))
        with pytest.raises(ErroDeCalculoDoCaso, match="a planilha não tem rubricas extraídas"):
            servico_calculo.ler_documentos(caso)
    _mudar_planilha(db, caso, lambda e: e.update(postos=[]))
    with pytest.raises(ErroDeCalculoDoCaso, match="não tem postos extraídos"):
        servico_calculo.ler_documentos(caso)


def test_tributario_aliquotas_diferentes_entre_postos_nao_calculam(db, caso_tributario_calculando):
    """O cálculo usa uma alíquota por tributo para o contrato inteiro; postos com ISS diferente pedem casos separados."""
    import copy

    from app.db.models import CampoExtraido

    caso = caso_tributario_calculando
    planilha = _planilha(caso)
    agora = next(c.validado_em for c in planilha.campos if c.validado_em is not None)
    _mudar_planilha(db, caso, lambda e: e["postos"].append(copy.deepcopy(e["postos"][0]) | {"funcao": "Encarregado"}))
    for campo in [c for c in planilha.campos if c.campo.startswith("postos[0].")]:
        novo = campo.campo.replace("postos[0].", "postos[1].", 1)
        valor = "2.00" if "tributos" in novo and campo.valor == "5.00" else campo.valor
        db.add(
            CampoExtraido(
                documento_id=planilha.id, campo=novo, grupo="Posto 2", rotulo=campo.rotulo, tipo_dado=campo.tipo_dado, ordem=campo.ordem,
                valor=valor, valor_original=valor, pagina=campo.pagina, trecho_origem=campo.trecho_origem, confianca=campo.confianca,
                validado_por=caso.analista_id, validado_em=agora,
            )
        )  # fmt: skip
    db.commit()
    db.refresh(planilha)
    with pytest.raises(ErroDeCalculoDoCaso, match="alíquotas diferentes de ISS entre os postos"):
        servico_calculo.ler_documentos(caso)
