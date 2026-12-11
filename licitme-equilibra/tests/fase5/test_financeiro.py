"""Depois da entrega: protocolo, decisão, aditivo, cobrança do êxito, pagamentos e comissões."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import func, select

from app.db.models import Cobranca, Evento
from app.dominio.enums import StatusCaso, StatusCobranca, TipoCobranca
from app.servicos import acompanhamento as acomp
from app.servicos import financeiro
from app.servicos.acompanhamento import ErroDeAcompanhamento
from app.servicos.financeiro import ErroFinanceiro
from tests.fase5.conftest import HOJE

D = Decimal
S = StatusCaso


def _condicoes(db, caso, usuarios, config, **mudancas):
    padrao = dict(
        valor_fixo=D("2500.00"), percentual_exito=D("8"), parcelas_exito=3, comercial=usuarios["comercial"],
        comissao_comercial_pct=D("5"), advogado_parceiro="Dra. Parceira de Exemplo", comissao_advogado_pct=D("15"),
        usuario=usuarios["comercial"], config=config,
    )  # fmt: skip
    return financeiro.salvar_honorarios(db, caso, **(padrao | mudancas))


def _ate_deferido(db, caso, usuarios, resultado=S.DEFERIDO, mensal=None, retroativo=D("3043.20")):
    a = usuarios["analista"]
    acomp.registrar_protocolo(db, caso, data=HOJE - timedelta(days=20), numero="PROT-2026/0001", usuario=a, hoje=HOJE)
    acomp.registrar_decisao(
        db, caso, resultado=resultado, data=HOJE - timedelta(days=5), valor_concedido_mensal=mensal,
        retroativo_concedido=retroativo, usuario=a, hoje=HOJE,
    )  # fmt: skip


def _aditivo(db, caso, usuarios, config, **mudancas):
    padrao = dict(data_aditivo=HOJE - timedelta(days=1), valor_concedido_mensal=None, retroativo_concedido=None)
    return acomp.registrar_aditivo(db, caso, **(padrao | mudancas), usuario=usuarios["analista"], hoje=HOJE, config=config)


# ------------------------------------------------------------------ acompanhamento


def test_do_protocolo_ao_exito_cobrado(db, caso_entregue, usuarios, config):
    caso, a = caso_entregue, usuarios["analista"]
    assert acomp.registrar_protocolo(db, caso, data=HOJE - timedelta(days=20), numero=" PROT-2026/0001 ", usuario=a, hoje=HOJE) is None
    assert (caso.status, caso.protocolado_em, caso.protocolo_numero) == (S.PROTOCOLADO, HOJE - timedelta(days=20), "PROT-2026/0001")
    acomp.registrar_diligencia(db, caso, a, HOJE)
    assert caso.status is S.EM_DILIGENCIA
    acomp.responder_diligencia(db, caso, a, HOJE)
    assert caso.status is S.PROTOCOLADO
    acomp.registrar_decisao(
        db, caso, resultado=S.DEFERIDO, data=HOJE - timedelta(days=5), valor_concedido_mensal=None, retroativo_concedido=D("3043.20"), usuario=a, hoje=HOJE
    )
    assert (caso.status, caso.valor_concedido_mensal, caso.decidido_em) == (S.DEFERIDO, D("3043.20"), HOJE - timedelta(days=5))

    cobranca = _aditivo(db, caso, usuarios, config)
    assert caso.status is S.ADITIVO_PUBLICADO and caso.data_aditivo == HOJE - timedelta(days=1)
    # êxito padrão do roteiro (sem condições registradas): 8% × 3.043,20 × 12 = 2.921,47 em 3 parcelas,
    # mais 8% × 3.043,20 de retroativo = 243,46 na primeira → 1.217,29 + 973,82 + 973,82 = 3.164,93
    assert (cobranca.tipo, cobranca.valor, cobranca.parcelas, cobranca.percentual) == (TipoCobranca.EXITO, D("3164.93"), 3, D("8"))
    assert cobranca.base_calculo == D("36518.40") and cobranca.cliente_id == caso.cliente_id
    assert [(p.numero, p.vencimento, p.valor) for p in financeiro.parcelas_de(cobranca)] == [
        (1, date(2026, 12, 21), D("1217.29")),
        (2, date(2027, 1, 21), D("973.82")),
        (3, date(2027, 2, 21), D("973.82")),
    ]
    assert cobranca.detalhes_json["honorario_retroativo"] == "243.46" and len(cobranca.detalhes_json["memoria"]) >= 8

    with pytest.raises(ErroDeAcompanhamento, match="admin ou o financeiro"):
        acomp.confirmar_cobranca_do_exito(db, caso, a, HOJE)
    acomp.confirmar_cobranca_do_exito(db, caso, usuarios["financeiro"], HOJE)
    assert caso.status is S.EXITO_COBRADO and caso.encerrado_em is not None  # começa o prazo da LGPD
    acoes = list(db.scalars(select(Evento.acao).where(Evento.entidade == "caso", Evento.entidade_id == caso.id).order_by(Evento.id)))
    assert [a for a in acoes if a != "CASO_STATUS_ALTERADO"] == ["CASO_ABERTO", "PROTOCOLO_REGISTRADO", "DECISAO_REGISTRADA", "ADITIVO_REGISTRADO"]


def test_protocolo_fora_do_prazo_e_registrado_com_alerta(db, caso_entregue, usuarios):
    caso = caso_entregue
    caso.data_limite_protocolo = HOJE - timedelta(days=10)
    db.commit()
    aviso = acomp.registrar_protocolo(db, caso, data=HOJE - timedelta(days=2), numero="P-1", usuario=usuarios["analista"], hoje=HOJE)
    assert "posterior à data-limite" in aviso and caso.status is S.PROTOCOLADO
    ev = db.scalar(select(Evento).where(Evento.acao == "PROTOCOLO_REGISTRADO"))
    assert ev.detalhes_json["fora_do_prazo"] is True


def test_registros_invalidos_do_acompanhamento(db, caso_entregue, usuarios, config):
    caso, a = caso_entregue, usuarios["analista"]
    with pytest.raises(ErroDeAcompanhamento, match="admin ou um analista"):
        acomp.registrar_protocolo(db, caso, data=HOJE, numero="P-1", usuario=usuarios["comercial"], hoje=HOJE)
    with pytest.raises(ErroDeAcompanhamento, match="não pode ser futura"):
        acomp.registrar_protocolo(db, caso, data=HOJE + timedelta(days=1), numero="P-1", usuario=a, hoje=HOJE)
    with pytest.raises(ErroDeAcompanhamento, match="Informe a data"):
        acomp.registrar_protocolo(db, caso, data=None, numero="P-1", usuario=a, hoje=HOJE)
    with pytest.raises(ErroDeAcompanhamento, match="número do protocolo"):
        acomp.registrar_protocolo(db, caso, data=HOJE, numero="  ", usuario=a, hoje=HOJE)
    with pytest.raises(ErroDeAcompanhamento, match="não cabe nesta etapa"):
        acomp.registrar_diligencia(db, caso, a, HOJE)
    acomp.registrar_protocolo(db, caso, data=HOJE - timedelta(days=3), numero="P-1", usuario=a, hoje=HOJE)

    decisao = dict(data=HOJE, valor_concedido_mensal=None, retroativo_concedido=None, usuario=a, hoje=HOJE)
    with pytest.raises(ErroDeAcompanhamento, match="Decisão inválida"):
        acomp.registrar_decisao(db, caso, resultado=S.ENTREGUE, **decisao)
    with pytest.raises(ErroDeAcompanhamento, match="anterior a"):
        acomp.registrar_decisao(db, caso, resultado=S.DEFERIDO, **(decisao | {"data": HOJE - timedelta(days=4)}))
    with pytest.raises(ErroDeAcompanhamento, match="deferido em parte"):
        acomp.registrar_decisao(db, caso, resultado=S.DEFERIDO, **(decisao | {"valor_concedido_mensal": D("2000")}))
    with pytest.raises(ErroDeAcompanhamento, match="menor que o pedido"):
        acomp.registrar_decisao(db, caso, resultado=S.DEFERIDO_PARCIAL, **(decisao | {"valor_concedido_mensal": D("3043.20")}))
    with pytest.raises(ErroDeAcompanhamento, match="maior que zero"):
        acomp.registrar_decisao(db, caso, resultado=S.DEFERIDO_PARCIAL, **decisao)
    with pytest.raises(ErroDeAcompanhamento, match="não pode ser negativo"):
        acomp.registrar_decisao(db, caso, resultado=S.DEFERIDO, **(decisao | {"retroativo_concedido": D("-1")}))
    with pytest.raises(ErroDeAcompanhamento, match="não tem valor concedido"):
        acomp.registrar_decisao(db, caso, resultado=S.INDEFERIDO, **(decisao | {"valor_concedido_mensal": D("10")}))
    assert caso.status is S.PROTOCOLADO and caso.valor_concedido_mensal is None

    acomp.registrar_decisao(db, caso, resultado=S.INDEFERIDO, **decisao)
    assert caso.status is S.INDEFERIDO and caso.encerrado_em is not None and caso.valor_concedido_mensal is None
    with pytest.raises(ErroDeAcompanhamento, match="não cabe nesta etapa"):
        _aditivo(db, caso, usuarios, config)
    assert db.scalar(select(func.count(Cobranca.id))) == 0


def test_deferimento_parcial_e_aditivo_que_corrige_os_valores(db, caso_entregue, usuarios, config):
    caso = caso_entregue
    _ate_deferido(db, caso, usuarios, S.DEFERIDO_PARCIAL, mensal=D("2000.00"), retroativo=None)
    assert caso.status is S.DEFERIDO_PARCIAL and caso.valor_concedido_mensal == D("2000.00")
    with pytest.raises(ErroDeAcompanhamento, match="anterior a"):
        _aditivo(db, caso, usuarios, config, data_aditivo=HOJE - timedelta(days=6))
    with pytest.raises(ErroDeAcompanhamento, match="negativo"):
        _aditivo(db, caso, usuarios, config, retroativo_concedido=D("-5"))
    assert caso.status is S.DEFERIDO_PARCIAL and caso.data_aditivo is None
    # o termo publicado saiu com 2.100,00 e sem retroativo: 8% × 2.100 × 12 = 2.016,00 → 3 × 672,00
    cobranca = _aditivo(db, caso, usuarios, config, valor_concedido_mensal=D("2100.00"))
    assert caso.valor_concedido_mensal == D("2100.00") and cobranca.valor == D("2016.00")
    assert [p.valor for p in financeiro.parcelas_de(cobranca)] == [D("672.00")] * 3
    assert "honorario_retroativo" in cobranca.detalhes_json and cobranca.detalhes_json["honorario_retroativo"] == "0"


def test_caso_suspenso_nao_registra_protocolo(db, caso_entregue, usuarios):
    from app.db.models import Impedimento

    db.add(Impedimento(membro_equipe="Fulano", orgao_id=caso_entregue.contrato.orgao_id, motivo="Vínculo fictício", inicio=HOJE - timedelta(days=1)))
    db.commit()
    with pytest.raises(Exception, match="suspenso por conflito"):
        acomp.registrar_protocolo(db, caso_entregue, data=HOJE, numero="P-1", usuario=usuarios["analista"], hoje=HOJE)
    db.refresh(caso_entregue)
    assert caso_entregue.status is S.ENTREGUE and caso_entregue.protocolado_em is None


# ------------------------------------------------------------------ condições e parte fixa


def test_condicoes_do_caso_e_parte_fixa_na_entrega(db, caso_entregue, usuarios, config):
    caso = caso_entregue
    padrao = financeiro.condicoes_do_caso(caso, config)
    assert (padrao.padrao, padrao.percentual_exito, padrao.parcelas_exito, padrao.valor_fixo) == (True, D("8"), 3, None)
    assert financeiro.gerar_cobranca_fixa(db, caso, HOJE, usuario=None) is None  # sem valor fixo, nada a cobrar

    _condicoes(db, caso, usuarios, config, percentual_exito=D("10"), parcelas_exito=2)
    c = financeiro.condicoes_do_caso(caso, config)
    assert (c.padrao, c.valor_fixo, c.percentual_exito, c.parcelas_exito, c.advogado_parceiro) == (False, D("2500.00"), D("10"), 2, "Dra. Parceira de Exemplo")
    fixa = financeiro.gerar_cobranca_fixa(db, caso, HOJE, usuario=usuarios["analista"], dias_vencimento=10)
    db.commit()
    assert (fixa.tipo, fixa.valor, fixa.parcelas) == (TipoCobranca.FIXO, D("2500.00"), 1)
    assert financeiro.parcelas_de(fixa)[0].vencimento == date(2026, 12, 21)
    assert financeiro.gerar_cobranca_fixa(db, caso, HOJE, usuario=None) is None  # não cobra duas vezes
    with pytest.raises(ErroFinanceiro, match="valor fixo não pode mais ser alterado"):
        _condicoes(db, caso, usuarios, config, valor_fixo=D("3000.00"))

    # êxito com as condições do caso: 10% × 3.043,20 × 12 = 3.651,84 em 2 × 1.825,92; retroativo 304,32 na 1ª
    _ate_deferido(db, caso, usuarios)
    exito = _aditivo(db, caso, usuarios, config)
    assert exito.valor == D("3956.16") and [p.valor for p in financeiro.parcelas_de(exito)] == [D("2130.24"), D("1825.92")]
    with pytest.raises(ErroFinanceiro, match="já foi cobrado"):
        _condicoes(db, caso, usuarios, config)
    with pytest.raises(ErroFinanceiro, match="já foi cobrado"):
        financeiro.gerar_cobranca_exito(db, caso, HOJE, config, usuario=None)


@pytest.mark.parametrize(
    "mudanca, trecho",
    [
        (dict(valor_fixo=D("-1")), "negativo"),
        (dict(percentual_exito=D("0")), "entre 0 e 100"),
        (dict(parcelas_exito=4), "até 3 vezes"),
        (dict(comissao_comercial_pct=D("101")), "do comercial"),
        (dict(comissao_advogado_pct=D("-1")), "do advogado"),
    ],
)
def test_condicoes_invalidas(db, caso_entregue, usuarios, config, mudanca, trecho):
    with pytest.raises(ErroFinanceiro, match=trecho):
        _condicoes(db, caso_entregue, usuarios, config, **mudanca)


def test_quem_define_condicoes(db, caso_entregue, usuarios, config):
    with pytest.raises(ErroFinanceiro, match="admin, o comercial ou o financeiro"):
        _condicoes(db, caso_entregue, usuarios, config, usuario=usuarios["analista"])
    with pytest.raises(ErroFinanceiro, match="perfil comercial"):
        _condicoes(db, caso_entregue, usuarios, config, comercial=usuarios["analista"])
    h = _condicoes(db, caso_entregue, usuarios, config, valor_fixo=None, comercial=None, advogado_parceiro="  ", usuario=usuarios["financeiro"])
    assert h.valor_fixo is None and h.comercial_id is None and h.advogado_parceiro is None
    with pytest.raises(ErroFinanceiro, match="Registre o valor concedido"):
        financeiro.gerar_cobranca_exito(db, caso_entregue, HOJE, config, usuario=None)


# ------------------------------------------------------------------ pagamentos e comissões


def test_pagamentos_resumo_e_comissoes(db, caso_entregue, usuarios, config):
    caso, fin = caso_entregue, usuarios["financeiro"]
    _condicoes(db, caso, usuarios, config)
    fixa = financeiro.gerar_cobranca_fixa(db, caso, HOJE - timedelta(days=30), usuario=None)  # venceu há 20 dias
    db.commit()
    _ate_deferido(db, caso, usuarios)
    exito = _aditivo(db, caso, usuarios, config)
    todas = list(db.scalars(select(Cobranca).order_by(Cobranca.id)))

    r = financeiro.resumo(todas, HOJE)
    assert (r.a_receber, r.vencido, r.recebido, r.cobrancas_abertas) == (D("5664.93"), D("2500.00"), D("0"), 2)
    assert financeiro.parcelas_de(fixa)[0].vencida_em(HOJE) and not financeiro.parcelas_de(exito)[0].vencida_em(HOJE)

    with pytest.raises(ErroFinanceiro, match="admin ou o financeiro"):
        financeiro.registrar_pagamento(db, fixa, 1, HOJE, usuarios["comercial"], HOJE)
    with pytest.raises(ErroFinanceiro, match="futura"):
        financeiro.registrar_pagamento(db, fixa, 1, HOJE + timedelta(days=1), fin, HOJE)
    with pytest.raises(ErroFinanceiro, match="Parcela não encontrada"):
        financeiro.registrar_pagamento(db, fixa, 2, HOJE, fin, HOJE)
    financeiro.registrar_pagamento(db, fixa, 1, HOJE, fin, HOJE)
    financeiro.registrar_pagamento(db, exito, 1, HOJE, fin, HOJE)
    db.expire_all()
    assert fixa.status is StatusCobranca.PAGA and exito.status is StatusCobranca.PENDENTE
    assert financeiro.valor_pago(exito) == D("1217.29")
    with pytest.raises(ErroFinanceiro, match="já está paga"):
        financeiro.registrar_pagamento(db, fixa, 1, HOJE, fin, HOJE)
    r = financeiro.resumo(todas, HOJE)
    assert (r.a_receber, r.vencido, r.recebido, r.cobrancas_abertas) == (D("1947.64"), D("0"), D("3717.29"), 1)

    # comissões: 5% do comercial sobre fixo e êxito; 15% do advogado só sobre o êxito.
    #   comercial/fixo:  5% × 2.500,00 = 125,00 (toda devida: está paga)
    #   comercial/êxito: 5% × 3.164,93 = 158,25 (158,2465); devida 5% × 1.217,29 = 60,86
    #   advogado/êxito: 15% × 3.164,93 = 474,74 (474,7395); devida 15% × 1.217,29 = 182,59
    linhas = {(c.cobranca.tipo.value, c.papel): c for c in financeiro.comissoes(todas)}
    assert set(linhas) == {("fixo", "comercial"), ("exito", "comercial"), ("exito", "advogado")}
    assert (linhas["fixo", "comercial"].prevista, linhas["fixo", "comercial"].devida) == (D("125.00"), D("125.00"))
    assert (linhas["exito", "comercial"].prevista, linhas["exito", "comercial"].devida) == (D("158.25"), D("60.86"))
    assert (linhas["exito", "advogado"].prevista, linhas["exito", "advogado"].devida) == (D("474.74"), D("182.59"))
    assert linhas["exito", "advogado"].beneficiario == "Dra. Parceira de Exemplo"

    # cancelar exige desfazer o pagamento e dar o motivo
    with pytest.raises(ErroFinanceiro, match="desfaça o pagamento"):
        financeiro.cancelar_cobranca(db, fixa, "Cobrança lançada em duplicidade.", fin)
    with pytest.raises(ErroFinanceiro, match="Parcela paga não encontrada"):
        financeiro.desfazer_pagamento(db, exito, 2, fin)
    financeiro.desfazer_pagamento(db, fixa, 1, fin)
    assert fixa.status is StatusCobranca.PENDENTE
    with pytest.raises(ErroFinanceiro, match="motivo do cancelamento"):
        financeiro.cancelar_cobranca(db, fixa, "curto", fin)
    financeiro.cancelar_cobranca(db, fixa, "Cobrança lançada em duplicidade.", fin)
    assert fixa.status is StatusCobranca.CANCELADA
    with pytest.raises(ErroFinanceiro, match="já está cancelada"):
        financeiro.cancelar_cobranca(db, fixa, "Cobrança lançada em duplicidade.", fin)
    with pytest.raises(ErroFinanceiro, match="não recebe pagamento"):
        financeiro.registrar_pagamento(db, fixa, 1, HOJE, fin, HOJE)
    assert [c.cobranca.tipo.value for c in financeiro.comissoes(todas)] == ["exito", "exito"]
    assert financeiro.resumo(todas, HOJE).cobrancas_abertas == 1


def test_exito_cobrado_nao_pode_ter_a_cobranca_cancelada(db, caso_entregue, usuarios, config):
    _ate_deferido(db, caso_entregue, usuarios)
    exito = _aditivo(db, caso_entregue, usuarios, config)
    acomp.confirmar_cobranca_do_exito(db, caso_entregue, usuarios["admin"], HOJE)
    with pytest.raises(ErroFinanceiro, match="encerrado como êxito cobrado"):
        financeiro.cancelar_cobranca(db, exito, "Tentativa de cancelar depois do fim.", usuarios["financeiro"])
    with pytest.raises(ErroDeAcompanhamento, match="não há êxito a confirmar"):
        acomp.confirmar_cobranca_do_exito(db, caso_entregue, usuarios["admin"], HOJE)
    assert financeiro.comissoes([exito]) == []  # sem condições registradas, não há a quem pagar comissão


def test_caso_de_carteira_nao_tem_honorarios(db, cliente, usuarios, config):
    from app.db.models import Caso
    from app.dominio.enums import Produto

    caso = Caso(cliente_id=cliente.id, produto=Produto.P1, status=S.RASCUNHO)
    db.add(caso)
    db.commit()
    with pytest.raises(ErroFinanceiro, match="Casos de carteira"):
        _condicoes(db, caso, usuarios, config)
