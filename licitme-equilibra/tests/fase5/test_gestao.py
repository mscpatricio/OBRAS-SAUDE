"""Gestão Contínua: contratação, rotina diária (prazos, CCT nova, índice novo), alertas e
fechamento mensal (mensalidade e relatório)."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import httpx
import pytest
from sqlalchemy import func, select

from app.base_curada import indices as curada
from app.db.models import Alerta, Caso, Cct, Cobranca, ContratoPncp, Evento, Impedimento, Indice, RelatorioMensal
from app.dominio.enums import NomeIndice, Produto, StatusAlerta, StatusCaso, TipoAlerta, TipoCobranca
from app.radar import alertas
from app.servicos import financeiro, gestao
from app.servicos.gestao import ErroDeGestao
from tests.fase5.conftest import HOJE

D = Decimal
SINDICATO = "Sindicato dos Trabalhadores em Asseio e Conservação de Exemplo"


def _ativar(db, cliente, usuarios, **mudancas):
    padrao = dict(
        analista=usuarios["analista"], inicio=date(2026, 11, 1), valor_mensalidade=D("1500.00"), dia_vencimento=10,
        comercial=usuarios["comercial"], comissao_comercial_pct=D("5"), usuario=usuarios["comercial"], hoje=HOJE,
    )  # fmt: skip
    return gestao.ativar(db, cliente, **(padrao | mudancas))


def _cct(db, usuarios, data_base=date(2026, 11, 1), conferida=True, sindicato=SINDICATO) -> Cct:
    cct = curada.salvar_cct(
        db, None,
        dict(sindicato_laboral=sindicato, uf="ap", categoria="Asseio e conservação", data_base=data_base,
             vigencia_inicio=data_base, vigencia_fim=date(data_base.year + 1, data_base.month, 1) - timedelta(days=1),
             fonte="Documento fictício de teste", registro_mediador="AP000001/2026"),
        usuarios["analista"],
    )  # fmt: skip
    if conferida:
        curada.conferir_cct(db, cct, usuarios["analista"], HOJE)
    return cct


def _indice(db, usuarios, competencia, conferido=True, nome=NomeIndice.IPCA) -> Indice:
    i = curada.salvar_indice(db, None, nome=nome, competencia=competencia, numero=D("7000.12345678"), fonte="Fonte fictícia de teste", usuario=usuarios["analista"])
    if conferido:
        curada.conferir_indice(db, i, usuarios["analista"], HOJE)
    return i


class CanalDeTeste:
    nome = "teste"

    def __init__(self, falhar: bool = False):
        self.enviados, self.falhar = [], falhar

    def enviar(self, destinatario, assunto, mensagem):
        if self.falhar:
            raise alertas.ErroDeEnvio("teste: canal fora do ar")
        self.enviados.append((destinatario.email, assunto, mensagem))


# ------------------------------------------------------------------ contratação


def test_ativar_e_encerrar_a_gestao(db, cliente, usuarios):
    g = _ativar(db, cliente, usuarios)
    assert g.vigente_em(HOJE) and gestao.gestao_do_cliente(db, cliente.id, HOJE).id == g.id
    assert [x.id for x in gestao.gestoes_vigentes(db, HOJE)] == [g.id]
    with pytest.raises(ErroDeGestao, match="já tem Gestão Contínua"):
        _ativar(db, cliente, usuarios)
    with pytest.raises(ErroDeGestao, match="admin ou o comercial"):
        gestao.encerrar(db, g, HOJE, usuarios["analista"])
    with pytest.raises(ErroDeGestao, match="anterior ao início"):
        gestao.encerrar(db, g, date(2026, 10, 1), usuarios["admin"])
    gestao.encerrar(db, g, HOJE - timedelta(days=1), usuarios["admin"])
    assert not g.vigente_em(HOJE) and gestao.gestoes_vigentes(db, HOJE) == [] and gestao.gestao_do_cliente(db, cliente.id, HOJE) is None
    with pytest.raises(ErroDeGestao, match="já tem data de encerramento"):
        gestao.encerrar(db, g, HOJE, usuarios["admin"])
    assert _ativar(db, cliente, usuarios, inicio=HOJE).id != g.id  # pode contratar de novo depois de encerrada


@pytest.mark.parametrize(
    "mudanca, trecho",
    [
        (dict(usuario="analista"), "admin ou o comercial"),
        (dict(analista=None), "analista responsável"),
        (dict(valor_mensalidade=D("0")), "valor da mensalidade"),
        (dict(dia_vencimento=31), "entre 1 e 28"),
        (dict(comissao_comercial_pct=D("120")), "entre 0 e 100"),
        (dict(comercial="analista"), "perfil comercial"),
    ],
)
def test_ativacao_invalida(db, cliente, usuarios, mudanca, trecho):
    mudanca = {k: (usuarios[v] if isinstance(v, str) else v) for k, v in mudanca.items()}
    with pytest.raises(ErroDeGestao, match=trecho):
        _ativar(db, cliente, usuarios, **mudanca)


# ------------------------------------------------------------------ rotina diária


def test_marcos_do_prazo():
    assert [gestao.marco_do_prazo(d) for d in (-1, 0, 30, 31, 60, 61, 90, 91)] == [None, 30, 30, 60, 60, 90, 90, None]


def test_alerta_de_prazo_sai_uma_vez_por_marco(db, cliente, usuarios, novo_contrato):
    _ativar(db, cliente, usuarios)
    contrato = novo_contrato(fim_em_dias=86)  # data-limite em 85 dias → marco de 90
    novo_contrato(orgao="Prefeitura de Exemplo", numero="099/2025", fim_em_dias=400)  # longe: sem alerta
    canal = CanalDeTeste()
    r = gestao.rotina_diaria(db, HOJE, canais=[canal])
    assert r.clientes == 1 and len(r.alertas) == 1 and r.casos_abertos == []
    a = r.alertas[0]
    assert (a.tipo, a.status, a.canais, a.contrato_id) == (TipoAlerta.PRAZO, StatusAlerta.ENVIADO, "teste", contrato.id)
    assert "Faltam 85 dia(s)" in a.assunto and canal.enviados[0][0] == "analista@licitme.test"
    assert "antes da prorrogação" in a.mensagem and "CPF" not in a.mensagem
    assert gestao.rotina_diaria(db, HOJE, canais=[canal]).alertas == []  # no mesmo marco, não repete
    # 26 dias depois a data-limite está a 59 dias: novo marco (60), novo alerta
    depois = gestao.rotina_diaria(db, HOJE + timedelta(days=26), canais=[canal])
    assert len(depois.alertas) == 1 and "Faltam 59 dia(s)" in depois.alertas[0].assunto
    assert db.scalar(select(func.count(Alerta.id))) == 2 and len(canal.enviados) == 2


def test_sem_gestao_vigente_a_rotina_nao_vigia_o_cliente(db, cliente, usuarios, novo_contrato):
    novo_contrato(fim_em_dias=20)
    assert gestao.rotina_diaria(db, HOJE).alertas == []
    _ativar(db, cliente, usuarios, inicio=HOJE + timedelta(days=5))  # ainda não começou
    r = gestao.rotina_diaria(db, HOJE)
    assert r.clientes == 0 and r.alertas == []


def test_cct_nova_conferida_abre_caso_de_repactuacao(db, cliente, usuarios, novo_contrato):
    g = _ativar(db, cliente, usuarios)
    contrato = novo_contrato(sindicato_laboral="SINDICATO DOS TRABALHADORES EM ASSEIO E CONSERVACAO DE EXEMPLO", data_base_cct=date(2025, 11, 1))
    pendente = _cct(db, usuarios, conferida=False)
    assert gestao.rotina_diaria(db, HOJE).casos_abertos == []  # CCT sem conferência não conta
    curada.conferir_cct(db, pendente, usuarios["analista"], HOJE)

    r = gestao.rotina_diaria(db, HOJE)
    caso = r.casos_abertos[0]
    assert (caso.produto, caso.status, caso.contrato_id, caso.analista_id) == (Produto.P2, StatusCaso.RASCUNHO, contrato.id, g.analista_id)
    alerta = r.alertas[0]
    assert alerta.tipo is TipoAlerta.CCT_NOVA and alerta.caso_id == caso.id and alerta.status is StatusAlerta.REGISTRADO
    assert "data-base 01/11/2026" in alerta.assunto and f"caso nº {caso.id}" in alerta.mensagem
    assert db.scalar(select(func.count(Evento.id)).where(Evento.acao == "CASO_ABERTO_PELA_GESTAO")) == 1
    # no dia seguinte, nada de novo: a mesma CCT não abre outro caso
    de_novo = gestao.rotina_diaria(db, HOJE + timedelta(days=1))
    assert de_novo.casos_abertos == [] and de_novo.alertas == []
    assert db.scalar(select(func.count(Caso.id))) == 1


def test_cct_que_nao_e_nova_ou_de_outro_sindicato_nao_abre_caso(db, cliente, usuarios, novo_contrato):
    _ativar(db, cliente, usuarios)
    contrato = novo_contrato(sindicato_laboral=SINDICATO, data_base_cct=date(2026, 11, 1))
    _cct(db, usuarios, data_base=date(2026, 11, 1))  # a que o contrato já registra
    _cct(db, usuarios, data_base=date(2026, 12, 1), sindicato="Sindicato dos Vigilantes de Exemplo")
    assert gestao.cct_nova_para(db, contrato) is None
    sem_sindicato = novo_contrato(orgao="Prefeitura de Exemplo", numero="050/2025")
    assert gestao.cct_nova_para(db, sem_sindicato) is None
    assert gestao.rotina_diaria(db, HOJE).casos_abertos == []


def test_cct_nova_com_caso_em_andamento_so_avisa(db, cliente, usuarios, novo_contrato):
    _ativar(db, cliente, usuarios)
    contrato = novo_contrato(sindicato_laboral=SINDICATO, data_base_cct=date(2025, 11, 1))
    aberto = Caso(cliente_id=cliente.id, contrato_id=contrato.id, produto=Produto.P2, status=StatusCaso.CALCULANDO)
    db.add(aberto)
    db.commit()
    _cct(db, usuarios)
    r = gestao.rotina_diaria(db, HOJE)
    assert r.casos_abertos == [] and r.alertas[0].caso_id == aberto.id and "nenhum caso novo foi aberto" in r.alertas[0].mensagem


def test_conflito_de_interesse_barra_a_abertura_automatica(db, cliente, usuarios, novo_contrato):
    _ativar(db, cliente, usuarios)
    contrato = novo_contrato(sindicato_laboral=SINDICATO, data_base_cct=date(2025, 11, 1))
    db.add(Impedimento(membro_equipe="Fulano", orgao_id=contrato.orgao_id, motivo="Vínculo fictício", inicio=HOJE - timedelta(days=1)))
    db.commit()
    _cct(db, usuarios)
    r = gestao.rotina_diaria(db, HOJE)
    assert r.casos_abertos == [] and db.scalar(select(func.count(Caso.id))) == 0
    assert r.alertas[0].tipo is TipoAlerta.CASO_NAO_ABERTO and "conflito de interesse" in r.alertas[0].assunto
    assert db.scalar(select(func.count(Evento.id)).where(Evento.acao == "CASO_BLOQUEADO_IMPEDIMENTO")) == 1
    assert gestao.rotina_diaria(db, HOJE).alertas == []  # avisa uma vez


def test_analista_inativo_nao_recebe_caso_automatico(db, cliente, usuarios, novo_contrato):
    _ativar(db, cliente, usuarios)
    novo_contrato(sindicato_laboral=SINDICATO, data_base_cct=date(2025, 11, 1))
    _cct(db, usuarios)
    usuarios["analista"].ativo = False
    db.commit()
    canal = CanalDeTeste()
    r = gestao.rotina_diaria(db, HOJE, canais=[canal])
    assert r.casos_abertos == [] and r.alertas[0].tipo is TipoAlerta.CASO_NAO_ABERTO and "analista ativo" in r.alertas[0].mensagem
    assert canal.enviados == [] and r.alertas[0].status is StatusAlerta.REGISTRADO  # inativo não recebe envio


def test_indice_do_aniversario_abre_reajuste(db, cliente, usuarios, novo_contrato):
    _ativar(db, cliente, usuarios, inicio=date(2026, 11, 1))
    # orçamento de 20/11/2025 → aniversário em 20/11/2026; exige o IPCA de 10/2026 (ou mais novo) conferido
    contrato = novo_contrato(indice_reajuste=NomeIndice.IPCA, data_orcamento=date(2025, 11, 20), fim_em_dias=400)
    assert gestao.aniversario_do_reajuste(contrato, HOJE, date(2026, 11, 1)) == date(2026, 11, 20)
    _indice(db, usuarios, date(2026, 9, 1))  # antigo demais
    _indice(db, usuarios, date(2026, 10, 1), conferido=False)
    _indice(db, usuarios, date(2026, 10, 1), nome=NomeIndice.INPC)  # outro índice
    assert gestao.rotina_diaria(db, HOJE).casos_abertos == []
    curada.conferir_indice(db, db.scalar(select(Indice).where(Indice.nome == NomeIndice.IPCA, Indice.competencia == date(2026, 10, 1))), usuarios["analista"], HOJE)
    r = gestao.rotina_diaria(db, HOJE)
    caso = r.casos_abertos[0]
    assert (caso.produto, caso.status, caso.contrato_id) == (Produto.P5, StatusCaso.RASCUNHO, contrato.id)
    assert r.alertas[0].tipo is TipoAlerta.INDICE_NOVO and "IPCA de 10/2026" in r.alertas[0].assunto
    assert gestao.rotina_diaria(db, HOJE).casos_abertos == []


def test_aniversario_do_reajuste_fora_do_alcance(db, cliente, novo_contrato):
    sem_indice = novo_contrato(numero="1", data_orcamento=date(2025, 11, 20))
    assert gestao.aniversario_do_reajuste(sem_indice, HOJE, date(2026, 1, 1)) is None
    sem_base = novo_contrato(numero="2", indice_reajuste=NomeIndice.IPCA)
    assert gestao.aniversario_do_reajuste(sem_base, HOJE, date(2026, 1, 1)) is None
    recente = novo_contrato(numero="3", indice_reajuste=NomeIndice.IPCA, data_orcamento=date(2026, 3, 1))
    assert gestao.aniversario_do_reajuste(recente, HOJE, date(2026, 1, 1)) is None  # ainda não fez 12 meses
    antigo = novo_contrato(numero="4", indice_reajuste=NomeIndice.IPCA, data_orcamento=date(2023, 11, 20))
    assert gestao.aniversario_do_reajuste(antigo, HOJE, date(2026, 1, 1)) == date(2026, 11, 20)  # o último, não o primeiro
    assert gestao.aniversario_do_reajuste(antigo, HOJE, date(2026, 12, 1)) is None  # anterior ao início da gestão
    # aniversário anterior ao início da vigência do contrato não conta
    velho = novo_contrato(numero="5", indice_reajuste=NomeIndice.IPCA, data_orcamento=date(2025, 5, 1))
    assert velho.inicio_vigencia > date(2026, 5, 1)
    assert gestao.aniversario_do_reajuste(velho, HOJE, date(2026, 1, 1)) is None


def test_rotina_diaria_tambem_sincroniza_o_radar(db, fonte, orgaos_monitorados):
    r = gestao.rotina_diaria(db, HOJE, fonte=fonte)
    assert [s.novos for s in r.sincronizacoes] == [2, 4] and db.scalar(select(func.count(ContratoPncp.id))) == 6


# ------------------------------------------------------------------ canais de alerta


def test_canal_com_falha_nao_impede_o_registro(db, cliente, usuarios, novo_contrato):
    _ativar(db, cliente, usuarios)
    novo_contrato(fim_em_dias=20)
    bom, ruim = CanalDeTeste(), CanalDeTeste(falhar=True)
    a = gestao.rotina_diaria(db, HOJE, canais=[ruim, bom]).alertas[0]
    assert (a.status, a.canais, a.erro) == (StatusAlerta.FALHOU, "teste", "teste: canal fora do ar") and len(bom.enviados) == 1


def test_canais_da_configuracao(config):
    assert alertas.canais_da_config(config) == []
    completos = config.model_copy(update=dict(smtp_host="smtp.exemplo", smtp_remetente="equilibra@exemplo", whatsapp_url="https://zap.exemplo/enviar", whatsapp_token="t"))
    assert [c.nome for c in alertas.canais_da_config(completos)] == ["email", "whatsapp"]


def test_canal_whatsapp_envia_para_o_provedor_configurado(usuarios):
    vistos = []

    def provedor(req: httpx.Request) -> httpx.Response:
        vistos.append(req)
        return httpx.Response(200 if req.headers.get("authorization") == "Bearer segredo" else 401)

    analista = usuarios["analista"]
    canal = alertas.CanalWhatsapp("https://zap.exemplo/enviar", "segredo", transporte=httpx.MockTransport(provedor))
    with pytest.raises(alertas.ErroDeEnvio, match="não tem número"):
        canal.enviar(analista, "Assunto", "Mensagem")
    analista.whatsapp = "+5596999990000"
    canal.enviar(analista, "Assunto", "Mensagem")
    import json

    assert json.loads(vistos[0].content) == {"para": "+5596999990000", "mensagem": "Assunto\n\nMensagem"}
    with pytest.raises(alertas.ErroDeEnvio, match="respondeu 401"):
        alertas.CanalWhatsapp("https://zap.exemplo/enviar", "errado", transporte=httpx.MockTransport(provedor)).enviar(analista, "A", "M")

    def fora_do_ar(req):
        raise httpx.ConnectError("sem rede", request=req)

    with pytest.raises(alertas.ErroDeEnvio, match="ConnectError"):
        alertas.CanalWhatsapp("https://zap.exemplo/enviar", "", transporte=httpx.MockTransport(fora_do_ar)).enviar(analista, "A", "M")


def test_canal_email_monta_a_mensagem(monkeypatch, usuarios):
    enviadas = []

    class ServidorFalso:
        def __init__(self, host, porta, timeout):
            self.host = host
            if host == "fora.exemplo":
                raise OSError("sem rota")

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def starttls(self, context):
            enviadas.append("tls")

        def login(self, usuario, senha):
            enviadas.append(("login", usuario))

        def send_message(self, mensagem):
            enviadas.append(mensagem)

    monkeypatch.setattr(alertas.smtplib, "SMTP", ServidorFalso)
    alertas.CanalEmail("smtp.exemplo", 587, "conta", "senha", "equilibra@exemplo").enviar(usuarios["analista"], "Prazo", "Faltam 30 dias.")
    mensagem = enviadas[-1]
    assert enviadas[:2] == ["tls", ("login", "conta")] and mensagem["To"] == "analista@licitme.test"
    assert mensagem["Subject"] == "[EQUILIBRA] Prazo" and "Faltam 30 dias." in mensagem.get_content()
    with pytest.raises(alertas.ErroDeEnvio, match="e-mail: OSError"):
        alertas.CanalEmail("fora.exemplo", 25, "", "", "equilibra@exemplo", tls=False).enviar(usuarios["analista"], "A", "M")


# ------------------------------------------------------------------ fechamento mensal


def test_rotina_mensal_gera_mensalidade_e_relatorio_uma_vez(db, cliente, usuarios, novo_contrato):
    g = _ativar(db, cliente, usuarios, inicio=date(2026, 11, 15))
    contrato = novo_contrato(fim_em_dias=86, valor_mensal=D("42715.00"))
    db.add(Caso(cliente_id=cliente.id, contrato_id=contrato.id, produto=Produto.P2, status=StatusCaso.EXITO_COBRADO, valor_concedido_mensal=D("3043.20"), data_aditivo=date(2026, 11, 20)))
    db.add(Caso(cliente_id=cliente.id, contrato_id=contrato.id, produto=Produto.P5, status=StatusCaso.CALCULANDO))
    db.commit()

    r = gestao.rotina_mensal(db, HOJE)
    mensalidade, relatorio = r.mensalidades[0], r.relatorios[0]
    assert (mensalidade.tipo, mensalidade.valor, mensalidade.competencia, mensalidade.gestao_id) == (TipoCobranca.MENSALIDADE, D("1500.00"), date(2026, 12, 1), g.id)
    assert financeiro.parcelas_de(mensalidade)[0].vencimento == date(2026, 12, 10) and mensalidade.caso_id is None
    assert relatorio.competencia == date(2026, 11, 1)
    d = relatorio.dados_json
    assert d["resumo"] == {"contratos_vigentes": 1, "casos_em_andamento": 1, "prazos_ate_90_dias": 1, "concedido_mensal_acumulado": "3043.20"}
    assert d["contratos"][0]["numero"] == "012/2025" and d["contratos"][0]["dias_restantes"] == 85 and d["contratos"][0]["nivel"] == "amarelo"
    assert [c["produto"] for c in d["casos"]] == ["Reajuste Expresso"]  # o encerrado sem movimento no mês não entra
    # de novo no mesmo mês: nada em dobro
    de_novo = gestao.rotina_mensal(db, HOJE + timedelta(days=3))
    assert de_novo.mensalidades == [] and de_novo.relatorios == []
    assert db.scalar(select(func.count(Cobranca.id))) == 1 and db.scalar(select(func.count(RelatorioMensal.id))) == 1
    # comissão do comercial sobre a mensalidade: 5% × 1.500,00 = 75,00 (nada devido antes do pagamento)
    comissao = financeiro.comissoes([mensalidade])[0]
    assert (comissao.papel, comissao.prevista, comissao.devida) == ("comercial", D("75.00"), D("0.00"))
    # mês seguinte: nova mensalidade e o relatório de dezembro
    janeiro = gestao.rotina_mensal(db, date(2027, 1, 4))
    assert janeiro.mensalidades[0].competencia == date(2027, 1, 1) and janeiro.relatorios[0].competencia == date(2026, 12, 1)


def test_mensalidade_respeita_a_vigencia_da_gestao(db, cliente, usuarios):
    g = _ativar(db, cliente, usuarios, inicio=date(2026, 12, 20))
    r = gestao.rotina_mensal(db, HOJE)
    assert len(r.mensalidades) == 1 and r.relatorios == []  # começa em dezembro: cobra dezembro, sem relatório de novembro
    gestao.encerrar(db, g, date(2026, 12, 31), usuarios["admin"])
    assert gestao.rotina_mensal(db, date(2027, 1, 2)).mensalidades == []  # janeiro já está fora
    assert financeiro.gerar_mensalidade(db, g, date(2026, 11, 1)) is None  # antes do início


def test_relatorio_mostra_o_que_andou_no_mes(db, cliente, usuarios, caso_entregue):
    from app.servicos import acompanhamento as acomp

    antes = gestao.dados_do_relatorio(db, cliente, HOJE, HOJE, "UTC")
    assert antes["casos"][0]["data_limite"] == caso_entregue.data_limite_protocolo.isoformat()  # ainda falta protocolar
    acomp.registrar_protocolo(db, caso_entregue, data=HOJE, numero="P-1", usuario=usuarios["analista"], hoje=HOJE)
    d = gestao.dados_do_relatorio(db, cliente, HOJE, HOJE, "UTC")
    assert d["casos"][0]["data_limite"] is None  # protocolado: o prazo deixa de ser pendência do pedido
    assert d["casos"][0]["movimentos"][0]["de"] == "Entregue" and d["casos"][0]["movimentos"][0]["para"] == "Protocolado"
    assert d["casos"][0]["valor_pedido_mensal"] == "3043.20" and d["alertas"] == []
    with pytest.raises(ErroDeGestao, match="mês futuro"):
        gestao.gerar_relatorio(db, cliente, date(2027, 1, 1), HOJE)
    primeiro = gestao.gerar_relatorio(db, cliente, HOJE, HOJE, usuario=usuarios["analista"])
    assert gestao.gerar_relatorio(db, cliente, HOJE, HOJE + timedelta(days=5)).id == primeiro.id  # não é refeito
