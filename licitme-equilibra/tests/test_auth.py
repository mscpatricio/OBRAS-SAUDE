from sqlalchemy import select

from app.db.models import Cliente, Evento, Impedimento
from app.servicos.auth import conferir_senha, gerar_hash
from tests.conftest import CNPJ_VALIDO, SENHA


def test_hash_de_senha():
    h = gerar_hash("uma senha longa")
    assert h.startswith("scrypt$") and "uma senha longa" not in h
    assert conferir_senha("uma senha longa", h)
    assert not conferir_senha("outra senha", h)
    assert not conferir_senha("x", "lixo") and not conferir_senha("x", "md5$a$b$c$d$e")
    assert gerar_hash("uma senha longa") != h  # sal aleatório


def test_sem_login_vai_para_a_tela_de_login(navegador):
    n = navegador()
    for url in ("/", "/clientes", "/impedimentos", "/usuarios", "/casos/1"):
        resposta = n.get(url)
        assert (resposta.status_code, resposta.headers["location"]) == (303, "/login"), url


def test_login_errado_e_registrado_sem_revelar_o_motivo(navegador, db):
    n = navegador()
    for email in ("admin@licitme.test", "ninguem@licitme.test"):
        resposta = n.post("/login", {"email": email, "senha": "senha errada"})
        assert resposta.status_code == 401
        assert "E-mail ou senha incorretos." in resposta.text
    assert len(db.scalars(select(Evento).where(Evento.acao == "LOGIN_FALHOU")).all()) == 2
    assert n.get("/").status_code == 303


def test_login_e_logout(navegador, db):
    n = navegador("analista")
    pagina = n.get("/")
    assert pagina.status_code == 200 and "Fila de produção" in pagina.text
    assert n.post("/logout").headers["location"] == "/login"
    assert n.get("/").headers["location"] == "/login"
    assert [e.acao for e in db.scalars(select(Evento).order_by(Evento.id))] == ["LOGIN", "LOGOUT"]


def test_usuario_desativado_perde_o_acesso_na_hora(navegador, db, usuarios):
    n = navegador("comercial")
    usuarios["comercial"].ativo = False
    db.commit()
    assert n.get("/").headers["location"] == "/login"
    assert navegador().post("/login", {"email": "comercial@licitme.test", "senha": SENHA}).status_code == 401


def test_post_sem_token_csrf_e_recusado(navegador, db):
    n = navegador("admin")
    resposta = n.http.post("/clientes/novo", data={"razao_social": "Sem Token Ltda", "cnpj": CNPJ_VALIDO})
    assert resposta.status_code == 403
    resposta = n.http.post("/clientes/novo", data={"razao_social": "X", "cnpj": CNPJ_VALIDO, "csrf_token": "forjado"})
    assert resposta.status_code == 403
    assert db.scalar(select(Cliente)) is None


def test_permissoes_por_perfil(navegador, db, cliente, novo_contrato):
    contrato = novo_contrato()
    impedimento = {"membro_equipe": "Fulano", "orgao_id": str(contrato.orgao_id), "motivo": "vínculo", "inicio": "2030-01-01"}

    # financeiro consulta, mas não cadastra
    financeiro = navegador("financeiro")
    assert financeiro.get("/clientes").status_code == 200
    assert financeiro.get("/clientes/novo").status_code == 403
    assert financeiro.post("/clientes/novo", {"razao_social": "Y", "cnpj": "12.ABC.345/01DE-35"}).status_code == 403

    # comercial cadastra clientes e contratos, mas não abre caso
    comercial = navegador("comercial")
    assert comercial.get("/clientes/novo").status_code == 200
    assert comercial.post(f"/casos/novo?contrato_id={contrato.id}", {"produto": "P2"}).status_code == 403

    # só o admin cadastra impedimentos e gerencia a equipe
    analista = navegador("analista")
    assert analista.get("/impedimentos").status_code == 200
    assert analista.post("/impedimentos", impedimento).status_code == 403
    assert analista.get("/usuarios").status_code == 403
    assert db.scalar(select(Impedimento)) is None

    admin = navegador("admin")
    assert admin.post("/impedimentos", impedimento).status_code == 303
    assert admin.get("/usuarios").status_code == 200


def test_admin_cria_usuario_e_analista_exige_registro_profissional(navegador, db):
    admin = navegador("admin")
    dados = {"nome": "Nova Analista", "email": "Nova@Licitme.Test", "perfil": "analista", "senha": "senha-bem-longa-1"}
    resposta = admin.post("/usuarios", dados)
    assert resposta.status_code == 422 and "registro CRC/Corecon" in resposta.text
    assert admin.post("/usuarios", {**dados, "registro_profissional": "Corecon-AP 123"}).status_code == 303
    assert admin.post("/usuarios", {**dados, "registro_profissional": "Corecon-AP 123"}).status_code == 422  # e-mail repetido
    assert admin.post("/usuarios", {**dados, "email": "curta@licitme.test", "senha": "curta"}).status_code == 422

    novo = navegador()
    assert novo.post("/login", {"email": "nova@licitme.test", "senha": "senha-bem-longa-1"}).status_code == 303


def test_pagina_inexistente_mostra_erro_em_portugues(navegador):
    resposta = navegador("admin").get("/clientes/999")
    assert resposta.status_code == 404 and "Página não encontrada" in resposta.text
