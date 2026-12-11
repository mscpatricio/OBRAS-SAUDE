"""Casos prontos em cada etapa da produção, para os testes da Fase 4.

Tudo roda com os documentos fictícios de tests/fixtures, a IA simulada (respostas fixas em
tests/fixtures/respostas_ia) e normas FICTÍCIAS cadastradas só para o teste."""

from __future__ import annotations

import pytest

from app.db.models import Caso, Usuario
from app.dominio.enums import StatusCaso
from app.servicos import calculo as servico_calculo
from app.servicos import producao
from app.servicos.cofre import Cofre
from tests.producao import apoio


@pytest.fixture(autouse=True)
def _hoje_fixo(monkeypatch):
    apoio.fixar_hoje(monkeypatch)


@pytest.fixture
def analista(usuarios) -> Usuario:
    return usuarios["analista"]


@pytest.fixture
def cofre(config) -> Cofre:
    return Cofre.da_config(config)


@pytest.fixture
def caso_calculando(db, config, cliente, novo_orgao, analista) -> Caso:
    """Documentos enviados, lidos e validados; o caso espera o cálculo."""
    return apoio.caso_em_calculo(db, config, cliente, novo_orgao, analista)


@pytest.fixture
def caso_calculado(db, caso_calculando, analista) -> Caso:
    apoio.calcular_exemplo(db, caso_calculando, analista)
    return caso_calculando


@pytest.fixture
def redigir(aplicacao, config, db):
    """Roda a redação como a fila rodaria (em outra sessão do banco)."""

    def _redigir(caso: Caso, usuario: Usuario, tipos=None) -> None:
        producao.iniciar_redacao(db, caso, usuario, apoio.HOJE, tipos=tipos)
        producao.executar_redacao(aplicacao.state.fabrica, config, caso.id, [t.value for t in tipos] if tipos else None)
        db.expire_all()

    return _redigir


@pytest.fixture
def auditar(aplicacao, config, db):
    def _auditar(caso: Caso, usuario: Usuario, ia=None) -> None:
        producao.iniciar_auditoria(db, caso, usuario, apoio.HOJE)
        producao.executar_auditoria(aplicacao.state.fabrica, config, caso.id, ia)
        db.expire_all()

    return _auditar


@pytest.fixture
def caso_redigido(db, caso_calculado, analista, redigir) -> Caso:
    """Cálculo concluído e os três textos escritos pela IA simulada."""
    apoio.cadastrar_normas(db)
    servico_calculo.concluir_calculo(db, caso_calculado, analista, apoio.HOJE)
    redigir(caso_calculado, analista)
    assert caso_calculado.status is StatusCaso.REDIGINDO and caso_calculado.tarefa_erro is None
    return caso_calculado


@pytest.fixture
def caso_em_revisao(caso_redigido, analista, auditar) -> Caso:
    auditar(caso_redigido, analista)
    assert caso_redigido.status is StatusCaso.REVISAO_HUMANA, caso_redigido.tarefa_erro
    return caso_redigido
