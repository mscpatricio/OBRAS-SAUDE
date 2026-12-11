"""Máquina de estados e regras da abertura de caso, direto no serviço."""

import pytest
from sqlalchemy import select

from app.db.models import Aprovacao, Caso
from app.dominio.enums import DecisaoAprovacao, Produto, StatusCaso
from app.servicos.casos import TRANSICOES, ErroDeCaso, abrir_caso, mudar_status

S = StatusCaso


@pytest.fixture
def caso(db, cliente, novo_contrato, usuarios, hoje) -> Caso:
    return abrir_caso(
        db, cliente=cliente, contrato=novo_contrato(), produto=Produto.P2,
        analista=usuarios["analista"], usuario=usuarios["analista"], hoje=hoje,
    )  # fmt: skip


def _levar_ate(db, caso, destino, usuario, hoje):
    caminho = [S.AGUARDANDO_DOCUMENTOS, S.EXTRAINDO, S.VALIDACAO_CAMPOS, S.CALCULANDO, S.REDIGINDO, S.AUDITANDO, S.REVISAO_HUMANA]
    for status in caminho[: caminho.index(destino) + 1]:
        mudar_status(db, caso, status, usuario, hoje)


def test_todo_status_tem_transicoes_definidas():
    assert set(TRANSICOES) == set(S)
    assert all(not TRANSICOES[s] for s in S if s.final)


def test_nao_pula_etapas(db, caso, usuarios, hoje):
    with pytest.raises(ErroDeCaso, match="Transição inválida: RASCUNHO → ENTREGUE"):
        mudar_status(db, caso, S.ENTREGUE, usuarios["analista"], hoje)
    with pytest.raises(ErroDeCaso, match="Transição inválida"):
        mudar_status(db, caso, S.CALCULANDO, usuarios["analista"], hoje)
    assert caso.status is S.RASCUNHO


def test_entrega_exige_aprovacao_registrada_de_analista(db, caso, usuarios, hoje):
    """Regra inegociável 3: revisão humana obrigatória."""
    analista = usuarios["analista"]
    _levar_ate(db, caso, S.REVISAO_HUMANA, analista, hoje)

    with pytest.raises(ErroDeCaso, match="aprovação registrada de um analista"):
        mudar_status(db, caso, S.ENTREGUE, analista, hoje)

    # uma reprovação não libera a entrega
    reprovacao = Aprovacao(
        caso_id=caso.id, analista_id=analista.id, registro_profissional=analista.registro_profissional,
        decisao=DecisaoAprovacao.REPROVADO, observacao="Falta a CCT registrada",
    )  # fmt: skip
    db.add(reprovacao)
    db.commit()
    with pytest.raises(ErroDeCaso, match="aprovação registrada"):
        mudar_status(db, caso, S.ENTREGUE, analista, hoje)
    assert caso.status is S.REVISAO_HUMANA

    aprovacao = Aprovacao(
        caso_id=caso.id, analista_id=analista.id, registro_profissional=analista.registro_profissional,
        decisao=DecisaoAprovacao.APROVADO,
    )  # fmt: skip
    db.add(aprovacao)
    db.commit()
    mudar_status(db, caso, S.ENTREGUE, analista, hoje)
    assert caso.status is S.ENTREGUE


def test_responsavel_precisa_ser_analista_ativo(db, cliente, novo_contrato, usuarios, hoje):
    contrato = novo_contrato()
    with pytest.raises(ErroDeCaso, match="analista ativo"):
        abrir_caso(db, cliente=cliente, contrato=contrato, produto=Produto.P2,
                   analista=usuarios["comercial"], usuario=usuarios["admin"], hoje=hoje)  # fmt: skip


def test_contrato_de_outro_cliente_e_recusado(db, cliente, novo_contrato, usuarios, hoje):
    from app.db.models import Cliente

    outro = Cliente(razao_social="Outra Empresa Ltda", cnpj="12.ABC.345/01DE-35")
    db.add(outro)
    db.commit()
    with pytest.raises(ErroDeCaso, match="não pertence ao cliente"):
        abrir_caso(db, cliente=outro, contrato=novo_contrato(), produto=Produto.P2,
                   analista=None, usuario=usuarios["admin"], hoje=hoje)  # fmt: skip


def test_caso_de_carteira_sem_contrato_vigente_fica_sem_data_limite(db, cliente, novo_contrato, usuarios, hoje):
    novo_contrato(fim_em_dias=-10)  # contrato já encerrado
    caso = abrir_caso(db, cliente=cliente, contrato=None, produto=Produto.P1,
                      analista=None, usuario=usuarios["admin"], hoje=hoje)  # fmt: skip
    assert caso.data_limite_protocolo is None


def test_gestao_continua_nao_e_aberta_como_caso(db, cliente, novo_contrato, usuarios, hoje, navegador):
    """Fase 6: o P6 é contratado na página do cliente; a abertura de caso não o oferece nem aceita."""
    novo_contrato()
    with pytest.raises(ErroDeCaso, match="Gestão contínua"):
        abrir_caso(db, cliente=cliente, contrato=None, produto=Produto.P6, analista=None, usuario=usuarios["admin"], hoje=hoje)
    n = navegador("admin")
    tela = n.get(f"/casos/novo?cliente_id={cliente.id}").text
    assert 'value="P1"' in tela and 'value="P6"' not in tela
    resposta = n.post(f"/casos/novo?cliente_id={cliente.id}", {"produto": "P6"})
    assert resposta.status_code == 422 and "não é aberta como caso" in resposta.text
    assert db.scalars(select(Caso)).all() == []
