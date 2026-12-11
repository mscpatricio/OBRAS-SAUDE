"""Base curada de índices e CCTs; indicadores."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.base_curada import indices as curada
from app.base_curada.indices import ErroDeBaseCurada
from app.db.models import Caso, Cobranca, Evento
from app.dominio.enums import NomeIndice, Produto, StatusCaso, StatusCobranca, TipoCobranca
from app.servicos import indicadores
from tests.fase5.conftest import HOJE

D = Decimal
S = StatusCaso


def test_indice_so_vale_depois_de_conferido_e_alterar_desfaz_a_conferencia(db, usuarios):
    a = usuarios["analista"]
    i = curada.salvar_indice(db, None, nome=NomeIndice.IPCA, competencia=date(2026, 10, 17), numero=D("7123.45"), fonte="Fonte fictícia", usuario=a)
    assert i.competencia == date(2026, 10, 1) and i.conferido_em is None
    curada.conferir_indice(db, i, a, HOJE)
    assert i.conferido_em == HOJE and i.conferido_por.nome == a.nome
    curada.salvar_indice(db, i, nome=NomeIndice.IPCA, competencia=date(2026, 10, 1), numero=D("7123.46"), fonte="Fonte fictícia", usuario=a)
    assert i.conferido_em is None and i.valor_numero_indice == D("7123.46")
    with pytest.raises(ErroDeBaseCurada, match="Já existe IPCA de 10/2026"):
        curada.salvar_indice(db, None, nome=NomeIndice.IPCA, competencia=date(2026, 10, 1), numero=D("1"), fonte="Fonte fictícia", usuario=a)
    for mudanca, trecho in (
        (dict(competencia=None), "mês de referência"),
        (dict(numero=D("0")), "número-índice"),
        (dict(numero=None), "número-índice"),
        (dict(fonte=" "), "fonte do índice"),
        (dict(usuario=usuarios["comercial"]), "admin ou um analista"),
    ):
        with pytest.raises(ErroDeBaseCurada, match=trecho):
            curada.salvar_indice(db, None, **(dict(nome=NomeIndice.INPC, competencia=date(2026, 10, 1), numero=D("1"), fonte="Fonte fictícia", usuario=a) | mudanca))


def test_cct_cadastro_e_conferencia(db, usuarios):
    a = usuarios["analista"]
    dados = dict(
        sindicato_laboral="  Sindicato  de Exemplo ", uf="ap", categoria="Asseio", data_base=date(2026, 11, 1),
        vigencia_inicio=date(2026, 11, 1), vigencia_fim=date(2027, 10, 31), fonte="Documento fictício",
    )  # fmt: skip
    cct = curada.salvar_cct(db, None, dados, a)
    assert (cct.sindicato_laboral, cct.uf, cct.conferido_em, cct.municipio) == ("Sindicato de Exemplo", "AP", None, None)
    curada.conferir_cct(db, cct, a, HOJE)
    curada.salvar_cct(db, cct, dados | {"municipio": "Macapá"}, a)
    assert cct.conferido_em is None and cct.municipio == "Macapá"
    for mudanca, trecho in (
        (dict(sindicato_laboral=""), "sindicato laboral"),
        (dict(uf="XX"), "UF inválida"),
        (dict(data_base=None), "data-base"),
        (dict(vigencia_fim=date(2026, 1, 1)), "anterior ao início"),
        (dict(fonte=""), "a fonte"),
    ):
        with pytest.raises(ErroDeBaseCurada, match=trecho):
            curada.salvar_cct(db, None, dados | mudanca, a)
    with pytest.raises(ErroDeBaseCurada, match="admin ou um analista"):
        curada.conferir_cct(db, cct, usuarios["financeiro"], HOJE)


def _historia(db, cliente, passos: list[tuple[str, datetime, dict | None]], **campos) -> Caso:
    caso = Caso(cliente_id=cliente.id, produto=Produto.P2, **campos)
    db.add(caso)
    db.flush()
    for acao, quando, detalhes in passos:
        db.add(Evento(acao=acao, entidade="caso", entidade_id=caso.id, detalhes_json=detalhes, criado_em=quando))
    db.commit()
    return caso


def test_indicadores(db, cliente):
    t0 = datetime(2026, 10, 1, 12, 0, tzinfo=UTC)
    dia = timedelta(days=1)

    def muda(de: S, para: S, quando: datetime):
        return ("CASO_STATUS_ALTERADO", quando, {"de": de.value, "para": para.value})

    # caso 1: 2 dias em rascunho, entregue em outubro, deferido; êxito de 3.164,93 com a 1ª parcela paga
    c1 = _historia(
        db, cliente,
        [("CASO_ABERTO", t0, None), muda(S.RASCUNHO, S.AGUARDANDO_DOCUMENTOS, t0 + 2 * dia),
         muda(S.REVISAO_HUMANA, S.ENTREGUE, t0 + 10 * dia), muda(S.PROTOCOLADO, S.DEFERIDO, t0 + 40 * dia),
         muda(S.DEFERIDO, S.ADITIVO_PUBLICADO, t0 + 50 * dia)],
        status=S.ADITIVO_PUBLICADO, valor_concedido_mensal=D("3043.20"), retroativo_concedido=D("3043.20"),
    )  # fmt: skip
    # caso 2: 4 dias em rascunho, entregue em dezembro, deferido em parte e depois... indeferido não: fica parcial
    _historia(
        db, cliente,
        [("CASO_ABERTO", t0, None), muda(S.RASCUNHO, S.AGUARDANDO_DOCUMENTOS, t0 + 4 * dia),
         muda(S.REVISAO_HUMANA, S.ENTREGUE, datetime(2026, 12, 2, 2, 0, tzinfo=UTC)),  # 23h de 01/12 em Macapá
         muda(S.PROTOCOLADO, S.DEFERIDO_PARCIAL, datetime(2026, 12, 5, 12, 0, tzinfo=UTC))],
        status=S.DEFERIDO_PARCIAL, valor_concedido_mensal=D("1000.00"),
    )  # fmt: skip
    # caso 3: indeferido; caso 4: encerrado sem protocolo depois de 1 dia em rascunho
    _historia(db, cliente, [("CASO_ABERTO", t0, None), muda(S.PROTOCOLADO, S.INDEFERIDO, t0 + 30 * dia)], status=S.INDEFERIDO)
    _historia(db, cliente, [("CASO_ABERTO", t0, None), ("CASO_ENCERRADO_SEM_PROTOCOLO", t0 + dia, {"de": "RASCUNHO", "motivo": "desistiu"})], status=S.ENCERRADO_SEM_PROTOCOLO)
    db.add_all([
        Cobranca(cliente_id=cliente.id, caso_id=c1.id, tipo=TipoCobranca.EXITO, valor=D("3164.93"), parcelas=2,
                 vencimentos_json=[{"numero": 1, "vencimento": "2026-12-21", "valor": "1217.29", "pago_em": "2026-12-10"},
                                   {"numero": 2, "vencimento": "2027-01-21", "valor": "1947.64", "pago_em": None}]),
        Cobranca(cliente_id=cliente.id, tipo=TipoCobranca.MENSALIDADE, valor=D("1500.00"), parcelas=1,
                 vencimentos_json=[{"numero": 1, "vencimento": "2026-12-10", "valor": "1500.00", "pago_em": "2026-12-09"}]),
        Cobranca(cliente_id=cliente.id, caso_id=c1.id, tipo=TipoCobranca.FIXO, valor=D("999.00"), parcelas=1, status=StatusCobranca.CANCELADA,
                 vencimentos_json=[{"numero": 1, "vencimento": "2026-12-10", "valor": "999.00", "pago_em": None}]),
    ])  # fmt: skip
    db.commit()

    i = indicadores.calcular(db, HOJE)
    assert len(i.dossies_por_mes) == 12 and i.dossies_por_mes[-1] == (date(2026, 12, 1), 1) and i.dossies_por_mes[-3] == (date(2026, 10, 1), 1)
    assert i.dossies_por_mes[0] == (date(2026, 1, 1), 0) and i.dossies_total == 2
    tempos = {t.etapa: t for t in i.tempos}
    #   rascunho: (2 + 4 + 30 + 1) dias ÷ 4 passagens = 9,25 → 9,3 (o caso 3 saiu do rascunho direto para a decisão)
    assert (tempos[S.RASCUNHO].media_dias, tempos[S.RASCUNHO].passagens) == (D("9.3"), 4)
    assert tempos[S.DEFERIDO].media_dias == D("10.0") and tempos[S.ENTREGUE].passagens == 2
    #   decididos: deferido, parcial, indeferido → 2 de 3 = 66,7%
    assert (i.decididos, i.deferidos, i.parciais, i.indeferidos, i.taxa_deferimento) == (3, 1, 1, 1, D("66.7"))
    assert (i.concedido_mensal, i.concedido_anual, i.retroativo_concedido) == (D("4043.20"), D("48518.40"), D("3043.20"))
    receita = {r.produto: r for r in i.receita}
    assert (receita[Produto.P2].faturado, receita[Produto.P2].recebido) == (D("3164.93"), D("1217.29"))
    assert (receita[Produto.P6].faturado, receita[Produto.P6].recebido) == (D("1500.00"), D("1500.00"))
    assert (i.faturado_total, i.recebido_total) == (D("4664.93"), D("2717.29"))


def test_indicadores_sem_dados(db):
    i = indicadores.calcular(db, HOJE)
    assert i.taxa_deferimento is None and i.dossies_total == 0 and i.tempos == [] and i.receita == []
    assert i.concedido_mensal == D("0") and db.scalar(select(Evento.id)) is None
