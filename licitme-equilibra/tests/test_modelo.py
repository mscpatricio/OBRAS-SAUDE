from decimal import Decimal

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config as ConfigAlembic
from alembic.migration import MigrationContext
from sqlalchemy import select, text
from sqlalchemy.exc import StatementError

from app.db.models import Base, Cliente, Evento, Posto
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
    assert contrato.orgao == "Secretaria de Estado da Saúde"
    assert contrato.orgao_chave == "secretaria estado saude"
    assert db.scalar(select(Cliente.cnpj)) == "11222333000181"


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
