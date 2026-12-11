"""Base curada de normas — regra 2: a IA nunca inventa norma.

O sistema não traz norma pronta; quem cadastra e confere é uma pessoa. Só norma conferida e
em vigor entra na lista do redator."""

from __future__ import annotations

from datetime import date

import pytest
from sqlalchemy import select

from app.base_curada import normas as servico
from app.db.models import Evento, Norma
from tests.producao import apoio

DADOS = {
    "codigo": "L14133-ART-135",
    "dispositivo": "Lei nº 14.133/2021, art. 135",
    "texto_resumo": "Resumo fictício para teste.",
    "url_oficial": "https://exemplo.invalid/lei",
    "vigente_desde": date(2021, 4, 1),
    "vigente_ate": None,
}


def test_a_base_comeca_vazia_e_so_sugere_os_codigos_do_roteiro(db):
    assert db.scalars(select(Norma)).all() == []
    assert servico.permitidas(db, apoio.HOJE) == []
    pendentes = dict(servico.sugestoes_pendentes(db))
    assert len(pendentes) == len(servico.SUGERIDAS) == 13 and "L14133-ART-131-PU" in pendentes


def test_norma_cadastrada_so_e_usavel_depois_de_conferida(db, analista):
    norma = servico.salvar(db, None, DADOS, analista)
    assert norma.conferido_em is None and servico.permitidas(db, apoio.HOJE) == []
    assert "L14133-ART-135" not in dict(servico.sugestoes_pendentes(db))
    servico.conferir(db, norma, analista, apoio.HOJE)
    assert norma.conferido_por_id == analista.id
    assert [n.codigo for n in servico.permitidas(db, apoio.HOJE)] == ["L14133-ART-135"]
    acoes = db.scalars(select(Evento.acao).where(Evento.entidade == "norma").order_by(Evento.id)).all()
    assert acoes == ["NORMA_CADASTRADA", "NORMA_CONFERIDA"]


def test_alterar_a_norma_desfaz_a_conferencia(db, analista):
    norma = servico.salvar(db, None, DADOS, analista)
    servico.conferir(db, norma, analista, apoio.HOJE)
    servico.salvar(db, norma, {**DADOS, "texto_resumo": "Outro resumo."}, analista)
    assert norma.conferido_em is None and norma.conferido_por_id is None
    assert servico.permitidas(db, apoio.HOJE) == []


def test_norma_fora_de_vigencia_ou_com_conferencia_retirada_sai_da_lista(db, analista):
    norma = servico.salvar(db, None, {**DADOS, "vigente_ate": date(2026, 11, 30)}, analista)
    servico.conferir(db, norma, analista, apoio.HOJE)
    assert servico.permitidas(db, apoio.HOJE) == []  # venceu em novembro
    assert [n.codigo for n in servico.permitidas(db, date(2026, 11, 30))] == ["L14133-ART-135"]
    outra = servico.salvar(db, None, {**DADOS, "codigo": "IN05-2017"}, analista)
    servico.conferir(db, outra, analista, apoio.HOJE)
    assert len(servico.permitidas(db, apoio.HOJE)) == 1
    servico.retirar_conferencia(db, outra, analista)
    assert servico.permitidas(db, apoio.HOJE) == []


@pytest.mark.parametrize(
    ("mudanca", "mensagem"),
    [
        ({"codigo": "lei 14133"}, "Código inválido"),
        ({"dispositivo": "  "}, "Informe o dispositivo"),
        ({"texto_resumo": ""}, "Informe o resumo"),
        ({"url_oficial": "http://exemplo.invalid"}, "https://"),
        ({"vigente_desde": None}, "início da vigência"),
        ({"vigente_ate": date(2020, 1, 1)}, "não pode ser anterior"),
    ],
)
def test_cadastro_invalido_e_recusado(db, analista, mudanca, mensagem):
    with pytest.raises(servico.ErroDeNorma, match=mensagem):
        servico.salvar(db, None, {**DADOS, **mudanca}, analista)


def test_codigo_repetido_e_perfil_sem_permissao(db, analista, usuarios):
    norma = servico.salvar(db, None, DADOS, analista)
    with pytest.raises(servico.ErroDeNorma, match="Já existe"):
        servico.salvar(db, None, DADOS, analista)
    for perfil in ("comercial", "financeiro"):
        with pytest.raises(servico.ErroDeNorma, match="Só o admin ou um analista"):
            servico.salvar(db, None, {**DADOS, "codigo": "X-1"}, usuarios[perfil])
        with pytest.raises(servico.ErroDeNorma):
            servico.conferir(db, norma, usuarios[perfil], apoio.HOJE)


# ------------------------------------------------------------------ telas


FORM = {**DADOS, "vigente_desde": "2021-04-01", "vigente_ate": ""}


def test_tela_cadastrar_conferir_e_retirar(navegador, db):
    n = navegador("analista")
    pagina = n.get("/normas")
    assert pagina.status_code == 200 and "Nenhuma norma" in pagina.text and "L14133-ART-131-PU" in pagina.text
    pronto = n.get("/normas/nova?codigo=L14133-ART-135")
    assert 'value="L14133-ART-135"' in pronto.text and "art. 135" in pronto.text
    assert n.post("/normas/nova", FORM).status_code == 303
    norma = db.scalar(select(Norma))
    assert norma.codigo == "L14133-ART-135" and norma.conferido_em is None
    assert "Aguardando conferência" in n.get("/normas").text

    assert n.post(f"/normas/{norma.id}/conferir").status_code == 303
    db.refresh(norma)
    assert norma.conferido_em == apoio.HOJE
    assert "Conferida" in n.get("/normas").text

    assert n.get(f"/normas/{norma.id}/editar").status_code == 200
    assert n.post(f"/normas/{norma.id}/editar", {**FORM, "texto_resumo": "Resumo novo."}).status_code == 303
    db.refresh(norma)
    assert norma.texto_resumo == "Resumo novo." and norma.conferido_em is None

    n.post(f"/normas/{norma.id}/conferir")
    assert n.post(f"/normas/{norma.id}/retirar-conferencia").status_code == 303
    db.refresh(norma)
    assert norma.conferido_em is None


def test_tela_mostra_o_erro_e_mantem_o_que_foi_digitado(navegador, db):
    n = navegador("admin")
    resposta = n.post("/normas/nova", {**FORM, "url_oficial": "http://sem-https.invalid"})
    assert resposta.status_code == 422 and "https://" in resposta.text and "Resumo fictício para teste." in resposta.text
    assert db.scalars(select(Norma)).all() == []


def test_comercial_e_financeiro_so_consultam(navegador, db, analista):
    norma = servico.salvar(db, None, DADOS, analista)
    for perfil in ("comercial", "financeiro"):
        n = navegador(perfil)
        pagina = n.get("/normas")
        assert pagina.status_code == 200 and "L14133-ART-135" in pagina.text and "/normas/nova" not in pagina.text
        assert n.get("/normas/nova").status_code == 403
        assert n.post("/normas/nova", FORM).status_code == 403
        assert n.post(f"/normas/{norma.id}/conferir").status_code == 403
    db.refresh(norma)
    assert norma.conferido_em is None
    assert navegador().get("/normas").status_code == 303  # sem login: vai para a tela de entrada


def test_sem_csrf_nada_muda(navegador, db):
    n = navegador("analista")
    assert n.http.post("/normas/nova", data=FORM).status_code == 403
    assert db.scalars(select(Norma)).all() == []
