"""Fase 6 — base curada do 6x1 e do tributário: alíquotas, faixas de jornada e parâmetros
legais. Tudo o que entra em cálculo passa por cadastro com fonte e conferência de uma pessoa.
Os valores destes testes são FICTÍCIOS."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.base_curada import parametros as servico
from app.base_curada.indices import ErroDeBaseCurada
from app.db.models import AliquotaTributaria, Evento, FaixaJornada, ParametroLegal
from app.dominio.enums import ParametroLegal as Chave
from app.dominio.enums import Tributo
from tests.producao import apoio

D = Decimal
FONTE = "Fonte fictícia, consultada em 11/12/2026"


def _aliquota(db, usuario, **mudancas):
    dados = dict(tributo=Tributo.CBS, ano=2027, valor=D("9"), municipio="", observacao="", fonte=FONTE, usuario=usuario)
    return servico.salvar_aliquota(db, mudancas.pop("existente", None), **(dados | mudancas))


# ------------------------------------------------------------------ serviço


def test_aliquota_so_vale_depois_de_conferida_e_alterar_desfaz_a_conferencia(db, usuarios):
    analista, admin = usuarios["analista"], usuarios["admin"]
    cbs = _aliquota(db, analista)
    assert cbs.conferido_em is None and servico.aliquotas_conferidas(db, 2027) == [] and servico.anos_com_aliquota(db) == []
    servico.conferir_aliquota(db, cbs, admin, apoio.HOJE)
    assert (cbs.conferido_em, cbs.conferido_por_id) == (apoio.HOJE, admin.id)
    assert servico.aliquotas_conferidas(db, 2027) == [cbs] and servico.anos_com_aliquota(db) == [2027]

    _aliquota(db, analista, existente=cbs, valor=D("9.5"), observacao="Alíquota de teste revista")
    assert cbs.aliquota == D("9.5") and cbs.conferido_em is None and cbs.conferido_por_id is None
    assert servico.aliquotas_conferidas(db, 2027) == []
    assert db.scalars(select(Evento.acao).where(Evento.entidade == "aliquota").order_by(Evento.id)).all() == [
        "ALIQUOTA_CADASTRADA", "ALIQUOTA_CONFERIDA", "ALIQUOTA_ALTERADA",
    ]  # fmt: skip


def test_aliquota_local_convive_com_a_geral_e_duplicata_e_recusada(db, usuarios):
    analista = usuarios["analista"]
    geral = _aliquota(db, analista, tributo=Tributo.ISS, valor=D("5"))
    local = _aliquota(db, analista, tributo=Tributo.ISS, valor=D("3"), municipio="  Macapá-AP ")
    assert local.municipio == "Macapá-AP" and servico.rotulo_da_aliquota(local) == "ISS de 2027 (Macapá-AP)"
    assert servico.rotulo_da_aliquota(geral) == "ISS de 2027"
    with pytest.raises(ErroDeBaseCurada, match="Já existe alíquota de ISS de 2027 \\(Macapá-AP\\)"):
        _aliquota(db, analista, tributo=Tributo.ISS, municipio="macapá-ap")
    with pytest.raises(ErroDeBaseCurada, match="Já existe alíquota de ISS de 2027"):
        _aliquota(db, analista, tributo=Tributo.ISS)
    _aliquota(db, analista, existente=local, tributo=Tributo.ISS, valor=D("2"), municipio="Macapá-AP")  # alterar a própria linha pode
    assert local.aliquota == D("2")


@pytest.mark.parametrize(
    ("mudancas", "mensagem"),
    [
        ({"ano": None}, "Informe o ano"),
        ({"ano": 1800}, "Informe o ano"),
        ({"valor": None}, "Informe a alíquota"),
        ({"valor": D("-1")}, "fora do aceito"),
        ({"valor": D("100.01")}, "fora do aceito"),
        ({"fonte": "  "}, "Informe a fonte da alíquota"),
    ],
)
def test_aliquota_invalida_e_recusada(db, usuarios, mudancas, mensagem):
    with pytest.raises(ErroDeBaseCurada, match=mensagem):
        _aliquota(db, usuarios["analista"], **mudancas)
    assert db.scalars(select(AliquotaTributaria)).all() == []


def test_faixa_de_jornada_cadastro_conferencia_e_alteracao(db, usuarios):
    analista = usuarios["analista"]
    nova = servico.salvar_faixa(db, None, vigente_desde=date(2027, 1, 1), jornada=D("40"), dias=D("5"), fonte=FONTE, usuario=analista)
    antiga = servico.salvar_faixa(db, None, vigente_desde=date(2000, 1, 1), jornada=D("44"), dias=D("6"), fonte=FONTE, usuario=analista)
    assert servico.faixas(db) == [antiga, nova]  # em ordem de vigência
    servico.conferir_faixa(db, nova, analista, apoio.HOJE)
    assert nova.conferido_em == apoio.HOJE and nova.conferido_por_id == analista.id
    servico.salvar_faixa(db, nova, vigente_desde=date(2027, 1, 1), jornada=D("42"), dias=D("5"), fonte=FONTE, usuario=analista)
    assert nova.jornada_maxima_semanal == D("42") and nova.conferido_em is None

    with pytest.raises(ErroDeBaseCurada, match="Já existe uma faixa de jornada com início em 01/01/2000"):
        servico.salvar_faixa(db, None, vigente_desde=date(2000, 1, 1), jornada=D("44"), dias=D("6"), fonte=FONTE, usuario=analista)
    for mudanca, mensagem in (
        ({"vigente_desde": None}, "Informe a data"),
        ({"jornada": D("0")}, "fora do aceito"),
        ({"jornada": D("169")}, "fora do aceito"),
        ({"dias": D("8")}, "fora do aceito"),
        ({"dias": None}, "Informe os dias de trabalho"),
        ({"fonte": ""}, "Informe a fonte da jornada"),
    ):
        dados = dict(vigente_desde=date(2030, 1, 1), jornada=D("40"), dias=D("5"), fonte=FONTE, usuario=analista)
        with pytest.raises(ErroDeBaseCurada, match=mensagem):
            servico.salvar_faixa(db, None, **(dados | mudanca))
    assert len(db.scalars(select(FaixaJornada)).all()) == 2


def test_parametro_legal_um_por_chave_com_data_ou_numero(db, usuarios):
    analista = usuarios["analista"]
    p = servico.salvar_parametro(db, chave=Chave.PROMULGACAO_JORNADA, numero=D("7"), data=date(2026, 5, 1), fonte=FONTE, usuario=analista)
    assert (p.valor_data, p.valor_numero) == (date(2026, 5, 1), None) and servico.valor_do_parametro(p) == date(2026, 5, 1)
    assert servico.parametro_conferido(db, Chave.PROMULGACAO_JORNADA) is None
    servico.conferir_parametro(db, p, analista, apoio.HOJE)
    assert servico.parametro_conferido(db, Chave.PROMULGACAO_JORNADA) is p

    # salvar de novo altera o mesmo registro e desfaz a conferência
    de_novo = servico.salvar_parametro(db, chave=Chave.PROMULGACAO_JORNADA, numero=None, data=date(2026, 6, 1), fonte=FONTE, usuario=analista)
    assert de_novo is p and p.valor_data == date(2026, 6, 1) and p.conferido_em is None
    assert len(db.scalars(select(ParametroLegal)).all()) == 1

    carencia = servico.salvar_parametro(db, chave=Chave.CARENCIA_TERCEIRIZADOS_MESES, numero=D("6"), data=date(2026, 1, 1), fonte=FONTE, usuario=analista)
    assert (carencia.valor_numero, carencia.valor_data) == (D("6"), None) and servico.valor_do_parametro(carencia) == D("6")
    limite = servico.salvar_parametro(db, chave=Chave.LIMITE_HORAS_EXTRAS_SEMANA, numero=D("7.5"), data=None, fonte=FONTE, usuario=analista)
    assert limite.valor_numero == D("7.5")  # horas podem ser fracionárias; meses e dias, não
    assert set(servico.parametros(db)) == {Chave.PROMULGACAO_JORNADA, Chave.CARENCIA_TERCEIRIZADOS_MESES, Chave.LIMITE_HORAS_EXTRAS_SEMANA}

    for chave, numero, data, mensagem in (
        (Chave.PROMULGACAO_JORNADA, None, None, "informe a data"),
        (Chave.CARENCIA_TERCEIRIZADOS_MESES, D("6.5"), None, "número inteiro"),
        (Chave.PRAZO_DECISAO_TRIBUTARIA_DIAS, None, None, "Informe o valor"),
        (Chave.PRAZO_DECISAO_TRIBUTARIA_DIAS, D("-1"), None, "fora do aceito"),
    ):
        with pytest.raises(ErroDeBaseCurada, match=mensagem):
            servico.salvar_parametro(db, chave=chave, numero=numero, data=data, fonte=FONTE, usuario=analista)
    with pytest.raises(ErroDeBaseCurada, match="Informe a fonte do parâmetro"):
        servico.salvar_parametro(db, chave=Chave.PRAZO_DECISAO_TRIBUTARIA_DIAS, numero=D("90"), data=None, fonte="", usuario=analista)


@pytest.mark.parametrize("perfil", ["comercial", "financeiro"])
def test_so_admin_e_analista_mantem_a_base(db, usuarios, perfil):
    intruso = usuarios[perfil]
    cbs = _aliquota(db, usuarios["analista"])
    for tentativa in (
        lambda: _aliquota(db, intruso, tributo=Tributo.IBS),
        lambda: servico.conferir_aliquota(db, cbs, intruso, apoio.HOJE),
        lambda: servico.salvar_faixa(db, None, vigente_desde=date(2027, 1, 1), jornada=D("40"), dias=D("5"), fonte=FONTE, usuario=intruso),
        lambda: servico.salvar_parametro(db, chave=Chave.LIMITE_HORAS_EXTRAS_SEMANA, numero=D("10"), data=None, fonte=FONTE, usuario=intruso),
    ):
        with pytest.raises(ErroDeBaseCurada, match="Só o admin ou um analista"):
            tentativa()
    assert cbs.conferido_em is None


# ------------------------------------------------------------------ telas


def test_tela_de_aliquotas_cadastro_alteracao_e_conferencia(navegador, db, usuarios):
    n = navegador("analista")
    vazia = n.get("/aliquotas").text
    assert "Nenhuma alíquota cadastrada" in vazia and 'href="/jornada"' in vazia and "Alíquotas tributárias" in vazia

    form = {"tributo": "CBS", "ano": "2027", "aliquota": "8,8", "municipio": "", "fonte": FONTE, "observacao": "Teste"}
    assert n.post("/aliquotas", form).headers["location"] == "/aliquotas"
    cbs = db.scalar(select(AliquotaTributaria))
    assert (cbs.tributo, cbs.ano, cbs.aliquota, cbs.municipio, cbs.conferido_em) == (Tributo.CBS, 2027, D("8.8"), None, None)
    tela = n.get("/aliquotas").text
    assert "8,8%" in tela and "Aguardando conferência" in tela and f'action="/aliquotas/{cbs.id}/conferir"' in tela

    assert n.post(f"/aliquotas/{cbs.id}/conferir").status_code == 303
    db.expire_all()
    assert cbs.conferido_em == apoio.HOJE and cbs.conferido_por_id == usuarios["analista"].id
    tela = n.get("/aliquotas").text
    assert "Conferido" in tela and f'action="/aliquotas/{cbs.id}/conferir"' not in tela

    edicao = n.get(f"/aliquotas?editar={cbs.id}").text
    assert "Alterar alíquota" in edicao and 'value="8,8"' in edicao and "a conferência é desfeita" in edicao
    assert n.post("/aliquotas", form | {"id": str(cbs.id), "aliquota": "9"}).status_code == 303
    db.expire_all()
    assert cbs.aliquota == D("9") and cbs.conferido_em is None and len(db.scalars(select(AliquotaTributaria)).all()) == 1

    # erros voltam para a tela com o que foi digitado
    for mudanca, mensagem in (
        ({"aliquota": "nove"}, "Alíquota: número inválido."),
        ({"tributo": "ICMS"}, "Escolha o tributo."),
        ({"ano": ""}, "Informe o ano"),
        ({}, "Já existe alíquota de CBS de 2027"),
    ):
        resposta = n.post("/aliquotas", form | mudanca)
        assert resposta.status_code == 422 and mensagem in resposta.text and FONTE in resposta.text
    assert n.post("/aliquotas/999/conferir").status_code == 404


def test_tela_de_jornada_faixas_e_parametros(navegador, db, usuarios):
    n = navegador("admin")
    vazia = n.get("/jornada").text
    assert "Faixas de jornada" in vazia and "Parâmetros legais" in vazia
    for chave in Chave:
        assert f'action="/jornada/parametros/{chave.value}"' in vazia and chave.rotulo in vazia

    faixa_form = {"vigente_desde": "2027-01-01", "jornada": "40", "dias": "5", "fonte": FONTE}
    assert n.post("/jornada/faixas", faixa_form).headers["location"] == "/jornada"
    faixa = db.scalar(select(FaixaJornada))
    assert (faixa.vigente_desde, faixa.jornada_maxima_semanal, faixa.dias_trabalho_semana) == (date(2027, 1, 1), D("40"), D("5"))
    assert "Aguardando conferência" in n.get("/jornada").text
    assert n.post(f"/jornada/faixas/{faixa.id}/conferir").status_code == 303
    db.expire_all()
    assert faixa.conferido_em == apoio.HOJE and faixa.conferido_por_id == usuarios["admin"].id
    assert 'value="40"' in n.get(f"/jornada?editar={faixa.id}").text
    assert n.post("/jornada/faixas", faixa_form | {"id": str(faixa.id), "jornada": "42"}).status_code == 303
    db.expire_all()
    assert faixa.jornada_maxima_semanal == D("42") and faixa.conferido_em is None
    erro = n.post("/jornada/faixas", faixa_form | {"jornada": "quarenta"})
    assert erro.status_code == 422 and "Jornada máxima semanal: número inválido." in erro.text
    assert n.post("/jornada/faixas", faixa_form | {"vigente_desde": ""}).status_code == 422

    assert n.post("/jornada/parametros/promulgacao_jornada", {"valor": "2026-05-01", "fonte": FONTE}).headers["location"] == "/jornada#parametros"
    assert n.post("/jornada/parametros/carencia_terceirizados_meses", {"valor": "6", "fonte": FONTE}).status_code == 303
    salvos = servico.parametros(db)
    assert salvos[Chave.PROMULGACAO_JORNADA].valor_data == date(2026, 5, 1) and salvos[Chave.CARENCIA_TERCEIRIZADOS_MESES].valor_numero == D("6")
    tela = n.get("/jornada").text
    assert 'value="2026-05-01"' in tela and tela.count("Conferi na fonte") >= 3  # a faixa alterada e os dois parâmetros
    carencia = salvos[Chave.CARENCIA_TERCEIRIZADOS_MESES]
    assert n.post(f"/jornada/parametros/{carencia.id}/conferir").status_code == 303
    db.expire_all()
    assert carencia.conferido_em == apoio.HOJE

    erro = n.post("/jornada/parametros/carencia_terceirizados_meses", {"valor": "6,5", "fonte": FONTE})
    assert erro.status_code == 422 and "número inteiro" in erro.text and 'value="6,5"' in erro.text
    assert n.post("/jornada/parametros/limite_horas_extras_semana", {"valor": "dez", "fonte": FONTE}).status_code == 422
    assert n.post("/jornada/parametros/inexistente", {"valor": "1", "fonte": FONTE}).status_code == 404
    assert n.post("/jornada/parametros/999/conferir").status_code == 404


@pytest.mark.parametrize("perfil", ["comercial", "financeiro"])
def test_outros_perfis_veem_a_base_e_nao_alteram(navegador, db, usuarios, perfil):
    apoio.cadastrar_aliquotas(db, usuarios["analista"], conferir=False)
    apoio.cadastrar_jornada(db, usuarios["analista"], conferir=False)
    cbs = db.scalar(select(AliquotaTributaria).where(AliquotaTributaria.tributo == Tributo.CBS))
    faixa = db.scalars(select(FaixaJornada)).first()
    n = navegador(perfil)
    aliquotas, jornada = n.get("/aliquotas"), n.get("/jornada")
    assert aliquotas.status_code == 200 and "Cadastrar alíquota" not in aliquotas.text and "Conferi na fonte" not in aliquotas.text
    assert n.get(f"/aliquotas?editar={cbs.id}").text.count("Alterar alíquota") == 0
    assert jornada.status_code == 200 and 'action="/jornada/faixas"' not in jornada.text and "Conferi na fonte" not in jornada.text
    for url, dados in (
        ("/aliquotas", {"tributo": "IBS", "ano": "2028", "aliquota": "1", "fonte": FONTE}),
        (f"/aliquotas/{cbs.id}/conferir", {}),
        ("/jornada/faixas", {"vigente_desde": "2030-01-01", "jornada": "36", "dias": "4", "fonte": FONTE}),
        (f"/jornada/faixas/{faixa.id}/conferir", {}),
        ("/jornada/parametros/limite_horas_extras_semana", {"valor": "12", "fonte": FONTE}),
    ):
        assert n.post(url, dados).status_code == 403
    db.expire_all()
    assert cbs.conferido_em is None and faixa.conferido_em is None and len(db.scalars(select(FaixaJornada)).all()) == 2
