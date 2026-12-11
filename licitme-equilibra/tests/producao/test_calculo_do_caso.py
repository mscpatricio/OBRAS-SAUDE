"""O cálculo do caso: campos validados + parâmetros do analista → motor → `calculos`.

Regra 1 do roteiro: todo número sai do motor. Aqui se prova que o serviço só monta a entrada
(com a origem de cada número) e grava o que o motor devolveu."""

from __future__ import annotations

from decimal import Decimal

import pytest
from sqlalchemy import select

from app.db.models import Calculo, Evento
from app.dominio.enums import Produto, StatusCaso
from app.motor import VERSAO_MOTOR
from app.servicos import calculo as servico
from app.servicos.casos import CasoSuspenso, ErroDeCaso, abrir_caso
from tests.producao import apoio

S = StatusCaso


def test_leitura_dos_documentos_propoe_a_forma_de_cada_rubrica(caso_calculando):
    leitura = servico.ler_documentos(caso_calculando)
    assert [p.funcao for p in leitura.postos] == ["Servente de limpeza"]
    assert len(leitura.rubricas) == len(leitura.incidencias) > 5
    proposto = servico.parametros_propostos(leitura)
    # o que a CCT altera e as datas ficam em branco: quem diz é o analista
    assert all(item["cct_campo"] is None for item in proposto["itens"].values())
    assert proposto["data_provavel_aditivo"] is None and proposto["interregno_fonte"] == "contrato"
    assert {c.rotulo for c in leitura.opcoes_cct} >= {"Vale-alimentação", "Piso · Servente de limpeza — Piso salarial"}


def test_calculo_do_exemplo_grava_entrada_saida_e_versao(db, caso_calculando, analista):
    calculo = apoio.calcular_exemplo(db, caso_calculando, analista)
    resumo = calculo.saida_json["resumo"]
    assert Decimal(resumo["acrescimo_mensal"]) == Decimal("3043.20")
    assert Decimal(resumo["acrescimo_anual"]) == Decimal("36518.40")
    assert Decimal(resumo["total_mensal_antes"]) == Decimal("42715.00")
    assert Decimal(resumo["total_mensal_depois"]) == Decimal("45758.20")
    assert Decimal(resumo["retroativo"]) == Decimal("3043.20") and resumo["interregno_cumprido"] is True
    assert calculo.versao_motor == VERSAO_MOTOR and calculo.autor_id == analista.id
    assert caso_calculando.valor_pedido_mensal == Decimal("3043.20")
    assert caso_calculando.valor_pedido_anual == Decimal("36518.40")
    # a entrada guarda de que documentos saiu cada número e a entrada do motor, para refazer
    assert set(calculo.entrada_json["documentos"]) == {"planilha_proposta", "cct", "contrato"}
    assert servico.pendencias_do_calculo(calculo, servico.ler_documentos(caso_calculando)) == []
    evento = db.scalar(select(Evento).where(Evento.acao == "CALCULO_REALIZADO"))
    assert evento.usuario_id == analista.id and evento.detalhes_json["versao_motor"] == VERSAO_MOTOR


def test_o_calculo_gravado_e_refeito_pelo_motor_com_o_mesmo_resultado(db, caso_calculado):
    calculo = servico.ultimo_calculo(db, caso_calculado)
    refeito = servico.refazer(calculo)
    assert refeito.acrescimo_mensal == Decimal("3043.20")
    assert servico.saida_para_json(refeito, calculo.saida_json["conferencia"]) == calculo.saida_json


def test_toda_linha_da_memoria_tem_origem(db, caso_calculado):
    """Regra 4: cada número aponta para documento + página + campo, premissa ou fórmula."""
    memoria = servico.ultimo_calculo(db, caso_calculado).saida_json["memoria"]
    assert len(memoria) > 30
    assert all(linha["origem"]["texto"] for linha in memoria)
    textos = " ".join(linha["origem"]["texto"] for linha in memoria)
    assert "planilha_proposta.pdf" in textos and "cct.pdf" in textos and "p. " in textos


def test_cada_calculo_e_uma_linha_nova(db, caso_calculado, analista):
    apoio.calcular_exemplo(db, caso_calculado, analista)
    assert len(db.scalars(select(Calculo)).all()) == 2


@pytest.mark.parametrize(
    ("mudanca", "mensagem"),
    [
        (lambda p: p.update(data_provavel_aditivo=None), "data provável do aditivo"),
        (lambda p: p.update(data_provavel_aditivo="2026-12-01"), "não pode estar no passado"),
        (lambda p: [i.update(cct_campo=None, cct_quantidade=None) for i in p["itens"].values()], "ao menos uma rubrica alterada"),
        (lambda p: p.update(interregno_fonte="premissa"), "marco inicial do interregno"),
        (lambda p: next(iter(p["itens"].values())).update(forma="inventada"), "forma de cálculo"),
        (lambda p: next(iter(p["itens"].values())).update(cct_campo=999_999), "não existe mais"),
    ],
)
def test_parametros_incompletos_ou_invalidos_sao_recusados(db, caso_calculando, analista, mudanca, mensagem):
    parametros = apoio.parametros_do_exemplo(servico.ler_documentos(caso_calculando))
    mudanca(parametros)
    with pytest.raises(ErroDeCaso, match=mensagem):
        servico.calcular(db, caso_calculando, parametros, analista, apoio.HOJE)
    db.rollback()
    assert servico.ultimo_calculo(db, caso_calculando) is None


def test_interregno_nao_cumprido_impede_concluir(db, caso_calculando, analista):
    parametros = apoio.parametros_do_exemplo(servico.ler_documentos(caso_calculando))
    parametros.update(interregno_fonte="premissa", interregno_data="2026-06-01", interregno_descricao="data da proposta, conforme ata")
    calculo = servico.calcular(db, caso_calculando, parametros, analista, apoio.HOJE)
    assert calculo.saida_json["resumo"]["interregno_cumprido"] is False
    with pytest.raises(ErroDeCaso, match="Interregno mínimo"):
        servico.concluir_calculo(db, caso_calculando, analista, apoio.HOJE)
    assert caso_calculando.status is S.CALCULANDO


def test_planilha_que_nao_fecha_com_o_contratado_impede_concluir(db, caso_calculando, analista):
    """Base de incidência errada numa rubrica: o recálculo não reproduz o preço da proposta."""
    leitura = servico.ler_documentos(caso_calculando)
    parametros = apoio.parametros_do_exemplo(leitura)
    rescisao = next(r.chave for r in leitura.rubricas if r.descricao == "Provisão para rescisão")
    assert parametros["itens"][rescisao]["base"] == ["M1"]
    parametros["itens"][rescisao]["base"] = ["M1", "M2.1"]
    calculo = servico.calcular(db, caso_calculando, parametros, analista, apoio.HOJE)
    faltas = servico.pendencias_do_calculo(calculo, leitura)
    assert len(faltas) == 1 and "difere do valor contratado" in faltas[0]
    with pytest.raises(ErroDeCaso, match="difere do valor"):
        servico.concluir_calculo(db, caso_calculando, analista, apoio.HOJE)


def test_concluir_exige_calculo_e_leva_o_caso_a_redacao(db, caso_calculando, analista):
    with pytest.raises(ErroDeCaso, match="ainda não foi feito"):
        servico.concluir_calculo(db, caso_calculando, analista, apoio.HOJE)
    apoio.calcular_exemplo(db, caso_calculando, analista)
    servico.concluir_calculo(db, caso_calculando, analista, apoio.HOJE)
    assert caso_calculando.status is S.REDIGINDO
    with pytest.raises(ErroDeCaso, match="não está na etapa de cálculo"):
        apoio.calcular_exemplo(db, caso_calculando, analista)


def test_campo_alterado_depois_do_calculo_exige_calcular_de_novo(db, caso_calculado, analista):
    planilha = servico.ler_documentos(caso_calculado).planilha
    campo = next(c for c in planilha.campos if c.campo.endswith(".quantidade"))
    campo.valor = "11"
    db.commit()
    calculo = servico.ultimo_calculo(db, caso_calculado)
    assert "Os documentos mudaram depois do cálculo: calcule de novo." in servico.pendencias_do_calculo(calculo, servico.ler_documentos(caso_calculado))
    with pytest.raises(ErroDeCaso, match="documentos mudaram"):
        servico.concluir_calculo(db, caso_calculado, analista, apoio.HOJE)


def test_so_admin_e_analista_calculam(db, caso_calculando, usuarios):
    parametros = apoio.parametros_do_exemplo(servico.ler_documentos(caso_calculando))
    for perfil in ("comercial", "financeiro"):
        with pytest.raises(ErroDeCaso, match="Só o admin ou um analista"):
            servico.calcular(db, caso_calculando, parametros, usuarios[perfil], apoio.HOJE)
    assert servico.calcular(db, caso_calculando, parametros, usuarios["admin"], apoio.HOJE).autor_id == usuarios["admin"].id


def test_caso_suspenso_por_impedimento_nao_calcula(db, caso_calculando, analista):
    from app.db.models import Impedimento

    db.add(Impedimento(membro_equipe="Fulano de Tal", orgao_id=caso_calculando.contrato.orgao_id, motivo="Cônjuge é servidor do órgão", inicio=apoio.HOJE))
    db.commit()
    with pytest.raises(CasoSuspenso):
        apoio.calcular_exemplo(db, caso_calculando, analista)


def test_calculo_pelo_painel_cobre_p2_a_p5(db, cliente, novo_orgao, analista, navegador):
    """O Raio-X (P1) cobre a carteira e não tem módulo de cálculo: a tela diz isso, sem erro."""
    apoio.criar_contrato(db, cliente, novo_orgao)
    caso = abrir_caso(db, cliente=cliente, contrato=None, produto=Produto.P1, analista=analista, usuario=analista, hoje=apoio.HOJE)
    with pytest.raises(ErroDeCaso, match="cobre os produtos P2, P3, P4, P5"):
        servico.ler_documentos(caso)
    assert servico.ultimo_calculo(db, caso) is None
    assert {m.produto for m in servico._modulos().values()} == {Produto.P2, Produto.P3, Produto.P4, Produto.P5}
    tela = navegador("analista").get(f"/casos/{caso.id}/calculo")
    assert tela.status_code == 200 and "cobre os produtos P2, P3, P4, P5" in tela.text
    dossie = navegador("analista").get(f"/casos/{caso.id}/dossie")
    assert dossie.status_code == 200 and "O dossiê depende do cálculo" in dossie.text


def test_formulario_da_tela_vira_parametros(caso_calculando):
    leitura = servico.ler_documentos(caso_calculando)
    exemplo = apoio.parametros_do_exemplo(leitura)
    form = apoio.formulario_do_exemplo(leitura)
    lido = servico.parametros_do_formulario(leitura, form)
    assert lido["itens"] == {k: {**v, "cct_quantidade": v["cct_quantidade"] and "20"} for k, v in exemplo["itens"].items()}
    assert lido["data_provavel_aditivo"] == apoio.ADITIVO.isoformat()
    with pytest.raises(ErroDeCaso, match="não é um número"):
        servico.parametros_do_formulario(leitura, {**form, f"fixa_{next(iter(exemplo['itens']))}": "duzentos"})
    with pytest.raises(ErroDeCaso, match="data inválida"):
        servico.parametros_do_formulario(leitura, {**form, "data_provavel_aditivo": "31/02/2027"})
