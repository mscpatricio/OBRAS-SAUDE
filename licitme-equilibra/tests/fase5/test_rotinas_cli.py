"""Rotinas agendadas (cron): radar, gestão diária e fechamento mensal, pela linha de comando."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import func, select

from app import cli
from app.config import obter_config
from app.db.models import Alerta, Base, Cliente, Cobranca, Contrato, ContratoPncp, GestaoContinua, Orgao, RelatorioMensal, Usuario
from app.db.session import criar_fabrica, criar_motor
from app.dominio.enums import CategoriaContrato, Esfera, Perfil, TipoAlerta, TipoCobranca
from tests.conftest import FIXTURES
from tests.fase5.conftest import CNPJ_CLIENTE, CNPJ_ORGAO_A, HOJE


@pytest.fixture
def banco_cli(tmp_path, monkeypatch):
    """A CLI lê tudo do ambiente, como em produção. O PNCP responde com as respostas gravadas."""
    url = f"sqlite:///{tmp_path}/cli.db"
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("PNCP_MODO", "gravado")
    monkeypatch.setenv("PNCP_GRAVADO_DIR", str(FIXTURES / "pncp"))
    for variavel in ("SMTP_HOST", "WHATSAPP_URL"):
        monkeypatch.delenv(variavel, raising=False)
    obter_config.cache_clear()
    motor = criar_motor(url)
    Base.metadata.create_all(motor)
    yield criar_fabrica(motor)
    motor.dispose()
    obter_config.cache_clear()


@pytest.fixture
def carteira(banco_cli):
    """Um órgão no radar e um cliente com Gestão Contínua e um contrato a 60 dias do limite."""
    with banco_cli() as db:
        analista = Usuario(nome="Analista Teste", email="analista@licitme.test", senha_hash="x", perfil=Perfil.ANALISTA, registro_profissional="CRC-AP 001234/O")
        orgao = Orgao(nome="Secretaria de Estado de Exemplo do Amapá (fictícia)", cnpj=CNPJ_ORGAO_A, monitorado_pncp=True)
        cliente = Cliente(razao_social="Amapá Serviços Gerais Ltda", cnpj=CNPJ_CLIENTE)
        db.add_all([analista, orgao, cliente])
        db.flush()
        db.add(
            Contrato(
                cliente_id=cliente.id, orgao_id=orgao.id, esfera=Esfera.ESTADUAL, numero="012/2026", objeto="Limpeza e conservação",
                categoria=CategoriaContrato.MAO_OBRA_DEDICADA, inicio_vigencia=HOJE - timedelta(days=300), fim_vigencia=HOJE + timedelta(days=61),
            )  # fmt: skip
        )
        db.add(
            GestaoContinua(
                cliente_id=cliente.id, analista_id=analista.id, inicio=date(2026, 11, 1), valor_mensalidade=Decimal("1500.00"), dia_vencimento=10,
                comissao_comercial_pct=Decimal("0"),
            )  # fmt: skip
        )
        db.commit()
    return banco_cli


def test_radar_sem_orgao_monitorado(banco_cli, capsys):
    cli.main(["radar-sincronizar"])
    assert "Radar: nenhum órgão monitorado." in capsys.readouterr().out


def test_radar_sincronizar_baixa_os_contratos_gravados(carteira, capsys):
    cli.main(["radar-sincronizar"])
    assert "Secretaria de Estado de Exemplo do Amapá (fictícia): 4 novo(s), 0 atualizado(s), 1 ignorado(s)." in capsys.readouterr().out
    cli.main(["radar-sincronizar"])  # de novo: nada em dobro
    assert "0 novo(s)" in capsys.readouterr().out
    with carteira() as db:
        assert db.scalar(select(func.count(ContratoPncp.id))) == 4


def test_radar_fora_do_ar_avisa_e_nao_grava(carteira, capsys, monkeypatch):
    from app.radar import pncp

    class ForaDoAr:
        def pagina(self, *args):
            raise pncp.ErroPncp("O PNCP não respondeu (tempo esgotado).")

        def fechar(self):
            pass

    monkeypatch.setattr(pncp, "criar_fonte", lambda config: ForaDoAr())
    cli.main(["radar-sincronizar"])
    assert "FALHOU, nada gravado. O PNCP não respondeu" in capsys.readouterr().out
    with carteira() as db:
        assert db.scalar(select(func.count(ContratoPncp.id))) == 0


def test_gestao_diaria_sincroniza_vigia_e_nao_repete(carteira, capsys):
    cli.main(["gestao-diaria"])
    saida = capsys.readouterr().out
    assert "4 novo(s)" in saida and "Gestão Contínua: 1 cliente(s) vigiado(s), 1 alerta(s), 0 caso(s) aberto(s) em rascunho." in saida
    cli.main(["gestao-diaria"])
    assert "1 cliente(s) vigiado(s), 0 alerta(s)" in capsys.readouterr().out
    with carteira() as db:
        alerta = db.scalar(select(Alerta))
        assert alerta.tipo is TipoAlerta.PRAZO and alerta.destinatario.email == "analista@licitme.test"


def test_gestao_mensal_gera_mensalidade_e_relatorio_uma_vez(carteira, capsys):
    cli.main(["gestao-mensal"])
    assert "Mensalidades geradas: 1. Relatórios gerados: 1." in capsys.readouterr().out
    cli.main(["gestao-mensal"])
    assert "Mensalidades geradas: 0. Relatórios gerados: 0." in capsys.readouterr().out
    with carteira() as db:
        mensalidade = db.scalar(select(Cobranca))
        assert mensalidade.tipo is TipoCobranca.MENSALIDADE and mensalidade.valor == Decimal("1500.00") and mensalidade.competencia == date(2026, 12, 1)
        assert db.scalar(select(RelatorioMensal)).competencia == date(2026, 11, 1)
