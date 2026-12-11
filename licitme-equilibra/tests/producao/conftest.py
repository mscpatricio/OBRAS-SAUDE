"""Casos prontos em cada etapa da produção, para os testes da Fase 4.

Tudo roda com os documentos fictícios de tests/fixtures, a IA simulada (respostas fixas em
tests/fixtures/respostas_ia) e normas FICTÍCIAS cadastradas só para o teste."""

from __future__ import annotations

import pytest

from app.db.models import Caso, Usuario
from app.dominio.enums import Produto, StatusCaso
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


# ------------------------------------------------------------------ Fase 6: 6x1 (P3) e tributário (P4)


@pytest.fixture
def caso_6x1_calculando(db, config, cliente, novo_orgao, analista) -> Caso:
    """Caso de revisão 6x1 à espera do cálculo, com a jornada FICTÍCIA conferida na base curada."""
    apoio.cadastrar_jornada(db, analista)
    return apoio.caso_em_calculo(db, config, cliente, novo_orgao, analista, documentos=apoio.DOCUMENTOS_SEM_CCT, produto=Produto.P3)


@pytest.fixture
def caso_6x1_calculado(db, caso_6x1_calculando, analista) -> Caso:
    apoio.calcular_6x1(db, caso_6x1_calculando, analista)
    return caso_6x1_calculando


@pytest.fixture
def caso_tributario_calculando(db, config, cliente, novo_orgao, analista) -> Caso:
    """Caso de revisão tributária à espera do cálculo, com alíquotas FICTÍCIAS conferidas."""
    apoio.cadastrar_aliquotas(db, analista)
    return apoio.caso_em_calculo(db, config, cliente, novo_orgao, analista, documentos=apoio.DOCUMENTOS_SEM_CCT, produto=Produto.P4)


@pytest.fixture
def caso_tributario_calculado(db, caso_tributario_calculando, analista) -> Caso:
    apoio.calcular_tributario(db, caso_tributario_calculando, analista)
    return caso_tributario_calculando


@pytest.fixture
def caso_reajuste_calculando(db, config, cliente, novo_orgao, analista) -> Caso:
    """Caso de reajuste (P5) à espera do cálculo: só o contrato, e o índice FICTÍCIO conferido."""
    apoio.cadastrar_indices(db, analista)
    return apoio.caso_em_calculo(db, config, cliente, novo_orgao, analista, documentos=("contrato.pdf",), produto=Produto.P5)


@pytest.fixture
def caso_reajuste_calculado(db, caso_reajuste_calculando, analista) -> Caso:
    apoio.calcular_reajuste(db, caso_reajuste_calculando, analista)
    return caso_reajuste_calculando


@pytest.fixture
def ate_a_revisao(db, analista, redigir, auditar):
    """Leva um caso já calculado até a revisão humana: conclui o cálculo, redige e audita."""

    def _levar(caso: Caso) -> Caso:
        apoio.cadastrar_normas(db, normas=apoio.NORMAS_DE_TESTE + apoio.NORMAS_DA_FASE6 + apoio.NORMAS_DO_REAJUSTE)
        servico_calculo.concluir_calculo(db, caso, analista, apoio.HOJE)
        redigir(caso, analista)
        assert caso.status is StatusCaso.REDIGINDO and caso.tarefa_erro is None, caso.tarefa_erro
        auditar(caso, analista)
        assert caso.status is StatusCaso.REVISAO_HUMANA, caso.tarefa_erro
        return caso

    return _levar
