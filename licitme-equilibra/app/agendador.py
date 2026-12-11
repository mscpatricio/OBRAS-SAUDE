"""Agendador das rotinas diárias e mensais, para quando não se quer depender do cron do servidor.

    python -m app.cli agendador

Fica rodando e, a cada ciclo, executa as rotinas que estão devidas:

- `lgpd-excluir`   todo dia, a partir das 3h (exclusão dos brutos 12 meses após o encerramento);
- `gestao-diaria`  todo dia, a partir das 6h (radar, prazos, CCT nova e índice novo);
- `gestao-mensal`  todo mês, a partir das 7h do dia 1 (mensalidade e relatório).

"Devida" se decide pelo log do próprio sistema (evento `ROTINA_EXECUTADA`), não pela hora
exata: se o servidor ficou desligado na hora marcada, a rotina roda quando ele voltar. As
rotinas podem rodar mais de uma vez sem duplicar nada, então um reinício no meio não estraga.
Cada rotina roda num processo à parte (`python -m app.cli <rotina>`): uma falha fica no log
e é tentada de novo depois de uma hora, sem derrubar o agendador.
"""

from __future__ import annotations

import logging
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session, sessionmaker

from app.config import Config
from app.servicos.prontidao import ultimas_rotinas

registro = logging.getLogger("equilibra.agendador")

CICLO_SEGUNDOS = 300
ESPERA_APOS_FALHA = timedelta(hours=1)
TEMPO_LIMITE_SEGUNDOS = 6 * 3600  # a primeira sincronização do radar pode levar horas


@dataclass(frozen=True)
class Rotina:
    nome: str
    hora: int
    mensal: bool = False


ROTINAS = (Rotina("lgpd-excluir", 3), Rotina("gestao-diaria", 6), Rotina("gestao-mensal", 7, mensal=True))


def devidas(agora: datetime, ultimas: dict[str, datetime], falhas: dict[str, datetime] | None = None) -> list[str]:
    """Quais rotinas rodar agora. `agora` e `ultimas` no fuso do sistema."""
    falhas = falhas or {}
    nomes = []
    for rotina in ROTINAS:
        if agora.hour < rotina.hora:
            continue
        ultima = ultimas.get(rotina.nome)
        if ultima is not None:
            mesmo_periodo = (ultima.year, ultima.month) == (agora.year, agora.month) if rotina.mensal else ultima.date() == agora.date()
            if mesmo_periodo:
                continue
        falha = falhas.get(rotina.nome)
        if falha is not None and agora - falha < ESPERA_APOS_FALHA:
            continue
        nomes.append(rotina.nome)
    return nomes


def _rodar(rotina: str) -> bool:
    """Executa a rotina em outro processo. Verdadeiro se terminou bem."""
    try:
        saida = subprocess.run([sys.executable, "-m", "app.cli", rotina], capture_output=True, text=True, timeout=TEMPO_LIMITE_SEGUNDOS)
    except subprocess.TimeoutExpired:
        registro.error("%s: passou do tempo limite e foi interrompida.", rotina)
        return False
    for linha in (saida.stdout or "").strip().splitlines():
        registro.info("%s: %s", rotina, linha)
    if saida.returncode != 0:
        registro.error("%s: terminou com erro (código %s). %s", rotina, saida.returncode, (saida.stderr or "").strip()[-2000:])
        return False
    return True


def ciclo(
    fabrica: sessionmaker[Session], config: Config, agora: datetime, falhas: dict[str, datetime], rodar: Callable[[str], bool] = _rodar
) -> list[str]:
    """Um passo do agendador: roda o que está devido. Devolve as rotinas que terminaram bem."""
    with fabrica() as db:
        ultimas = ultimas_rotinas(db, ZoneInfo(config.fuso_horario))
    feitas = []
    for rotina in devidas(agora, ultimas, falhas):
        registro.info("%s: iniciando.", rotina)
        if rodar(rotina):
            falhas.pop(rotina, None)
            feitas.append(rotina)
        else:
            falhas[rotina] = agora
    return feitas


def rodar_para_sempre(fabrica: sessionmaker[Session], config: Config) -> None:  # pragma: no cover - laço infinito
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    fuso = ZoneInfo(config.fuso_horario)
    falhas: dict[str, datetime] = {}
    registro.info("Agendador iniciado (fuso %s). Rotinas: %s.", config.fuso_horario, ", ".join(r.nome for r in ROTINAS))
    while True:
        try:
            ciclo(fabrica, config, datetime.now(fuso), falhas)
        except Exception:  # banco fora do ar: tenta de novo no próximo ciclo
            registro.exception("Falha no ciclo do agendador; nova tentativa em %s segundos.", CICLO_SEGUNDOS)
        time.sleep(CICLO_SEGUNDOS)
