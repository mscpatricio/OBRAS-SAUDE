"""Exclusão automática dos documentos brutos (regra inegociável 7 — LGPD).

Doze meses depois do encerramento do caso saem o arquivo enviado e o texto lido dele. Ficam
os campos extraídos (já sem dados pessoais) e, a partir da Fase 4, o dossiê final.

Agende para rodar todo dia:
    python -m app.cli lgpd-excluir
"""

from __future__ import annotations

from datetime import UTC, date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Caso, agora_utc
from app.dominio.enums import StatusDocumento, TipoDocumento
from app.motor.base import somar_meses
from app.servicos import eventos
from app.servicos.documentos import mascarar_folha

MESES_DE_GUARDA = 12


def data_de_exclusao(caso: Caso) -> date | None:
    """Dia a partir do qual os documentos brutos do caso são excluídos; nulo se o caso está aberto."""
    if caso.encerrado_em is None:
        return None
    encerrado = caso.encerrado_em
    if encerrado.tzinfo is None:  # o SQLite devolve sem fuso; o valor gravado é UTC
        encerrado = encerrado.replace(tzinfo=UTC)
    return somar_meses(encerrado.date(), MESES_DE_GUARDA)


def excluir_brutos_vencidos(db: Session, hoje: date) -> int:
    """Exclui o bruto dos documentos de casos encerrados há mais de 12 meses. Devolve quantos."""
    excluidos = 0
    casos = db.scalars(select(Caso).where(Caso.encerrado_em.is_not(None)))
    for caso in casos:
        limite = data_de_exclusao(caso)
        if limite is None or hoje <= limite:
            continue
        for doc in caso.documentos:
            if doc.excluido_em is not None:
                continue
            # Folha que tenha chegado ao fim do caso sem mascaramento é mascarada agora
            if (
                doc.tipo is TipoDocumento.FOLHA
                and doc.mascarado_em is None
                and doc.status is StatusDocumento.VALIDADO
            ):
                mascarar_folha(db, doc, None, hoje)
            elif doc.tipo is TipoDocumento.FOLHA and doc.mascarado_em is None:
                # Folha nunca validada: sem vínculo concluído, os campos extraídos saem junto
                doc.campos.clear()
                doc.extraido_json = None
            doc.arquivo_cifrado = None
            doc.texto_cifrado = None
            doc.excluido_em = agora_utc()
            eventos.registrar(
                db,
                "DOCUMENTO_EXCLUIDO_LGPD",
                entidade="documento",
                entidade_id=doc.id,
                detalhes={"caso_id": caso.id, "sha256": doc.hash_sha256, "encerrado_em": caso.encerrado_em.isoformat()},
            )
            excluidos += 1
    db.commit()
    return excluidos
