"""Fase 5 — radar, comercial, financeiro e gestão contínua.

O "hoje" é fixo (11/12/2026), porque as respostas gravadas do PNCP em tests/fixtures/pncp têm
datas certas. Essas respostas são DADOS FICTÍCIOS no formato real da API."""

from __future__ import annotations

import pytest

from app.db.models import Orgao
from app.radar.pncp import PncpGravado
from tests.conftest import FIXTURES, cnpj_de_teste
from tests.producao import apoio

HOJE = apoio.HOJE
CNPJ_ORGAO_A = cnpj_de_teste(501)  # estadual, 5 registros (um deles defeituoso)
CNPJ_ORGAO_B = cnpj_de_teste(502)  # municipal, 2 registros
CNPJ_CLIENTE = "11222333000181"  # o mesmo do cliente de teste


@pytest.fixture(autouse=True)
def _hoje_fixo(monkeypatch):
    apoio.fixar_hoje(monkeypatch)


@pytest.fixture
def fonte() -> PncpGravado:
    return PncpGravado(FIXTURES / "pncp")


@pytest.fixture
def orgaos_monitorados(db) -> tuple[Orgao, Orgao]:
    a = Orgao(nome="Secretaria de Estado de Exemplo do Amapá (fictícia)", cnpj=CNPJ_ORGAO_A, monitorado_pncp=True)
    b = Orgao(nome="Município de Exemplo do Norte (fictício)", cnpj=CNPJ_ORGAO_B, monitorado_pncp=True)
    db.add_all([a, b])
    db.commit()
    return a, b


# ------------------------------------------------------------------ apoio comum

from datetime import timedelta  # noqa: E402
from decimal import Decimal  # noqa: E402

from app.db.models import Caso  # noqa: E402
from app.dominio.enums import Escala, Produto, StatusCaso  # noqa: E402
from app.radar import pncp  # noqa: E402
from app.servicos import comercial, eventos  # noqa: E402

D = Decimal
PREMISSAS = {
    "mao_de_obra": ("60", "70", "80"),
    "variacao_cct": ("4", "6", "8"),
    "jornada_6x1": ("44", "42", "40"),
    "dias_trabalho": ("5", "5", "5"),
    "variacao_indice": ("3", "4.5", "6"),
}
POSTOS = [
    comercial.PostoInformado("Porteiro", Escala.E6X1, 4, D("1"), 6, D("44")),
    comercial.PostoInformado("Vigilante", Escala.E12X36, 2, D("4"), 7, D("168")),
]


def definir_premissas(db, analista, chaves=tuple(PREMISSAS)) -> None:
    """Premissas FICTÍCIAS, só para o teste — as mesmas dos testes do motor."""
    for chave in chaves:
        minimo, provavel, maximo = (D(v) for v in PREMISSAS[chave])
        comercial.salvar_premissa(
            db, chave, minimo=minimo, provavel=provavel, maximo=maximo,
            justificativa="Premissa fictícia usada apenas nos testes automatizados.", usuario=analista,
        )  # fmt: skip


@pytest.fixture
def radar_sincronizado(db, fonte, orgaos_monitorados):
    pncp.sincronizar_monitorados(db, fonte, HOJE)
    return orgaos_monitorados


@pytest.fixture
def caso_entregue(db, cliente, novo_contrato, usuarios) -> Caso:
    """Caso de repactuação já entregue (criado direto no banco, para os testes do que vem
    depois da entrega). Acréscimo mensal pedido: R$ 3.043,20, o do exemplo da Fase 4."""
    contrato = novo_contrato(valor_mensal=D("42715.00"))
    caso = Caso(
        cliente_id=cliente.id, contrato_id=contrato.id, produto=Produto.P2, status=StatusCaso.ENTREGUE,
        analista_id=usuarios["analista"].id, valor_pedido_mensal=D("3043.20"), valor_pedido_anual=D("36518.40"),
        data_limite_protocolo=contrato.fim_vigencia - timedelta(days=1),
    )  # fmt: skip
    db.add(caso)
    db.flush()
    eventos.registrar(db, "CASO_ABERTO", usuario=usuarios["analista"], entidade="caso", entidade_id=caso.id)
    db.commit()
    return caso
