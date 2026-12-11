"""Telas da Fase 5: cada página abre para quem pode, é negada a quem não pode e os
formulários devolvem o erro na própria tela."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import func, select

from app.base_curada import indices as curada
from app.db.models import (
    Alerta,
    Caso,
    Cct,
    Cobranca,
    Contrato,
    ContratoPncp,
    Estimativa,
    Evento,
    GestaoContinua,
    Honorarios,
    Indice,
    Orgao,
    PremissaEstimativa,
    Prospect,
    RelatorioMensal,
    Usuario,
)
from app.dominio.enums import EtapaFunil, NomeIndice, StatusCaso, StatusCobranca, TipoAlerta, TipoCobranca
from app.radar import alertas as servico_alertas
from app.radar import pncp
from app.servicos import acompanhamento, comercial, financeiro, gestao
from tests.fase5.conftest import CNPJ_CLIENTE, HOJE, POSTOS, definir_premissas

D = Decimal
PERFIS = ("admin", "analista", "comercial", "financeiro")


def _eventos(db, tipo: str) -> int:
    return db.scalar(select(func.count(Evento.id)).where(Evento.acao == tipo))


def _publicado(db, numero_controle: str) -> ContratoPncp:
    return db.scalar(select(ContratoPncp).where(ContratoPncp.numero_controle == numero_controle))


@pytest.fixture
def prospect(db, usuarios, radar_sincronizado) -> Prospect:
    return comercial.criar_prospect(db, cnpj=CNPJ_CLIENTE, razao_social="Amapá Serviços Gerais Ltda", usuario=usuarios["comercial"])


@pytest.fixture
def estimativa(db, usuarios, prospect) -> Estimativa:
    definir_premissas(db, usuarios["analista"])
    return comercial.gerar_estimativa(
        db, prospect=prospect, publicado=_publicado(db, "90000501000160-2-000012/2026"), valor_mensal=D("42715.00"),
        postos=POSTOS, usuario=usuarios["comercial"], hoje=HOJE,
    )  # fmt: skip


@pytest.fixture
def gestao_ativa(db, cliente, usuarios) -> GestaoContinua:
    return gestao.ativar(
        db, cliente, analista=usuarios["analista"], inicio=date(2026, 11, 1), valor_mensalidade=D("1500.00"), dia_vencimento=10,
        comercial=usuarios["comercial"], comissao_comercial_pct=D("5"), usuario=usuarios["comercial"], hoje=HOJE,
    )  # fmt: skip


@pytest.fixture
def cobranca_exito(db, config, caso_entregue, usuarios) -> Cobranca:
    """Caso levado até o aditivo publicado: a cobrança do êxito existe, em três parcelas."""
    analista = usuarios["analista"]
    financeiro.salvar_honorarios(
        db, caso_entregue, valor_fixo=D("2500.00"), percentual_exito=D("8"), parcelas_exito=3, comercial=usuarios["comercial"],
        comissao_comercial_pct=D("5"), advogado_parceiro="Dra. Parceira de Exemplo", comissao_advogado_pct=D("15"),
        usuario=usuarios["financeiro"], config=config,
    )  # fmt: skip
    acompanhamento.registrar_protocolo(db, caso_entregue, data=HOJE, numero="PROT-2026/000123", usuario=analista, hoje=HOJE)
    acompanhamento.registrar_decisao(
        db, caso_entregue, resultado=StatusCaso.DEFERIDO, data=HOJE, valor_concedido_mensal=D("3043.20"),
        retroativo_concedido=D("0"), usuario=analista, hoje=HOJE,
    )  # fmt: skip
    acompanhamento.registrar_aditivo(
        db, caso_entregue, data_aditivo=HOJE, valor_concedido_mensal=D("3043.20"), retroativo_concedido=D("1000.00"),
        usuario=analista, hoje=HOJE, config=config,
    )  # fmt: skip
    return db.scalar(select(Cobranca).where(Cobranca.tipo == TipoCobranca.EXITO))


# ------------------------------------------------------------------ quem vê o quê


@pytest.mark.parametrize(
    ("url", "permitidos"),
    [
        ("/radar", ("admin", "analista", "comercial")),
        ("/comercial", ("admin", "analista", "comercial")),
        ("/comercial/prospects/novo", ("admin", "analista", "comercial")),
        ("/comercial/premissas", ("admin", "analista", "comercial")),
        ("/financeiro", ("admin", "financeiro")),
        ("/indicadores", PERFIS),
        ("/alertas", PERFIS),
        ("/indices", PERFIS),
        ("/ccts", PERFIS),
        ("/ccts/nova", ("admin", "analista")),
    ],
)
def test_cada_pagina_abre_so_para_o_perfil_certo(navegador, url, permitidos):
    for perfil in PERFIS:
        resposta = navegador(perfil).get(url)
        assert resposta.status_code == (200 if perfil in permitidos else 403), (perfil, url)


def test_o_menu_mostra_so_o_que_o_perfil_alcanca(navegador):
    def menu(perfil):
        return navegador(perfil).get("/indicadores").text

    assert 'href="/radar"' in menu("comercial") and 'href="/financeiro"' not in menu("comercial")
    assert 'href="/financeiro"' in menu("financeiro") and 'href="/radar"' not in menu("financeiro")
    assert all(f'href="{u}"' in menu("admin") for u in ("/radar", "/financeiro", "/indicadores", "/alertas", "/normas", "/usuarios"))
    assert 'href="/usuarios"' not in menu("analista")


def test_base_curada_tem_abas_para_normas_indices_e_ccts(navegador):
    n = navegador("analista")
    for url in ("/normas", "/indices", "/ccts"):
        tela = n.get(url).text
        assert all(f'href="{u}"' in tela for u in ("/normas", "/indices", "/ccts")), url


# ------------------------------------------------------------------ radar


def test_radar_lista_os_contratos_do_cnpj_e_marca_o_prazo(navegador, radar_sincronizado, cliente):
    n = navegador("comercial")
    vazio = n.get("/radar").text
    assert "DADOS GRAVADOS" in vazio.upper() or "gravad" in vazio.lower()  # o modo gravado aparece na tela
    tela = n.get("/radar?cnpj=11.222.333/0001-81").text
    # três contratos vigentes do fornecedor; o encerrado em 2025 só aparece se pedido
    assert tela.count("AMAPA SERVICOS GERAIS LTDA") == 3 and "000031/2025" not in tela
    assert "27/02/2027" in tela  # data-limite do protocolo do contrato que vence em 28/02/2027
    assert "000031/2025" in n.get("/radar?cnpj=11222333000181&encerrados=1").text
    assert "FORNECEDORA DE EXEMPLO" in n.get("/radar?q=fornecedora").text
    invalido = n.get("/radar?cnpj=11.222.333/0001-00")
    assert invalido.status_code == 422 and "CNPJ inválido" in invalido.text


def test_radar_liga_desliga_e_sincroniza_um_orgao(navegador, db):
    n = navegador("comercial")
    sem_cnpj = Orgao(nome="Órgão sem CNPJ", sigla="OSC")
    db.add(sem_cnpj)
    db.commit()
    assert n.post(f"/radar/orgaos/{sem_cnpj.id}/monitorar").status_code == 303
    db.expire_all()
    assert sem_cnpj.monitorado_pncp is False and "não tem CNPJ" in n.get("/radar").text

    orgao = Orgao(nome="Secretaria de Estado de Exemplo do Amapá (fictícia)", cnpj="90000501000160")
    db.add(orgao)
    db.commit()
    assert n.post(f"/radar/orgaos/{orgao.id}/sincronizar").status_code == 409  # fora do radar
    assert n.post(f"/radar/orgaos/{orgao.id}/monitorar").status_code == 303
    assert n.post(f"/radar/orgaos/{orgao.id}/sincronizar").status_code == 303
    db.expire_all()
    assert orgao.monitorado_pncp and db.scalar(select(func.count(ContratoPncp.id))) == 4
    assert "4 contrato(s) novo(s), 0 atualizado(s) e 1 ignorado(s)" in n.get("/radar").text
    assert _eventos(db, "PNCP_MONITORAMENTO_LIGADO") == 1
    n.post(f"/radar/orgaos/{orgao.id}/monitorar")
    db.expire_all()
    assert orgao.monitorado_pncp is False and _eventos(db, "PNCP_MONITORAMENTO_DESLIGADO") == 1
    assert navegador("financeiro").post(f"/radar/orgaos/{orgao.id}/monitorar").status_code == 403


def test_falha_do_pncp_aparece_na_tela_e_nada_e_gravado(navegador, db, monkeypatch):
    class ForaDoAr:
        def pagina(self, *args):
            raise pncp.ErroPncp("O PNCP não respondeu (tempo esgotado).")

        def fechar(self):
            pass

    monkeypatch.setattr(pncp, "criar_fonte", lambda config: ForaDoAr())
    orgao = Orgao(nome="Órgão sem resposta gravada", cnpj="90000599000109", monitorado_pncp=True)
    db.add(orgao)
    db.commit()
    n = navegador("admin")
    assert n.post(f"/radar/orgaos/{orgao.id}/sincronizar").status_code == 303
    assert "a consulta ao PNCP falhou e nada foi gravado" in n.get("/radar").text
    assert db.scalar(select(func.count(ContratoPncp.id))) == 0


def test_prospectar_pelo_radar_e_importar_contrato_para_a_carteira(navegador, db, radar_sincronizado, cliente):
    n = navegador("comercial")
    de_fora = _publicado(db, "90000501000160-2-000020/2026")
    resposta = n.post(f"/radar/contratos/{de_fora.id}/prospectar")
    prospect = db.scalar(select(Prospect))
    assert resposta.headers["location"] == f"/comercial/prospects/{prospect.id}" and prospect.cnpj == "90000601000197"
    assert n.get(f"/radar/contratos/{de_fora.id}/importar").status_code == 409  # o fornecedor ainda não é cliente

    do_cliente = _publicado(db, "90000501000160-2-000012/2026")
    form = n.get(f"/radar/contratos/{do_cliente.id}/importar")
    assert form.status_code == 200 and "2027-06-30" in form.text
    dados = {"numero": "012/2026", "categoria": "mao_obra_dedicada", "esfera": "estadual", "inicio_vigencia": "2026-07-01",
             "fim_vigencia": "2027-06-30", "valor_mensal": "42.715,00"}  # fmt: skip
    for errado, trecho in (
        ({"categoria": ""}, "Escolha a categoria"),
        ({"numero": ""}, "Informe o número"),
        ({"valor_mensal": "abc"}, "Valor mensal inválido"),
        ({"valor_mensal": "0"}, "maior que zero"),
    ):
        ruim = n.post(f"/radar/contratos/{do_cliente.id}/importar", dados | errado)
        assert ruim.status_code == 422 and trecho in ruim.text, trecho
    ok = n.post(f"/radar/contratos/{do_cliente.id}/importar", dados)
    contrato = db.scalar(select(Contrato))
    assert ok.headers["location"] == f"/contratos/{contrato.id}"
    assert contrato.id_pncp == do_cliente.numero_controle and contrato.valor_mensal == D("42715.00") and contrato.cliente_id == cliente.id
    repetido = n.post(f"/radar/contratos/{do_cliente.id}/importar", dados)
    assert repetido.status_code == 422 and "já" in repetido.text
    assert navegador("financeiro").get(f"/radar/contratos/{do_cliente.id}/importar").status_code == 403


# ------------------------------------------------------------------ comercial


def test_funil_cadastro_e_etapas_do_prospect(navegador, db, radar_sincronizado, usuarios):
    n = navegador("comercial")
    ruim = n.post("/comercial/prospects/novo", {"cnpj": "123", "razao_social": "Empresa"})
    assert ruim.status_code == 422 and "CNPJ" in ruim.text
    criado = n.post("/comercial/prospects/novo", {"cnpj": "90.000.602/0001-31", "razao_social": "Outra Prestadora de Exemplo Ltda", "contato": "Fulana"})
    prospect = db.scalar(select(Prospect))
    assert criado.headers["location"] == f"/comercial/prospects/{prospect.id}"
    tela = n.get(f"/comercial/prospects/{prospect.id}").text
    assert "Outra Prestadora de Exemplo Ltda" in tela and "009/2026" in tela  # o contrato publicado do fornecedor

    n.post(f"/comercial/prospects/{prospect.id}/contato", {"contato": "Beltrana", "whatsapp": "(96) 99999-0000", "email": "contato@exemplo.invalid", "observacoes": "Ligar à tarde."})
    db.expire_all()
    assert prospect.contato == "Beltrana" and prospect.whatsapp and _eventos(db, "PROSPECT_ALTERADO") == 1

    assert n.post(f"/comercial/prospects/{prospect.id}/etapa", {"etapa": "inexistente"}).status_code == 422
    # perder sem dizer o motivo não passa; com motivo, passa
    n.post(f"/comercial/prospects/{prospect.id}/etapa", {"etapa": "perdido"})
    db.expire_all()
    assert prospect.etapa is EtapaFunil.PROSPECTADO
    n.post(f"/comercial/prospects/{prospect.id}/etapa", {"etapa": "perdido", "motivo": "Contrato não será prorrogado."})
    db.expire_all()
    assert prospect.etapa is EtapaFunil.PERDIDO
    funil = n.get("/comercial")
    assert "Outra Prestadora de Exemplo Ltda" in funil.text
    assert "Outra Prestadora de Exemplo Ltda" not in n.get("/comercial?etapa=fechado").text
    assert "Outra Prestadora de Exemplo Ltda" in n.get("/comercial?etapa=perdido").text
    assert n.get("/comercial/prospects/9999").status_code == 404


def test_fechar_o_prospect_cadastra_o_cliente(navegador, db, radar_sincronizado, usuarios):
    n = navegador("comercial")
    n.post("/comercial/prospects/novo", {"cnpj": "90000602000131", "razao_social": "Outra Prestadora de Exemplo Ltda"})
    prospect = db.scalar(select(Prospect))
    prospect.etapa = EtapaFunil.PROPOSTA_ENVIADA
    db.commit()
    resposta = n.post(f"/comercial/prospects/{prospect.id}/etapa", {"etapa": "fechado"})
    db.expire_all()
    assert prospect.etapa is EtapaFunil.FECHADO and resposta.headers["location"] == f"/clientes/{prospect.cliente_id}"
    assert "Outra Prestadora de Exemplo Ltda" in n.get(f"/clientes/{prospect.cliente_id}").text


def test_premissas_so_quem_responde_pela_tecnica_define(navegador, db):
    assert db.scalars(select(PremissaEstimativa)).all() == []
    dados = {"minimo": "60", "provavel": "70", "maximo": "80", "justificativa": "Premissa fictícia usada apenas nos testes automatizados."}
    assert navegador("comercial").post("/comercial/premissas/mao_de_obra", dados).status_code == 403
    n = navegador("analista")
    assert n.post("/comercial/premissas/desconhecida", dados).status_code == 404
    for errado, trecho in (({"minimo": "abc"}, "preencha os valores com números"), ({"justificativa": ""}, "justificativa")):
        ruim = n.post("/comercial/premissas/mao_de_obra", dados | errado)
        assert ruim.status_code == 422 and trecho in ruim.text, trecho
    assert n.post("/comercial/premissas/mao_de_obra", dados).status_code == 303
    assert n.post("/comercial/premissas/dias_trabalho", {"provavel": "5", "justificativa": dados["justificativa"]}).status_code == 303
    premissas = comercial.premissas_atuais(db)
    assert premissas["mao_de_obra"].provavel == D("70") and premissas["dias_trabalho"].minimo == premissas["dias_trabalho"].maximo == D("5")
    tela = navegador("comercial").get("/comercial/premissas").text
    assert "Analista Teste" in tela and "Premissa fictícia" in tela


def test_raio_x_pela_tela_e_download_do_one_pager(navegador, db, usuarios, prospect):
    n = navegador("comercial")
    publicado = _publicado(db, "90000501000160-2-000012/2026")
    url = f"/comercial/prospects/{prospect.id}/raio-x?contrato={publicado.id}"
    assert "42.715,00" in n.get(url).text  # 512.580,00 ÷ 12 meses, como ponto de partida
    de_outro = _publicado(db, "90000501000160-2-000020/2026")
    assert n.get(f"/comercial/prospects/{prospect.id}/raio-x?contrato={de_outro.id}").status_code == 404

    dados = {"valor_mensal": "42.715,00", "funcao_1": "Porteiro", "escala_1": "6x1", "postos_1": "4", "trab_1": "1", "dias_1": "6", "horas_1": "44"}
    sem_premissa = n.post(url, dados)
    assert sem_premissa.status_code == 422 and "premissa" in sem_premissa.text.lower()
    definir_premissas(db, usuarios["analista"])
    for errado, trecho in (({"valor_mensal": ""}, "Informe o valor mensal"), ({"valor_mensal": "0"}, "maior que zero"), ({"postos_1": "x"}, "Grupo de postos 1")):
        ruim = n.post(url, dados | errado)
        assert ruim.status_code == 422 and trecho in ruim.text, trecho
    ok = n.post(url, dados)
    estimativa = db.scalar(select(Estimativa))
    assert ok.headers["location"] == f"/comercial/prospects/{prospect.id}#raio-x"
    tela = n.get(f"/comercial/prospects/{prospect.id}").text
    assert f"/comercial/estimativas/{estimativa.id}/one-pager.pdf" in tela and "stimativa" in tela

    pdf = n.get(f"/comercial/estimativas/{estimativa.id}/one-pager.pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF") and "Raio-X_11222333000181" in pdf.headers["content-disposition"]
    assert _eventos(db, "RAIO_X_BAIXADO") == 1
    assert navegador("financeiro").get(f"/comercial/estimativas/{estimativa.id}/one-pager.pdf").status_code == 403


# ------------------------------------------------------------------ acompanhamento e honorários (página do caso)


def test_pagina_do_caso_mostra_acompanhamento_e_financeiro(navegador, caso_entregue):
    for perfil in PERFIS:
        tela = navegador(perfil).get(f"/casos/{caso_entregue.id}")
        assert tela.status_code == 200 and 'id="acompanhamento"' in tela.text and 'id="financeiro"' in tela.text, perfil
    assert f'action="/casos/{caso_entregue.id}/protocolo"' in navegador("analista").get(f"/casos/{caso_entregue.id}").text
    assert f'action="/casos/{caso_entregue.id}/protocolo"' not in navegador("comercial").get(f"/casos/{caso_entregue.id}").text
    assert f'action="/casos/{caso_entregue.id}/honorarios"' in navegador("financeiro").get(f"/casos/{caso_entregue.id}").text
    assert f'action="/casos/{caso_entregue.id}/honorarios"' not in navegador("analista").get(f"/casos/{caso_entregue.id}").text


def test_honorarios_pela_tela(navegador, db, caso_entregue, usuarios):
    url = f"/casos/{caso_entregue.id}/honorarios"
    dados = {"valor_fixo": "2.500,00", "percentual_exito": "8", "parcelas_exito": "3", "comercial_id": str(usuarios["comercial"].id),
             "comissao_comercial_pct": "5", "advogado_parceiro": "Dra. Parceira de Exemplo", "comissao_advogado_pct": "15"}  # fmt: skip
    assert navegador("analista").post(url, dados).status_code == 403
    n = navegador("financeiro")
    n.post(url, dados | {"parcelas_exito": "9"})
    assert db.scalar(select(Honorarios)) is None and "parcela" in n.get(f"/casos/{caso_entregue.id}").text.lower()
    resposta = n.post(url, dados)
    assert resposta.headers["location"] == f"/casos/{caso_entregue.id}#financeiro"
    h = db.scalar(select(Honorarios))
    assert h.valor_fixo == D("2500.00") and h.parcelas_exito == 3 and h.comercial_id == usuarios["comercial"].id
    tela = n.get(f"/casos/{caso_entregue.id}").text
    assert "Dra. Parceira de Exemplo" in tela and "2.500,00" in tela


def test_do_protocolo_ao_aditivo_pela_tela(navegador, db, caso_entregue):
    n = navegador("analista")
    caso, base = caso_entregue, f"/casos/{caso_entregue.id}"
    assert navegador("comercial").post(f"{base}/protocolo", {"data": HOJE.isoformat(), "numero": "X"}).status_code == 403

    n.post(f"{base}/protocolo", {"data": "", "numero": "PROT-1"})  # sem data, não registra
    db.expire_all()
    assert caso.status is StatusCaso.ENTREGUE
    assert n.post(f"{base}/protocolo", {"data": HOJE.isoformat(), "numero": "PROT-2026/000123"}).headers["location"] == f"{base}#acompanhamento"
    db.expire_all()
    assert caso.status is StatusCaso.PROTOCOLADO and "PROT-2026/000123" in n.get(base).text

    n.post(f"{base}/diligencia")
    db.expire_all()
    assert caso.status is StatusCaso.EM_DILIGENCIA
    n.post(f"{base}/diligencia", {"responder": "1"})
    db.expire_all()
    assert caso.status is StatusCaso.PROTOCOLADO

    assert n.post(f"{base}/decisao", {"resultado": "banana", "data": HOJE.isoformat()}).status_code == 422
    n.post(f"{base}/decisao", {"resultado": "DEFERIDO_PARCIAL", "data": HOJE.isoformat(), "valor_concedido_mensal": "9.999,00"})
    db.expire_all()
    assert caso.status is StatusCaso.PROTOCOLADO  # parcial acima do pedido não existe
    n.post(f"{base}/decisao", {"resultado": "DEFERIDO_PARCIAL", "data": HOJE.isoformat(), "valor_concedido_mensal": "2.000,00", "retroativo_concedido": "500,00"})
    db.expire_all()
    assert caso.status is StatusCaso.DEFERIDO_PARCIAL and caso.valor_concedido_mensal == D("2000.00")

    n.post(f"{base}/aditivo", {"data_aditivo": HOJE.isoformat(), "valor_concedido_mensal": "2.000,00", "retroativo_concedido": "500,00"})
    db.expire_all()
    assert caso.status is StatusCaso.ADITIVO_PUBLICADO
    exito = db.scalar(select(Cobranca).where(Cobranca.tipo == TipoCobranca.EXITO))
    assert exito.valor == D("1960.00") and exito.parcelas == 3  # 8% × 2.000,00 × 12 + 8% × 500,00
    tela = n.get(base).text
    assert "Cobrança do êxito gerada em 3 parcela(s)" in tela and "1.960,00" in tela


def test_indeferimento_encerra_sem_cobranca(navegador, db, caso_entregue):
    n = navegador("analista")
    base = f"/casos/{caso_entregue.id}"
    n.post(f"{base}/protocolo", {"data": HOJE.isoformat(), "numero": "PROT-9"})
    n.post(f"{base}/decisao", {"resultado": "INDEFERIDO", "data": HOJE.isoformat()})
    db.expire_all()
    assert caso_entregue.status is StatusCaso.INDEFERIDO and db.scalars(select(Cobranca)).all() == []
    assert n.get(base).status_code == 200


# ------------------------------------------------------------------ financeiro


def test_painel_financeiro_pagamento_estorno_e_cancelamento(navegador, db, cobranca_exito, caso_entregue):
    n = navegador("financeiro")
    c = cobranca_exito
    painel = n.get("/financeiro")
    assert painel.status_code == 200 and "Amapá Serviços Gerais Ltda" in painel.text and "3.001,47" in painel.text  # 2.921,47 + 80,00 do retroativo
    detalhe = n.get(f"/financeiro/cobrancas/{c.id}")
    assert detalhe.status_code == 200 and "1ª de 3" in detalhe.text and "EX_HONORARIO_RETROATIVO" in detalhe.text
    assert navegador("analista").get(f"/financeiro/cobrancas/{c.id}").status_code == 403
    assert n.get("/financeiro/cobrancas/9999").status_code == 404

    n.post(f"/financeiro/cobrancas/{c.id}/parcelas/1/pagar", {"pago_em": "data ruim"})
    db.expire_all()
    assert financeiro.valor_pago(c) == D("0")
    n.post(f"/financeiro/cobrancas/{c.id}/parcelas/1/pagar", {"pago_em": HOJE.isoformat()})
    db.expire_all()
    assert financeiro.valor_pago(c) == D("1053.83") and c.status is StatusCobranca.PENDENTE
    assert "Dra. Parceira de Exemplo" in n.get("/financeiro").text  # comissões devidas sobre o que entrou
    n.post(f"/financeiro/cobrancas/{c.id}/cancelar", {"motivo": "Cliente desistiu do aditivo."})
    db.expire_all()
    assert c.status is StatusCobranca.PENDENTE  # com parcela paga, não se cancela
    n.post(f"/financeiro/cobrancas/{c.id}/parcelas/1/desfazer")
    db.expire_all()
    assert financeiro.valor_pago(c) == D("0") and c.status is StatusCobranca.PENDENTE
    n.post(f"/financeiro/cobrancas/{c.id}/cancelar", {"motivo": ""})
    db.expire_all()
    assert c.status is StatusCobranca.PENDENTE  # sem motivo, não cancela
    n.post(f"/financeiro/cobrancas/{c.id}/cancelar", {"motivo": "Lançada em duplicidade."})
    db.expire_all()
    assert c.status is StatusCobranca.CANCELADA
    assert "Lançada em duplicidade." in n.get(f"/financeiro/cobrancas/{c.id}").text
    for situacao in ("abertas", "pagas", "canceladas", "todas", "qualquer"):
        assert n.get(f"/financeiro?situacao={situacao}").status_code == 200
    assert "Amapá Serviços Gerais Ltda" in n.get("/financeiro?situacao=canceladas").text
    assert navegador("comercial").post(f"/financeiro/cobrancas/{c.id}/parcelas/1/pagar", {"pago_em": HOJE.isoformat()}).status_code == 403


def test_confirmar_o_exito_encerra_o_caso_e_trava_o_cancelamento(navegador, db, cobranca_exito, caso_entregue):
    url = f"/casos/{caso_entregue.id}/exito/confirmar"
    assert navegador("analista").post(url).status_code == 403  # o analista não confirma cobrança
    n = navegador("financeiro")
    assert n.post(url, {"voltar": "financeiro"}).headers["location"] == "/financeiro"
    db.expire_all()
    assert caso_entregue.status is StatusCaso.EXITO_COBRADO
    n.post(f"/financeiro/cobrancas/{cobranca_exito.id}/cancelar", {"motivo": "Lançada em duplicidade."})
    db.expire_all()
    assert cobranca_exito.status is StatusCobranca.PENDENTE
    assert "não pode ser cancelada" in n.get(f"/financeiro/cobrancas/{cobranca_exito.id}").text


# ------------------------------------------------------------------ gestão contínua (página do cliente)


def test_ativar_e_encerrar_a_gestao_pela_tela(navegador, db, cliente, usuarios):
    n = navegador("comercial")
    assert 'id="gestao"' in n.get(f"/clientes/{cliente.id}").text
    dados = {"analista_id": str(usuarios["analista"].id), "inicio": "2026-11-01", "valor_mensalidade": "1.500,00", "dia_vencimento": "10",
             "comercial_id": str(usuarios["comercial"].id), "comissao_comercial_pct": "5"}  # fmt: skip
    assert navegador("financeiro").post(f"/clientes/{cliente.id}/gestao/ativar", dados).status_code == 403
    n.post(f"/clientes/{cliente.id}/gestao/ativar", dados | {"valor_mensalidade": "abc"})
    assert db.scalar(select(GestaoContinua)) is None
    n.post(f"/clientes/{cliente.id}/gestao/ativar", dados | {"dia_vencimento": "31"})
    assert db.scalar(select(GestaoContinua)) is None
    assert n.post(f"/clientes/{cliente.id}/gestao/ativar", dados).status_code == 303
    g = db.scalar(select(GestaoContinua))
    assert g.valor_mensalidade == D("1500.00") and g.analista_id == usuarios["analista"].id
    tela = n.get(f"/clientes/{cliente.id}").text
    assert "1.500,00" in tela and "Analista Teste" in tela

    n.post(f"/gestoes/{g.id}/encerrar", {"fim": ""})
    db.expire_all()
    assert g.fim is None
    n.post(f"/gestoes/{g.id}/encerrar", {"fim": "2026-12-31"})
    db.expire_all()
    assert g.fim == date(2026, 12, 31)
    assert n.get(f"/clientes/{cliente.id}").status_code == 200


def test_relatorio_mensal_pela_tela(navegador, db, cliente, gestao_ativa, novo_contrato):
    novo_contrato()
    n = navegador("analista")
    assert navegador("financeiro").post(f"/clientes/{cliente.id}/relatorios", {"competencia": "2026-11"}).status_code == 403
    n.post(f"/clientes/{cliente.id}/relatorios", {"competencia": "2027-03"})  # mês futuro
    n.post(f"/clientes/{cliente.id}/relatorios", {"competencia": "novembro"})
    assert db.scalars(select(RelatorioMensal)).all() == []
    assert n.post(f"/clientes/{cliente.id}/relatorios", {"competencia": "2026-11"}).status_code == 303
    relatorio = db.scalar(select(RelatorioMensal))
    assert relatorio.competencia == date(2026, 11, 1)
    assert f"/relatorios/{relatorio.id}/relatorio.pdf" in n.get(f"/clientes/{cliente.id}").text
    for perfil in PERFIS:  # o relatório é do cliente: toda a equipe pode baixar
        pdf = navegador(perfil).get(f"/relatorios/{relatorio.id}/relatorio.pdf")
        assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF"), perfil
    assert "Relatorio_11222333000181_2026-11.pdf" in pdf.headers["content-disposition"]
    assert _eventos(db, "RELATORIO_MENSAL_BAIXADO") == len(PERFIS)
    assert n.get("/relatorios/9999/relatorio.pdf").status_code == 404


def test_painel_de_alertas(navegador, db, cliente, gestao_ativa, novo_contrato, usuarios):
    contrato = novo_contrato(fim_em_dias=60)
    servico_alertas.emitir(
        db, tipo=TipoAlerta.PRAZO, chave=f"prazo:{contrato.id}:60", assunto="Prazo de protocolo em 60 dias",
        mensagem="Contrato 012/2025 vence em 60 dias.", destinatario=usuarios["analista"], cliente=cliente, contrato=contrato,
    )  # fmt: skip
    db.commit()
    assert db.scalar(select(func.count(Alerta.id))) == 1
    todos = navegador("admin").get("/alertas")
    assert "Prazo de protocolo em 60 dias" in todos.text
    assert "Prazo de protocolo em 60 dias" in navegador("analista").get("/alertas?meus=1").text
    assert "Prazo de protocolo em 60 dias" not in navegador("comercial").get("/alertas?meus=1").text
    assert "Prazo de protocolo em 60 dias" in navegador("analista").get(f"/clientes/{cliente.id}").text


def test_cliente_mostra_contratos_publicados_fora_da_carteira(navegador, radar_sincronizado, cliente):
    tela = navegador("comercial").get(f"/clientes/{cliente.id}").text
    assert "nº 012/2026" in tela and "/importar" in tela and "031/2024" not in tela  # só os vigentes


# ------------------------------------------------------------------ indicadores


def test_indicadores_com_e_sem_movimento(navegador, cobranca_exito):
    for perfil in PERFIS:
        tela = navegador(perfil).get("/indicadores")
        assert tela.status_code == 200 and "Taxa de deferimento" in tela.text, perfil
    assert "100" in tela.text and "3.043,20" in tela.text


def test_indicadores_sem_nenhum_caso(navegador):
    tela = navegador("admin").get("/indicadores")
    assert tela.status_code == 200 and "Taxa de deferimento" in tela.text


# ------------------------------------------------------------------ base curada


def test_indices_cadastro_edicao_e_conferencia(navegador, db, usuarios):
    n = navegador("analista")
    dados = {"nome": "IPCA", "competencia": "2026-11", "numero": "7.000,12345678", "fonte": "Fonte fictícia de teste"}
    assert navegador("comercial").post("/indices", dados).status_code == 403
    for errado, trecho in (
        ({"nome": "XYZ"}, "Escolha o índice"),
        ({"numero": "abc"}, "Número-índice inválido"),
        ({"competencia": ""}, "mês de referência"),
        ({"fonte": ""}, "fonte"),
    ):
        ruim = n.post("/indices", dados | errado)
        assert ruim.status_code == 422 and trecho in ruim.text, trecho
    assert n.post("/indices", dados).status_code == 303
    indice = db.scalar(select(Indice))
    assert indice.nome is NomeIndice.IPCA and indice.competencia == date(2026, 11, 1) and indice.conferido_em is None
    assert "Aguardando conferência" in n.get("/indices").text or "conferir" in n.get("/indices").text.lower()
    edicao = n.get(f"/indices?editar={indice.id}")
    assert edicao.status_code == 200 and "7000,12345678" in edicao.text
    assert n.post("/indices", dados | {"id": str(indice.id), "numero": "7.001,5"}).status_code == 303
    db.expire_all()
    assert indice.valor_numero_indice == D("7001.5")
    assert n.post(f"/indices/{indice.id}/conferir").status_code == 303
    db.expire_all()
    assert indice.conferido_em == HOJE and indice.conferido_por_id == usuarios["analista"].id
    assert "Analista Teste" in navegador("comercial").get("/indices").text
    assert navegador("financeiro").post(f"/indices/{indice.id}/conferir").status_code == 403


def test_ccts_cadastro_edicao_e_conferencia(navegador, db, usuarios):
    n = navegador("analista")
    dados = {"sindicato_laboral": "Sindicato dos Trabalhadores em Asseio de Exemplo", "sindicato_patronal": "", "uf": "AP", "municipio": "Macapá",
             "categoria": "Asseio e conservação", "registro_mediador": "AP000001/2026", "data_base": "2026-11-01",
             "vigencia_inicio": "2026-11-01", "vigencia_fim": "2027-10-31", "fonte": "Documento fictício de teste"}  # fmt: skip
    assert navegador("comercial").post("/ccts/nova", dados).status_code == 403
    for errado, trecho in (({"uf": "ZZ"}, "UF inválida"), ({"data_base": ""}, "data-base"), ({"vigencia_fim": "2026-01-01"}, "anterior ao início")):
        ruim = n.post("/ccts/nova", dados | errado)
        assert ruim.status_code == 422 and trecho in ruim.text, trecho
    assert n.post("/ccts/nova", dados).status_code == 303
    cct = db.scalar(select(Cct))
    assert cct.uf == "AP" and cct.data_base == date(2026, 11, 1) and cct.conferido_em is None
    form = n.get(f"/ccts/{cct.id}/editar")
    assert form.status_code == 200 and "AP000001/2026" in form.text and "2027-10-31" in form.text
    assert n.post(f"/ccts/{cct.id}/conferir").status_code == 303
    db.expire_all()
    assert cct.conferido_em == HOJE
    # alterar derruba a conferência: o dado mudou, alguém precisa olhar de novo
    assert n.post(f"/ccts/{cct.id}/editar", dados | {"municipio": "Santana"}).status_code == 303
    db.expire_all()
    assert cct.municipio == "Santana" and cct.conferido_em is None
    assert n.post(f"/ccts/{cct.id}/editar", dados | {"categoria": ""}).status_code == 422
    assert "Sindicato dos Trabalhadores em Asseio de Exemplo" in navegador("financeiro").get("/ccts").text
    assert n.get("/ccts/9999/editar").status_code == 404


# ------------------------------------------------------------------ equipe


def test_whatsapp_do_usuario_para_os_alertas(navegador, db, usuarios):
    n = navegador("admin")
    analista = usuarios["analista"]
    assert n.post(f"/usuarios/{analista.id}/whatsapp", {"whatsapp": "+55 96 99999-0000"}).status_code == 303
    db.expire_all()
    assert db.get(Usuario, analista.id).whatsapp == "+55 96 99999-0000" and _eventos(db, "USUARIO_WHATSAPP_ALTERADO") == 1
    assert "+55 96 99999-0000" in n.get("/usuarios").text
    n.post(f"/usuarios/{analista.id}/whatsapp", {"whatsapp": ""})
    db.expire_all()
    assert db.get(Usuario, analista.id).whatsapp is None
    assert navegador("analista").post(f"/usuarios/{analista.id}/whatsapp", {"whatsapp": "1"}).status_code == 403


def test_casos_abertos_pela_rotina_aparecem_na_fila(navegador, db, cliente, gestao_ativa, novo_contrato, usuarios):
    """A rotina diária abre o caso em rascunho; ele precisa aparecer para o analista."""
    contrato = novo_contrato(sindicato_laboral="Sindicato dos Trabalhadores em Asseio de Exemplo")
    cct = curada.salvar_cct(
        db, None,
        dict(sindicato_laboral="Sindicato dos Trabalhadores em Asseio de Exemplo", uf="AP", categoria="Asseio e conservação",
             data_base=date(2026, 11, 1), vigencia_inicio=date(2026, 11, 1), vigencia_fim=date(2027, 10, 31), fonte="Documento fictício de teste"),
        usuarios["analista"],
    )  # fmt: skip
    curada.conferir_cct(db, cct, usuarios["analista"], HOJE)
    resumo = gestao.rotina_diaria(db, HOJE)
    assert len(resumo.casos_abertos) == 1
    caso = db.scalar(select(Caso).where(Caso.contrato_id == contrato.id))
    assert caso.status is StatusCaso.RASCUNHO
    assert navegador("analista").get(f"/casos/{caso.id}").status_code == 200
    assert "CCT nova" in navegador("analista").get("/alertas").text or "convenção" in navegador("analista").get("/alertas").text.lower()


# ------------------------------------------------------------------ erros que voltam para a tela


def test_erros_de_preenchimento_no_financeiro_voltam_como_aviso(navegador, db, cobranca_exito, caso_entregue, gestao_ativa):
    n = navegador("financeiro")
    base = f"/casos/{caso_entregue.id}"
    bons = {"valor_fixo": "", "percentual_exito": "8", "parcelas_exito": "3", "comercial_id": "", "comissao_comercial_pct": "5",
            "advogado_parceiro": "", "comissao_advogado_pct": "15"}  # fmt: skip
    for errado, trecho in (
        ({"parcelas_exito": "três"}, "Informe o número de parcelas"),
        ({"comercial_id": "9999"}, "Comercial não encontrado"),
        ({"percentual_exito": ""}, "Informe o percentual de êxito"),
        ({"valor_fixo": "dois mil"}, "Valor inválido em o valor fixo"),
    ):
        assert n.post(f"{base}/honorarios", bons | errado).status_code == 303
        assert trecho in n.get(base).text, trecho
    # com o êxito já cobrado, as condições não mudam mais
    n.post(f"{base}/honorarios", bons | {"percentual_exito": "10"})
    assert db.scalar(select(Honorarios)).percentual_exito == D("8")
    assert f'action="{base}/honorarios"' not in n.get(base).text  # e o formulário some da tela

    n.post(f"/financeiro/cobrancas/{cobranca_exito.id}/parcelas/2/desfazer")  # a parcela 2 não foi paga
    assert "Parcela paga não encontrada." in n.get(f"/financeiro/cobrancas/{cobranca_exito.id}").text
    n.post(f"{base}/exito/confirmar")
    n.post(f"{base}/exito/confirmar")  # de novo: o caso já está encerrado
    assert "não há êxito a confirmar" in n.get(base).text

    # mensalidade da Gestão Contínua aparece no painel com a competência
    financeiro.gerar_mensalidade(db, gestao_ativa, date(2026, 12, 1))
    db.commit()
    painel = n.get("/financeiro").text
    assert "Gestão Contínua · 12/2026" in painel and "1.500,00" in painel


def test_erros_de_preenchimento_no_acompanhamento_e_no_comercial(navegador, db, caso_entregue, prospect, radar_sincronizado):
    n = navegador("analista")
    base = f"/casos/{caso_entregue.id}"
    n.post(f"{base}/protocolo", {"data": "11/12/2026", "numero": "PROT-1"})  # data fora do formato do campo
    db.expire_all()
    assert caso_entregue.status is StatusCaso.ENTREGUE
    n.post(f"{base}/protocolo", {"data": HOJE.isoformat(), "numero": "PROT-1"})
    n.post(f"{base}/decisao", {"resultado": "DEFERIDO", "data": HOJE.isoformat(), "valor_concedido_mensal": "três mil"})
    db.expire_all()
    assert caso_entregue.status is StatusCaso.PROTOCOLADO and "Valor inválido em o acréscimo mensal concedido" in n.get(base).text

    c = navegador("comercial")
    c.post(f"/comercial/prospects/{prospect.id}/contato", {"email": "sem-arroba"})
    assert "E-mail inválido." in c.get(f"/comercial/prospects/{prospect.id}").text
    # prospectar de novo o mesmo fornecedor leva ao prospect que já existe, sem duplicar
    publicado = _publicado(db, "90000501000160-2-000004/2026")
    assert c.post(f"/radar/contratos/{publicado.id}/prospectar").headers["location"] == f"/comercial/prospects/{prospect.id}"
    assert db.scalar(select(func.count(Prospect.id))) == 1
