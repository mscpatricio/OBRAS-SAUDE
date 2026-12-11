from decimal import Decimal

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config as ConfigAlembic
from alembic.migration import MigrationContext
from sqlalchemy import select, text
from sqlalchemy.exc import StatementError

from app.db.models import Base, Cliente, Evento, Orgao, Posto
from app.db.session import criar_motor
from app.dominio.enums import Escala
from app.servicos import eventos


def test_dinheiro_vai_e_volta_como_decimal_exato(db, novo_contrato):
    contrato = novo_contrato(valor_mensal=Decimal("85000.10"), valor_global=Decimal("1020001.20"))
    db.expire_all()
    assert contrato.valor_mensal == Decimal("85000.10")
    assert isinstance(contrato.valor_mensal, Decimal)
    # Nunca float: texto no SQLite, NUMERIC no PostgreSQL
    if db.bind.dialect.name == "sqlite":
        assert db.execute(text("select typeof(valor_mensal) from contratos")).scalar() == "text"
    else:
        assert db.execute(text("select pg_typeof(valor_mensal)::text from contratos")).scalar() == "numeric"


def test_coluna_decimal_recusa_float(db, novo_contrato):
    contrato = novo_contrato()
    db.add(
        Posto(
            contrato_id=contrato.id,
            funcao="Servente",
            quantidade=1,
            jornada_semanal=Decimal("44"),
            escala=Escala.E6X1,
            dias_cobertura_semana=6,
            horas_cobertura_semana=Decimal("44"),
            salario_base=1600.10,
        )
    )
    with pytest.raises(StatementError, match="float não é aceito"):
        db.flush()


def test_cnpj_e_chave_do_orgao_sao_normalizados_no_modelo(db, novo_contrato):
    contrato = novo_contrato(orgao="  Secretaria de Estado da Saúde ")
    assert contrato.orgao.nome == "Secretaria de Estado da Saúde"
    assert contrato.orgao.nome_chave == "secretaria estado saude"
    assert db.scalar(select(Cliente.cnpj)) == "11222333000181"
    orgao = Orgao(nome="Tribunal X", sigla="TX", cnpj="12.abc.345/01de-35")
    assert (orgao.cnpj, orgao.rotulo) == ("12ABC34501DE35", "TX — Tribunal X")


def test_log_de_eventos_e_imutavel(db):
    evento = eventos.registrar(db, "TESTE")
    db.commit()
    evento.acao = "ADULTERADO"
    with pytest.raises(RuntimeError, match="imutável"):
        db.commit()
    db.rollback()
    db.delete(db.get(Evento, evento.id))
    with pytest.raises(RuntimeError, match="imutável"):
        db.commit()
    db.rollback()
    assert db.get(Evento, evento.id).acao == "TESTE"


def test_migracoes_produzem_exatamente_o_modelo(tmp_path):
    url = f"sqlite:///{tmp_path}/migrado.db"
    cfg = ConfigAlembic("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", url)
    cfg.attributes["configurar_log"] = False
    command.upgrade(cfg, "head")
    motor = criar_motor(url)
    with motor.connect() as conexao:
        diferencas = compare_metadata(MigrationContext.configure(conexao), Base.metadata)
    motor.dispose()
    assert diferencas == []


def test_migracao_0002_converte_orgaos_digitados_em_cadastro(tmp_path):
    """Banco da Fase 1 com órgãos em texto → cada nome normalizado vira um órgão (CNPJ pendente),
    e contratos, impedimentos, postos e casos continuam ligados. A volta (downgrade) restaura o texto."""
    url = f"sqlite:///{tmp_path}/fase1.db"
    cfg = ConfigAlembic("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", url)
    cfg.attributes["configurar_log"] = False
    command.upgrade(cfg, "0001")
    motor = criar_motor(url)
    with motor.begin() as c:
        c.execute(text("insert into clientes (id, razao_social, cnpj, criado_em) values (1, 'Cliente', '11222333000181', '2026-01-01')"))
        for i, (orgao, chave) in enumerate(
            [("Secretaria de Estado da Saúde", "secretaria estado saude"), ("SECRETARIA DE ESTADO DE SAUDE", "secretaria estado saude"),
             ("Tribunal de Justiça do Amapá", "tribunal justica amapa")], start=1):  # fmt: skip
            c.execute(
                text(
                    "insert into contratos (id, cliente_id, orgao, orgao_chave, esfera, numero, objeto, categoria,"
                    " inicio_vigencia, fim_vigencia, prorrogavel, criado_em) values"
                    " (:i, 1, :o, :k, 'estadual', :n, 'x', 'saude', '2026-01-01', '2027-01-01', false, '2026-01-01')"
                ),
                {"i": i, "o": orgao, "k": chave, "n": f"{i}/2026"},
            )
        c.execute(text("insert into postos (contrato_id, funcao, quantidade, jornada_semanal, escala, dias_cobertura_semana,"
                       " horas_cobertura_semana, salario_base) values (1, 'Servente', 2, '44', '6x1', 6, '44', '1600.00')"))
        c.execute(text("insert into casos (cliente_id, contrato_id, produto, status, criado_em) values (1, 3, 'P2', 'RASCUNHO', '2026-01-01')"))
        c.execute(text("insert into impedimentos (membro_equipe, orgao, orgao_chave, motivo, inicio, criado_em) values"
                       " ('Fulano', 'Prefeitura de Santana', 'prefeitura santana', 'm', '2026-01-01', '2026-01-01')"))
    motor.dispose()

    command.upgrade(cfg, "head")
    motor = criar_motor(url)
    with motor.connect() as c:
        orgaos = dict(c.execute(text("select nome_chave, id from orgaos")).all())
        assert set(orgaos) == {"secretaria estado saude", "tribunal justica amapa", "prefeitura santana"}
        assert c.execute(text("select count(*) from orgaos where cnpj is not null")).scalar() == 0
        ligados = dict(c.execute(text("select id, orgao_id from contratos")).all())
        assert ligados == {1: orgaos["secretaria estado saude"], 2: orgaos["secretaria estado saude"], 3: orgaos["tribunal justica amapa"]}
        assert c.execute(text("select orgao_id from impedimentos")).scalar() == orgaos["prefeitura santana"]
        assert c.execute(text("select count(*) from postos")).scalar() == 1  # filhos preservados
        assert c.execute(text("select contrato_id from casos")).scalar() == 3
        assert compare_metadata(MigrationContext.configure(c), Base.metadata) == []
    motor.dispose()

    command.downgrade(cfg, "0001")
    motor = criar_motor(url)
    with motor.connect() as c:
        assert c.execute(text("select orgao_chave from contratos where id = 3")).scalar() == "tribunal justica amapa"
        assert c.execute(text("select orgao from impedimentos")).scalar() == "Prefeitura de Santana"
    motor.dispose()
