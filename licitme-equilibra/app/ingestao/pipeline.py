"""Processamento de um documento: leitura (com OCR), classificação e extração.

Roda em segundo plano (app/ingestao/fila.py). Qualquer falha deixa o documento em FALHOU,
com a mensagem para o analista — nunca "processando" para sempre.
"""

from __future__ import annotations

import json
import logging
from datetime import date

from sqlalchemy.orm import Session

from app.config import Config
from app.db.models import LIMIAR_CONFIANCA, CampoExtraido, Documento, agora_utc
from app.dominio.enums import StatusCaso, StatusDocumento
from app.ia.cliente import ClienteIA, ErroIA
from app.ingestao import classificador, extrator, ocr
from app.ingestao.privacidade import ocultar_cpf
from app.ingestao.schemas import SCHEMAS
from app.ingestao.schemas.base import Bloco, achatar
from app.ingestao.texto import trecho_esta_na_pagina
from app.servicos import eventos
from app.servicos.casos import ErroDeCaso, impedimentos_do_caso, mudar_status
from app.servicos.cofre import Cofre, ErroDeCofre

registro = logging.getLogger(__name__)

SD = StatusDocumento


def paginas_do_documento(doc: Documento, cofre: Cofre) -> list[str]:
    """Texto por página já lido e guardado (cifrado); lista vazia se ainda não foi lido."""
    if doc.texto_cifrado is None:
        return []
    return json.loads(cofre.decifrar(doc.texto_cifrado))


def gravar_extracao(db: Session, doc: Documento, dados: Bloco, paginas: list[str], modelo: str | None) -> None:
    """Transforma o schema preenchido em linhas de `campos_extraidos`, conferindo cada trecho."""
    doc.campos.clear()
    db.flush()
    confiancas: list[float] = []
    for ordem, plano in enumerate(achatar(dados)):
        campo = plano.campo
        confiancas.append(campo.confianca)
        doc.campos.append(
            CampoExtraido(
                campo=plano.caminho,
                grupo=plano.grupo,
                rotulo=plano.rotulo,
                tipo_dado=campo.TIPO,
                ordem=ordem,
                valor=campo.valor,
                valor_original=campo.valor,
                pagina=campo.pagina,
                trecho_origem=campo.trecho_origem,
                trecho_conferido=campo.valor is not None
                and trecho_esta_na_pagina(campo.trecho_origem, campo.pagina, paginas),
                confianca=campo.confianca,
                pessoal=campo.PESSOAL,
            )
        )
    doc.extraido_json = dados.model_dump(mode="json")
    # Média simples das confianças declaradas: indicador do documento, calculado pelo Python
    doc.confianca = sum(confiancas) / len(confiancas) if confiancas else None
    doc.modelo_ia = modelo
    doc.erro = None
    atualizar_status_do_documento(doc)


def atualizar_status_do_documento(doc: Documento) -> None:
    doc.status = SD.EXTRAIDO if any(c.pendente for c in doc.campos) else SD.VALIDADO


def sincronizar_caso(db: Session, caso, hoje: date) -> None:
    """EXTRAINDO → VALIDACAO_CAMPOS quando não resta documento na fila. Caso suspenso por
    conflito de interesse não avança: a passagem acontece quando a suspensão terminar."""
    if caso.status is not StatusCaso.EXTRAINDO:
        return
    if not caso.documentos or any(d.status.em_andamento for d in caso.documentos):
        return
    if impedimentos_do_caso(db, caso, hoje):
        return
    mudar_status(db, caso, StatusCaso.VALIDACAO_CAMPOS, None, hoje)


def processar(db: Session, documento_id: int, *, cofre: Cofre, ia: ClienteIA, config: Config) -> None:
    doc = db.get(Documento, documento_id)
    if doc is None or doc.status is not SD.NA_FILA:
        return  # removido, ou já apanhado por outra execução
    doc.status = SD.PROCESSANDO
    doc.processamento_iniciado_em = agora_utc()
    doc.erro = None
    db.commit()
    try:
        _processar(db, doc, cofre, ia, config)
    except (ocr.ErroDeLeitura, ErroIA, ErroDeCofre) as erro:
        db.rollback()
        _falhar(db, doc, str(erro))
    except Exception:  # erro de programa: registra no log do servidor, sem expor detalhes na tela
        registro.exception("Falha inesperada ao processar o documento %s", documento_id)
        db.rollback()
        _falhar(db, doc, "Erro inesperado no processamento. Tente reprocessar; se persistir, avise o administrador.")
    try:
        sincronizar_caso(db, doc.caso, config.hoje())
    except ErroDeCaso:
        db.rollback()


def _falhar(db: Session, doc: Documento, mensagem: str) -> None:
    doc.status = SD.FALHOU
    doc.erro = mensagem
    eventos.registrar(db, "DOCUMENTO_FALHOU", entidade="documento", entidade_id=doc.id, detalhes={"erro": mensagem})
    db.commit()


def _processar(db: Session, doc: Documento, cofre: Cofre, ia: ClienteIA, config: Config) -> None:
    paginas = paginas_do_documento(doc, cofre)
    if not paginas:
        if doc.arquivo_cifrado is None:
            raise ocr.ErroDeLeitura("O arquivo bruto deste documento já foi excluído (LGPD).")
        leitura = ocr.ler(cofre.decifrar(doc.arquivo_cifrado), doc.formato)
        paginas = [ocultar_cpf(p) for p in leitura.paginas]  # o CPF não é guardado nem vai à IA
        doc.paginas = len(paginas)
        doc.ocr = leitura.usou_ocr
        doc.texto_cifrado = cofre.cifrar_json(paginas)
        db.commit()
    if not any(p.strip() for p in paginas):
        raise ocr.ErroDeLeitura("Nenhum texto foi encontrado no documento, nem com OCR.")

    if doc.tipo is None:
        classificacao = classificador.classificar(
            ia, paginas, modelo=config.ia_modelo_classificacao, referencia=doc.hash_sha256
        )
        doc.tipo = classificacao.tipo
        doc.tipo_confianca = classificacao.confianca
        eventos.registrar(
            db,
            "DOCUMENTO_CLASSIFICADO",
            entidade="documento",
            entidade_id=doc.id,
            detalhes={
                "tipo": classificacao.tipo.value,
                "confianca": classificacao.confianca,
                "modelo": "simulado" if ia.simulado else config.ia_modelo_classificacao,
            },
        )
        if classificacao.confianca < LIMIAR_CONFIANCA:
            doc.status = SD.AGUARDANDO_TIPO  # o analista confirma o tipo antes da extração
            db.commit()
            return

    if doc.tipo not in SCHEMAS:
        doc.status = SD.SEM_EXTRACAO
        db.commit()
        return

    modelo = "simulado" if ia.simulado else config.ia_modelo_extracao
    extracao = extrator.extrair(ia, doc.tipo, paginas, modelo=config.ia_modelo_extracao, referencia=doc.hash_sha256)
    gravar_extracao(db, doc, extracao.dados, paginas, modelo)
    eventos.registrar(
        db,
        "DOCUMENTO_EXTRAIDO",
        entidade="documento",
        entidade_id=doc.id,
        detalhes={
            "tipo": doc.tipo.value,
            "modelo": modelo,
            "tentativas": extracao.tentativas,
            "campos": len(doc.campos),
            "pendentes": sum(1 for c in doc.campos if c.pendente),
        },
    )
    db.commit()
