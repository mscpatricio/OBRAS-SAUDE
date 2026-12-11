"""Regra 2.7 — Prazos. Resultados esperados calculados à mão."""

from datetime import date

import pytest

from app.motor.prazos import (
    NivelAlerta,
    OrigemPrazo,
    data_limite_protocolo,
    nivel_alerta,
    prazo_decisao_tributaria,
    prazo_protocolo,
)


def test_data_limite_e_a_vespera_do_fim_da_vigencia():
    # vigência até 31/12/2026 → último dia para protocolar: 30/12/2026
    assert data_limite_protocolo(date(2026, 12, 31)) == (date(2026, 12, 30), OrigemPrazo.FIM_VIGENCIA)


def test_prorrogacao_prevista_antes_do_fim_antecipa_a_data_limite():
    # vigência até 31/12/2026, termo de prorrogação previsto para 01/12/2026 → 30/11/2026
    limite, origem = data_limite_protocolo(date(2026, 12, 31), date(2026, 12, 1))
    assert limite == date(2026, 11, 30)
    assert origem is OrigemPrazo.PRORROGACAO_PREVISTA


@pytest.mark.parametrize("prorrogacao", [date(2026, 12, 31), date(2027, 1, 15)])
def test_prorrogacao_prevista_no_fim_ou_depois_nao_muda_a_data_limite(prorrogacao):
    # "o que vier antes": continua valendo a véspera do fim da vigência
    assert data_limite_protocolo(date(2026, 12, 31), prorrogacao) == (date(2026, 12, 30), OrigemPrazo.FIM_VIGENCIA)


def test_virada_de_ano_e_de_mes():
    assert data_limite_protocolo(date(2027, 1, 1))[0] == date(2026, 12, 31)
    assert data_limite_protocolo(date(2028, 3, 1))[0] == date(2028, 2, 29)  # 2028 é bissexto


def test_caso_7_do_roteiro_vigencia_terminando_em_30_dias():
    # hoje 01/06/2026; vigência termina em 30 dias (01/07/2026)
    # data-limite = 30/06/2026 (véspera); faltam 29 dias → alerta vermelho
    prazo = prazo_protocolo(fim_vigencia=date(2026, 7, 1), hoje=date(2026, 6, 1))
    assert prazo.data_limite == date(2026, 6, 30)
    assert prazo.dias_restantes == 29
    assert prazo.nivel is NivelAlerta.VERMELHO
    assert prazo.origem is OrigemPrazo.FIM_VIGENCIA


@pytest.mark.parametrize(
    ("dias", "esperado"),
    [
        (-1, NivelAlerta.VENCIDO),
        (0, NivelAlerta.VERMELHO),  # no próprio dia ainda dá para protocolar
        (30, NivelAlerta.VERMELHO),
        (31, NivelAlerta.LARANJA),
        (60, NivelAlerta.LARANJA),
        (61, NivelAlerta.AMARELO),
        (90, NivelAlerta.AMARELO),
        (91, NivelAlerta.VERDE),
    ],
)
def test_faixas_de_alerta_90_60_30(dias, esperado):
    hoje = date(2026, 6, 1)
    assert nivel_alerta(date.fromordinal(hoje.toordinal() + dias), hoje) is esperado


def test_prazo_protocolo_com_prorrogacao_prevista():
    # hoje 01/06/2026; fim 31/12/2026; prorrogação prevista 15/08/2026 → limite 14/08/2026
    # de 01/06 a 14/08: 29 (jun) + 31 (jul) + 14 (ago) = 74 dias → amarelo
    prazo = prazo_protocolo(date(2026, 12, 31), date(2026, 6, 1), date(2026, 8, 15))
    assert (prazo.data_limite, prazo.dias_restantes) == (date(2026, 8, 14), 74)
    assert prazo.nivel is NivelAlerta.AMARELO
    assert prazo.origem is OrigemPrazo.PRORROGACAO_PREVISTA


def test_prazo_de_decisao_tributaria_90_dias_do_protocolo():
    # protocolo em 02/03/2026: 29 (mar) + 30 (abr) + 31 (mai) = 90 → 31/05/2026
    assert prazo_decisao_tributaria(date(2026, 3, 2)) == date(2026, 5, 31)
    assert prazo_decisao_tributaria(date(2026, 3, 2), dias=10) == date(2026, 3, 12)
