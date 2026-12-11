import pytest
from sqlalchemy import select

from app import cli
from app.config import obter_config
from app.db.models import Base, Evento, Usuario
from app.db.session import criar_fabrica, criar_motor
from app.dominio import enums
from app.dominio.enums import Perfil
from app.servicos.auth import autenticar


@pytest.fixture
def banco_cli(tmp_path, monkeypatch):
    """A CLI lê o banco de DATABASE_URL, como em produção."""
    url = f"sqlite:///{tmp_path}/cli.db"
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("EQUILIBRA_SENHA", "senha-da-cli-123")
    obter_config.cache_clear()
    motor = criar_motor(url)
    Base.metadata.create_all(motor)
    yield criar_fabrica(motor)
    motor.dispose()
    obter_config.cache_clear()


def test_cli_cria_usuario_e_redefine_senha(banco_cli, monkeypatch, capsys):
    cli.main(["criar-usuario", "--nome", "Ana", "--email", "Ana@Licitme.Test", "--perfil", "admin"])
    assert "Usuário criado: ana@licitme.test (admin)" in capsys.readouterr().out
    with banco_cli() as db:
        assert autenticar(db, "ana@licitme.test", "senha-da-cli-123").perfil is Perfil.ADMIN

    monkeypatch.setenv("EQUILIBRA_SENHA", "outra-senha-456")
    cli.main(["redefinir-senha", "--email", "ana@licitme.test"])
    with banco_cli() as db:
        assert autenticar(db, "ana@licitme.test", "senha-da-cli-123") is None
        assert autenticar(db, "ana@licitme.test", "outra-senha-456") is not None
        assert set(db.scalars(select(Evento.acao))) == {"USUARIO_CRIADO", "SENHA_REDEFINIDA"}


@pytest.mark.parametrize(
    ("args", "senha", "mensagem"),
    [
        (["criar-usuario", "--nome", "B", "--email", "b@licitme.test", "--perfil", "analista"], None, "CRC/Corecon"),
        (["criar-usuario", "--nome", "B", "--email", "b@licitme.test", "--perfil", "comercial"], "curta", "pelo menos 10"),
        (["redefinir-senha", "--email", "ninguem@licitme.test"], None, "não encontrado"),
    ],
)
def test_cli_recusa_entradas_invalidas(banco_cli, monkeypatch, args, senha, mensagem):
    if senha:
        monkeypatch.setenv("EQUILIBRA_SENHA", senha)
    with pytest.raises(SystemExit, match=mensagem):
        cli.main(args)
    with banco_cli() as db:
        assert db.scalar(select(Usuario)) is None


def test_cli_nao_duplica_email(banco_cli):
    args = ["criar-usuario", "--nome", "Ana", "--email", "ana@licitme.test", "--perfil", "admin"]
    cli.main(args)
    with pytest.raises(SystemExit, match="Já existe"):
        cli.main(args)


def test_admin_desativa_e_reativa_usuario_mas_nao_a_si_mesmo(navegador, db, usuarios):
    admin = navegador("admin")
    comercial = usuarios["comercial"]
    assert admin.post(f"/usuarios/{comercial.id}/alternar").status_code == 303
    db.expire_all()
    assert comercial.ativo is False
    admin.post(f"/usuarios/{comercial.id}/alternar")
    db.expire_all()
    assert comercial.ativo is True

    admin.post(f"/usuarios/{usuarios['admin'].id}/alternar")
    db.expire_all()
    assert usuarios["admin"].ativo is True
    assert "não pode desativar o próprio usuário" in admin.get("/usuarios").text


def test_rotulos_das_enumeracoes():
    assert enums.CategoriaContrato.MAO_OBRA_DEDICADA.rotulo == "Mão de obra dedicada"
    assert enums.Escala.E6X1.rotulo == "6x1"  # sem rótulo próprio: usa o valor
    assert enums.Produto.P3.rotulo == "Dossiê de Revisão 6x1"
    assert enums.StatusCaso.REVISAO_HUMANA.rotulo == "Revisão humana"
    assert all(s.rotulo for s in enums.StatusCaso)
    # ROTULOS é indexado pelo valor do membro: valores não podem se repetir entre as enumerações
    valores = [m.value for tipo in enums._ComRotulo.__subclasses__() for m in tipo]
    assert len(valores) == len(set(valores))
