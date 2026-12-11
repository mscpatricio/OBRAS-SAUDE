"""Cadastro único de órgãos (por CNPJ) e suspensão de casos em andamento por impedimento novo."""

from datetime import timedelta

import pytest
from sqlalchemy import select

from app.db.models import Caso, Evento, Impedimento, Orgao
from app.dominio.enums import Produto, StatusCaso
from app.servicos.casos import CasoSuspenso, abrir_caso, impedimentos_do_caso, mudar_status
from app.servicos.impedimentos import encerrar_impedimento, registrar_impedimento
from tests.conftest import cnpj_de_teste

S = StatusCaso
SESA = {"nome": "Secretaria de Estado da Saúde", "sigla": "SESA", "cnpj": "23.086.176/0001-03"}


# ------------------------------------------------------------------ órgãos


def test_o_mesmo_orgao_nao_entra_duas_vezes(navegador, db):
    n = navegador("comercial")
    assert n.post("/orgaos/novo", SESA).status_code == 303

    # mesmo CNPJ com outro nome (a sigla, por exemplo): recusado — era o risco da Fase 1
    resposta = n.post("/orgaos/novo", {"nome": "SESA", "cnpj": "23086176000103"})
    assert resposta.status_code == 422 and "Este CNPJ já está cadastrado: SESA — Secretaria de Estado da Saúde" in resposta.text
    # mesmo nome com outra grafia e outro CNPJ: recusado
    resposta = n.post("/orgaos/novo", {"nome": "SECRETARIA DE ESTADO DE SAUDE", "cnpj": cnpj_de_teste(7)})
    assert resposta.status_code == 422 and "Já existe um órgão com este nome" in resposta.text
    # CNPJ é obrigatório e conferido
    assert "Campo obrigatório." in n.post("/orgaos/novo", {"nome": "Sem CNPJ"}).text
    assert "CNPJ inválido" in n.post("/orgaos/novo", {"nome": "Outro", "cnpj": "23.086.176/0001-04"}).text
    assert len(db.scalars(select(Orgao)).all()) == 1
    assert "23.086.176/0001-03" in n.get("/orgaos").text


def test_cadastro_de_orgao_devolve_para_o_formulario_de_origem(navegador, db, cliente):
    n = navegador("comercial")
    destino = f"/clientes/{cliente.id}/contratos/novo"
    pagina = n.get(destino).text
    assert f"/orgaos/novo?proximo={destino.replace('/', '%2F')}" in pagina or f"/orgaos/novo?proximo={destino}" in pagina

    resposta = n.post(f"/orgaos/novo?proximo={destino}", SESA)
    orgao = db.scalar(select(Orgao))
    assert resposta.headers["location"] == f"{destino}?orgao_id={orgao.id}"
    assert f'<option value="{orgao.id}" selected>' in n.get(resposta.headers["location"]).text

    # destino fora da lista permitida é ignorado (nada de redirecionar para outro site)
    outro = {"nome": "Tribunal X", "cnpj": cnpj_de_teste(3)}
    assert n.post("/orgaos/novo?proximo=https://exemplo.test/", outro).headers["location"] == "/orgaos"
    outro = {"nome": "Tribunal Y", "cnpj": cnpj_de_teste(4)}
    assert n.post("/orgaos/novo?proximo=//exemplo.test/impedimentos", outro).headers["location"] == "/orgaos"


def test_so_admin_edita_orgao_e_a_alteracao_fica_no_log(navegador, db, novo_orgao):
    orgao = novo_orgao("Tribunal de Justica do Amapa")
    assert navegador("analista").get(f"/orgaos/{orgao.id}/editar").status_code == 403
    admin = navegador("admin")
    assert orgao.cnpj in admin.get(f"/orgaos/{orgao.id}/editar").text
    dados = {"nome": "Tribunal de Justiça do Amapá", "sigla": "TJAP", "cnpj": orgao.cnpj}
    assert admin.post(f"/orgaos/{orgao.id}/editar", dados).status_code == 303
    db.expire_all()
    assert orgao.rotulo == "TJAP — Tribunal de Justiça do Amapá"
    evento = db.scalar(select(Evento).where(Evento.acao == "ORGAO_ALTERADO"))
    assert evento.detalhes_json["antes"]["nome"] == "Tribunal de Justica do Amapa"
    # não pode assumir o CNPJ de outro órgão
    outro = novo_orgao("Prefeitura de Macapá")
    resposta = admin.post(f"/orgaos/{orgao.id}/editar", {**dados, "cnpj": outro.cnpj})
    assert resposta.status_code == 422 and "Este CNPJ já está cadastrado" in resposta.text


# ------------------------------------------------------------------ suspensão


@pytest.fixture
def caso_aberto(db, cliente, novo_contrato, usuarios, hoje):
    def _abrir(contrato=None, produto=Produto.P2) -> Caso:
        return abrir_caso(
            db, cliente=cliente, contrato=contrato, produto=produto,
            analista=usuarios["analista"], usuario=usuarios["analista"], hoje=hoje,
        )  # fmt: skip

    return _abrir


def test_impedimento_novo_suspende_os_casos_em_andamento(navegador, db, novo_contrato, caso_aberto, usuarios, hoje):
    saude = novo_contrato(orgao="Secretaria de Estado da Saúde", numero="1/2026")
    tj = novo_contrato(orgao="Tribunal de Justiça do Amapá", numero="2/2026")
    caso_saude, caso_tj = caso_aberto(saude), caso_aberto(tj)
    analista = usuarios["analista"]
    mudar_status(db, caso_saude, S.AGUARDANDO_DOCUMENTOS, analista, hoje)

    admin = navegador("admin")
    resposta = admin.post(
        "/impedimentos",
        {"orgao_id": str(saude.orgao_id), "membro_equipe": "Dra. Nova Sócia", "motivo": "Foi assessora do órgão", "inicio": (hoje - timedelta(days=3)).isoformat()},
    )
    assert resposta.status_code == 303
    assert "1 caso em andamento foi suspenso" in admin.get("/impedimentos").text

    # o caso do órgão impedido fica suspenso: não avança de etapa
    assert [i.membro_equipe for i in impedimentos_do_caso(db, caso_saude, hoje)] == ["Dra. Nova Sócia"]
    with pytest.raises(CasoSuspenso, match="Caso suspenso por conflito de interesse: Secretaria de Estado da Saúde"):
        mudar_status(db, caso_saude, S.EXTRAINDO, analista, hoje)
    db.refresh(caso_saude)
    assert caso_saude.status is S.AGUARDANDO_DOCUMENTOS  # o status não muda: a suspensão é sobreposta

    # o caso de outro órgão segue normalmente
    assert impedimentos_do_caso(db, caso_tj, hoje) == []
    mudar_status(db, caso_tj, S.AGUARDANDO_DOCUMENTOS, analista, hoje)

    # a suspensão aparece na fila, na tela do caso e no histórico do caso
    fila = admin.get("/").text
    assert fila.count("Suspenso · conflito de interesse") == 1
    pagina = admin.get(f"/casos/{caso_saude.id}").text
    assert "Caso suspenso por conflito de interesse." in pagina and "Dra. Nova Sócia" in pagina
    assert "Caso suspenso por impedimento" in pagina
    assert "Caso suspenso" not in admin.get(f"/casos/{caso_tj.id}").text
    assert "Impedimento ativo" in admin.get("/orgaos").text

    # encerrado o impedimento (último dia = ontem), o caso volta a andar e isso fica no histórico
    impedimento = db.scalar(select(Impedimento))
    ontem = (hoje - timedelta(days=1)).isoformat()
    # (data de fim anterior ao início é recusada, e nada muda)
    admin.post(f"/impedimentos/{impedimento.id}/encerrar", {"fim": (hoje - timedelta(days=30)).isoformat()})
    assert "Não foi possível encerrar" in admin.get("/impedimentos").text
    admin.post(f"/impedimentos/{impedimento.id}/encerrar", {"fim": ontem})
    assert "1 caso voltou a andar" in admin.get("/impedimentos").text
    db.expire_all()
    mudar_status(db, caso_saude, S.EXTRAINDO, analista, hoje)
    acoes = list(db.scalars(select(Evento.acao).where(Evento.entidade == "caso", Evento.entidade_id == caso_saude.id).order_by(Evento.id)))
    assert acoes == ["CASO_ABERTO", "CASO_STATUS_ALTERADO", "CASO_SUSPENSO_POR_IMPEDIMENTO", "CASO_LIBERADO_FIM_DO_IMPEDIMENTO", "CASO_STATUS_ALTERADO"]


def test_impedimento_com_inicio_futuro_suspende_a_partir_da_data(db, novo_contrato, caso_aberto, usuarios, hoje):
    contrato = novo_contrato()
    caso = caso_aberto(contrato)
    amanha = hoje + timedelta(days=1)
    _, alcancados = registrar_impedimento(
        db, orgao=contrato.orgao, membro_equipe="A", motivo="m", inicio=amanha, fim=None, usuario=usuarios["admin"], hoje=hoje
    )
    assert [c.id for c in alcancados] == [caso.id]
    # hoje ainda anda; amanhã, sem ninguém fazer nada, está suspenso
    assert impedimentos_do_caso(db, caso, hoje) == []
    assert db.scalar(select(Evento).where(Evento.acao == "CASO_SUSPENSO_POR_IMPEDIMENTO")) is None
    mudar_status(db, caso, S.AGUARDANDO_DOCUMENTOS, usuarios["analista"], hoje)
    with pytest.raises(CasoSuspenso):
        mudar_status(db, caso, S.EXTRAINDO, usuarios["analista"], amanha)


def test_caso_de_carteira_e_suspenso_por_orgao_de_qualquer_contrato_vigente(db, novo_contrato, caso_aberto, usuarios, hoje):
    novo_contrato(orgao="Prefeitura Municipal de Macapá", numero="1/2026")
    tj = novo_contrato(orgao="Tribunal de Justiça do Amapá", numero="2/2026")
    carteira = caso_aberto(None, Produto.P1)
    _, alcancados = registrar_impedimento(
        db, orgao=tj.orgao, membro_equipe="A", motivo="m", inicio=hoje, fim=None, usuario=usuarios["admin"], hoje=hoje
    )
    assert [c.id for c in alcancados] == [carteira.id]
    with pytest.raises(CasoSuspenso):
        mudar_status(db, carteira, S.AGUARDANDO_DOCUMENTOS, usuarios["analista"], hoje)


def test_dois_impedimentos_so_libera_quando_o_ultimo_termina(db, novo_contrato, caso_aberto, usuarios, hoje):
    contrato = novo_contrato()
    caso = caso_aberto(contrato)
    admin = usuarios["admin"]
    ontem = hoje - timedelta(days=1)
    semana_passada = hoje - timedelta(days=7)
    a, _ = registrar_impedimento(db, orgao=contrato.orgao, membro_equipe="A", motivo="m", inicio=semana_passada, fim=None, usuario=admin, hoje=hoje)
    b, _ = registrar_impedimento(db, orgao=contrato.orgao, membro_equipe="B", motivo="m", inicio=semana_passada, fim=None, usuario=admin, hoje=hoje)
    assert encerrar_impedimento(db, a, ontem, admin, hoje) == []  # B ainda vale
    assert [i.membro_equipe for i in impedimentos_do_caso(db, caso, hoje)] == ["B"]
    assert [c.id for c in encerrar_impedimento(db, b, ontem, admin, hoje)] == [caso.id]
    # encerrar com data futura não libera nada hoje
    c, _ = registrar_impedimento(db, orgao=contrato.orgao, membro_equipe="C", motivo="m", inicio=semana_passada, fim=None, usuario=admin, hoje=hoje)
    assert encerrar_impedimento(db, c, hoje + timedelta(days=10), admin, hoje) == []
    assert impedimentos_do_caso(db, caso, hoje) != []


def test_depois_da_decisao_do_orgao_o_caso_nao_e_suspenso(db, novo_contrato, caso_aberto, usuarios, hoje):
    """Registrar o aditivo e cobrar o êxito não é atuar perante o órgão."""
    contrato = novo_contrato()
    caso = caso_aberto(contrato)
    caso.status = S.DEFERIDO
    db.commit()
    _, alcancados = registrar_impedimento(
        db, orgao=contrato.orgao, membro_equipe="A", motivo="m", inicio=hoje, fim=None, usuario=usuarios["admin"], hoje=hoje
    )
    assert alcancados == [] and impedimentos_do_caso(db, caso, hoje) == []
    mudar_status(db, caso, S.ADITIVO_PUBLICADO, usuarios["analista"], hoje)
    assert caso.status is S.ADITIVO_PUBLICADO
