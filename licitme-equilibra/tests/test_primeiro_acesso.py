"""Hospedagem sem terminal: administrador inicial pelas variáveis do servidor e troca da própria senha."""

from sqlalchemy import select

from app.config import Config
from app.db.models import Evento, Usuario
from app.dominio.enums import Perfil
from app.servicos.auth import autenticar, conferir_senha, criar_admin_inicial
from app.servicos.cofre import Cofre
from tests.conftest import SENHA, Navegador


def test_url_do_banco_entregue_pela_hospedagem_ganha_o_driver_certo():
    for entregue in ("postgres://u:s@host:5432/banco", "postgresql://u:s@host:5432/banco"):
        assert Config(_env_file=None, database_url=entregue).database_url == "postgresql+psycopg://u:s@host:5432/banco"
    for intacta in ("postgresql+psycopg://u@h/b", "sqlite:///./equilibra.db"):
        assert Config(_env_file=None, database_url=intacta).database_url == intacta


def test_chave_de_cifra_em_base64_comum_e_a_mesma_chave():
    """Painéis de hospedagem geram 32 bytes em base64 comum (+ e /); o Fernet escreve com - e _."""
    import base64

    bruta = bytes(range(250, 256)) * 5 + b"\xfb\xff"  # 32 bytes que produzem + e / em base64
    comum, urlsafe = base64.b64encode(bruta).decode(), base64.urlsafe_b64encode(bruta).decode()
    assert ("+" in comum or "/" in comum) and comum != urlsafe
    assert Cofre(urlsafe).decifrar(Cofre(comum).cifrar(b"folha de pagamento")) == b"folha de pagamento"
    assert Cofre(comum).decifrar(Cofre(urlsafe).cifrar(b"contrato")) == b"contrato"


def test_admin_inicial_e_criado_uma_vez_so(aplicacao, db):
    assert "ninguém consegue entrar" in criar_admin_inicial(db, "Dona", "", "")
    assert "NÃO criado" in criar_admin_inicial(db, "Dona", "dona@licitme.test", "curta")
    assert db.scalar(select(Usuario.id)) is None

    assert "criado: dona@licitme.test" in criar_admin_inicial(db, " Dona ", " Dona@Licitme.Test ", "senha-inicial-123")
    dona = db.scalar(select(Usuario))
    assert (dona.nome, dona.email, dona.perfil, dona.ativo) == ("Dona", "dona@licitme.test", Perfil.ADMIN, True)
    assert db.scalar(select(Evento.detalhes_json).where(Evento.acao == "USUARIO_CRIADO")) == {"via": "admin-inicial"}

    # com alguém cadastrado, as variáveis não criam ninguém nem mexem na senha de quem existe
    assert "ignoradas" in criar_admin_inicial(db, "Outro", "outro@licitme.test", "outra-senha-123")
    assert "ignoradas" in criar_admin_inicial(db, "Dona", "dona@licitme.test", "senha-trocada-456")
    assert db.scalars(select(Usuario.email)).all() == ["dona@licitme.test"]
    assert autenticar(db, "dona@licitme.test", "senha-inicial-123") is not None

    n = Navegador(aplicacao)
    assert n.post("/login", {"email": "dona@licitme.test", "senha": "senha-inicial-123"}).status_code == 303
    assert "Minha senha" in n.get("/").text


def test_troca_da_propria_senha(navegador, db, usuarios):
    assert navegador().get("/minha-senha").headers["location"] == "/login"
    n = navegador("financeiro")
    assert "Senha atual" in n.get("/minha-senha").text
    recusas = [
        ({"atual": "errada", "nova": "nova-senha-456", "confirmacao": "nova-senha-456"}, "A senha atual não confere."),
        ({"atual": SENHA, "nova": "curta", "confirmacao": "curta"}, "pelo menos 10 caracteres"),
        ({"atual": SENHA, "nova": "nova-senha-456", "confirmacao": "nova-senha-457"}, "A confirmação é diferente"),
        ({"atual": SENHA, "nova": SENHA, "confirmacao": SENHA}, "precisa ser diferente da atual"),
    ]
    for dados, mensagem in recusas:
        resposta = n.post("/minha-senha", dados)
        assert resposta.status_code == 422 and mensagem in resposta.text, dados
    db.refresh(usuarios["financeiro"])
    assert conferir_senha(SENHA, usuarios["financeiro"].senha_hash)

    resposta = n.post("/minha-senha", {"atual": SENHA, "nova": "nova-senha-456", "confirmacao": "nova-senha-456"})
    assert (resposta.status_code, resposta.headers["location"]) == (303, "/")
    assert "Senha trocada." in n.get("/", follow_redirects=True).text
    db.refresh(usuarios["financeiro"])
    assert conferir_senha("nova-senha-456", usuarios["financeiro"].senha_hash)
    acoes = db.scalars(select(Evento.acao).where(Evento.acao.like("SENHA%")).order_by(Evento.id)).all()
    assert acoes == ["SENHA_TROCA_RECUSADA"] * 4 + ["SENHA_TROCADA"]
    # nenhuma senha vai para o log
    assert all("senha" not in str(d).lower() for d in db.scalars(select(Evento.detalhes_json)) if d)

    assert navegador().post("/login", {"email": "financeiro@licitme.test", "senha": SENHA}).status_code == 401
    assert navegador().post("/login", {"email": "financeiro@licitme.test", "senha": "nova-senha-456"}).status_code == 303


def test_admin_redefine_a_senha_de_quem_esqueceu(navegador, db, usuarios):
    analista, admin_u = usuarios["analista"], usuarios["admin"]
    assert navegador("analista").post(f"/usuarios/{admin_u.id}/senha", {"senha": "tentativa-indevida-1"}).status_code == 403
    admin = navegador("admin")
    assert "Redefinir senha" in admin.get("/usuarios").text

    admin.post(f"/usuarios/{analista.id}/senha", {"senha": "curta"})
    assert "Nada foi alterado" in admin.get("/usuarios").text
    admin.post(f"/usuarios/{admin_u.id}/senha", {"senha": "outra-senha-do-admin"})
    assert "A própria senha se troca em Minha senha" in admin.get("/usuarios").text
    for u in (analista, admin_u):
        db.refresh(u)
        assert conferir_senha(SENHA, u.senha_hash)

    assert admin.post(f"/usuarios/{analista.id}/senha", {"senha": "senha-redefinida-789"}).status_code == 303
    assert "Senha de Analista Teste redefinida" in admin.get("/usuarios").text
    db.refresh(analista)
    assert conferir_senha("senha-redefinida-789", analista.senha_hash)
    evento = db.scalar(select(Evento).where(Evento.acao == "SENHA_REDEFINIDA"))
    assert (evento.usuario_id, evento.entidade_id, evento.detalhes_json) == (admin_u.id, analista.id, {"via": "painel"})
    assert navegador().post("/login", {"email": "analista@licitme.test", "senha": "senha-redefinida-789"}).status_code == 303
