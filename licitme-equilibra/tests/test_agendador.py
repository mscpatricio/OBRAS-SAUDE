"""Agendador das rotinas: decide o que está devido pelo log do sistema, não pelo relógio."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from app import agendador
from app.servicos import prontidao

FUSO = ZoneInfo("America/Belem")


def _em(dia: int, hora: int, minuto: int = 0, mes: int = 12) -> datetime:
    return datetime(2026, mes, dia, hora, minuto, tzinfo=FUSO)


def test_nada_antes_da_hora_e_tudo_depois():
    assert agendador.devidas(_em(11, 2, 59), {}) == []
    assert agendador.devidas(_em(11, 3), {}) == ["lgpd-excluir"]
    assert agendador.devidas(_em(11, 6, 30), {}) == ["lgpd-excluir", "gestao-diaria"]
    # banco novo: a mensal também é devida (não precisa ser dia 1) — ela não duplica nada
    assert agendador.devidas(_em(11, 9), {}) == ["lgpd-excluir", "gestao-diaria", "gestao-mensal"]


def test_rotina_feita_no_periodo_nao_repete():
    ultimas = {"lgpd-excluir": _em(11, 3, 5), "gestao-diaria": _em(10, 6, 5), "gestao-mensal": _em(1, 7, 5)}
    assert agendador.devidas(_em(11, 12), ultimas) == ["gestao-diaria"]
    # virou o dia: as diárias voltam; a mensal só no mês seguinte
    assert agendador.devidas(_em(12, 12), ultimas | {"gestao-diaria": _em(11, 12)}) == ["lgpd-excluir", "gestao-diaria"]
    janeiro = datetime(2027, 1, 1, 7, 0, tzinfo=FUSO)
    assert "gestao-mensal" in agendador.devidas(janeiro, ultimas)


def test_servidor_parado_na_hora_marcada_roda_quando_volta():
    ultimas = {"lgpd-excluir": _em(8, 3, 5), "gestao-diaria": _em(8, 6, 5), "gestao-mensal": _em(1, 7, 5)}
    assert agendador.devidas(_em(11, 15), ultimas) == ["lgpd-excluir", "gestao-diaria"]


def test_falha_espera_uma_hora_antes_de_tentar_de_novo():
    falhas = {"gestao-diaria": _em(11, 6, 0)}
    ultimas = {"lgpd-excluir": _em(11, 3, 5), "gestao-mensal": _em(1, 7, 5)}
    assert agendador.devidas(_em(11, 6, 30), ultimas, falhas) == []
    assert agendador.devidas(_em(11, 7, 0), ultimas, falhas) == ["gestao-diaria"]


def _registrar(db, rotina: str, quando: datetime) -> None:
    from app.db.models import Evento

    # o sistema grava a hora em UTC
    db.add(Evento(acao=prontidao.ACAO_DA_ROTINA, entidade="rotina", detalhes_json={"rotina": rotina}, criado_em=quando.astimezone(UTC)))


def test_ciclo_le_o_log_roda_o_devido_e_guarda_a_falha(aplicacao, db, config):
    fuso = ZoneInfo(config.fuso_horario)
    agora = datetime(2026, 12, 11, 23, 0, tzinfo=fuso)
    _registrar(db, "lgpd-excluir", agora.replace(hour=3, minute=5))  # já rodou hoje
    _registrar(db, "gestao-mensal", agora.replace(day=1, hour=7, minute=5))  # já rodou este mês
    db.commit()
    ultimas = prontidao.ultimas_rotinas(db, fuso)
    assert ultimas == {"lgpd-excluir": agora.replace(hour=3, minute=5), "gestao-mensal": agora.replace(day=1, hour=7, minute=5)}

    chamadas: list[str] = []
    falhas: dict[str, datetime] = {}

    def falha(rotina: str) -> bool:
        chamadas.append(rotina)
        return False

    assert agendador.ciclo(aplicacao.state.fabrica, config, agora, falhas, falha) == []
    assert chamadas == ["gestao-diaria"] and falhas == {"gestao-diaria": agora}
    # dentro da hora de espera, não tenta de novo
    assert agendador.ciclo(aplicacao.state.fabrica, config, agora + timedelta(minutes=10), falhas, falha) == []
    assert chamadas == ["gestao-diaria"]

    def certo(rotina: str) -> bool:
        chamadas.append(rotina)
        return True

    # no dia seguinte, às 7h: as duas diárias rodam, a falha é esquecida e a mensal não repete
    assert agendador.ciclo(aplicacao.state.fabrica, config, agora + timedelta(hours=8), falhas, certo) == ["lgpd-excluir", "gestao-diaria"]
    assert falhas == {}
