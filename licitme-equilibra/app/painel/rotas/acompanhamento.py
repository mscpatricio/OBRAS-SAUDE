"""Depois da entrega (M7): protocolo, diligência, decisão e aditivo publicado, na tela do caso.

O registro do aditivo publicado gera a cobrança do êxito, com as parcelas.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.config import Config
from app.db.models import Caso, Usuario
from app.dominio.enums import StatusCaso
from app.dominio.validadores import decimal_br
from app.painel.web import avisar, exigir_perfil, ip_de, obter_config, obter_db, obter_ou_404
from app.servicos import acompanhamento as servico
from app.servicos.casos import ErroDeCaso

rotas = APIRouter()
acompanhante = exigir_perfil(*servico.PODE_ACOMPANHAR)
S = StatusCaso
DEPOIS_DA_ENTREGA = (S.ENTREGUE, S.PROTOCOLADO, S.EM_DILIGENCIA, S.DEFERIDO, S.DEFERIDO_PARCIAL, S.INDEFERIDO, S.ADITIVO_PUBLICADO, S.EXITO_COBRADO)


def contexto_de_acompanhamento(caso: Caso, usuario: Usuario) -> dict:
    return {
        "acompanha": caso.status in DEPOIS_DA_ENTREGA,
        "pode_acompanhar": usuario.perfil in servico.PODE_ACOMPANHAR,
        "decisoes": [(s.value, s.rotulo) for s in servico.DECISOES],
        "prazo_de_decisao": servico.prazo_de_decisao(caso),
    }


def _data(texto: str) -> date | None:
    try:
        return date.fromisoformat(texto.strip()) if texto.strip() else None
    except ValueError:
        return None


def _dinheiro(texto: str, nome: str) -> Decimal | None:
    texto = (texto or "").strip()
    if not texto:
        return None
    try:
        return decimal_br(texto)
    except ValueError:
        raise servico.ErroDeAcompanhamento(f"Valor inválido em {nome}.") from None


async def _executar(request: Request, db: Session, caso: Caso, acao, sucesso: str) -> RedirectResponse:
    """Roda a ação do serviço e volta para a tela do caso com o aviso certo."""
    try:
        extra = await acao()
    except ErroDeCaso as erro:
        db.rollback()
        avisar(request, str(erro), "erro")
    else:
        avisar(request, sucesso if not isinstance(extra, str) else f"{sucesso} {extra}")
    return RedirectResponse(f"/casos/{caso.id}#acompanhamento", 303)


@rotas.post("/casos/{caso_id}/protocolo")
async def protocolo(
    caso_id: int, request: Request, db: Session = Depends(obter_db), config: Config = Depends(obter_config), usuario: Usuario = Depends(acompanhante)
):
    caso = obter_ou_404(db, Caso, caso_id)
    form = await request.form()

    async def acao():
        return servico.registrar_protocolo(
            db, caso, data=_data(str(form.get("data") or "")), numero=str(form.get("numero") or ""), usuario=usuario, hoje=config.hoje(), ip=ip_de(request)
        )

    return await _executar(request, db, caso, acao, "Protocolo registrado.")


@rotas.post("/casos/{caso_id}/diligencia")
async def diligencia(
    caso_id: int, request: Request, db: Session = Depends(obter_db), config: Config = Depends(obter_config), usuario: Usuario = Depends(acompanhante)
):
    caso = obter_ou_404(db, Caso, caso_id)
    responder = (await request.form()).get("responder") == "1"

    async def acao():
        (servico.responder_diligencia if responder else servico.registrar_diligencia)(db, caso, usuario, config.hoje(), ip_de(request))

    return await _executar(request, db, caso, acao, "Diligência respondida: o pedido volta a aguardar a decisão." if responder else "Diligência registrada.")


@rotas.post("/casos/{caso_id}/decisao")
async def decisao(
    caso_id: int, request: Request, db: Session = Depends(obter_db), config: Config = Depends(obter_config), usuario: Usuario = Depends(acompanhante)
):
    caso = obter_ou_404(db, Caso, caso_id)
    form = await request.form()
    try:
        resultado = S(str(form.get("resultado") or ""))
    except ValueError:
        raise HTTPException(422, "Decisão inválida.") from None

    async def acao():
        servico.registrar_decisao(
            db, caso, resultado=resultado, data=_data(str(form.get("data") or "")),
            valor_concedido_mensal=_dinheiro(str(form.get("valor_concedido_mensal") or ""), "o acréscimo mensal concedido"),
            retroativo_concedido=_dinheiro(str(form.get("retroativo_concedido") or ""), "o retroativo concedido"),
            usuario=usuario, hoje=config.hoje(), ip=ip_de(request),
        )  # fmt: skip

    return await _executar(request, db, caso, acao, f"Decisão registrada: {resultado.rotulo.lower()}.")


@rotas.post("/casos/{caso_id}/aditivo")
async def aditivo(
    caso_id: int, request: Request, db: Session = Depends(obter_db), config: Config = Depends(obter_config), usuario: Usuario = Depends(acompanhante)
):
    caso = obter_ou_404(db, Caso, caso_id)
    form = await request.form()

    async def acao():
        cobranca = servico.registrar_aditivo(
            db, caso, data_aditivo=_data(str(form.get("data_aditivo") or "")),
            valor_concedido_mensal=_dinheiro(str(form.get("valor_concedido_mensal") or ""), "o acréscimo mensal do aditivo"),
            retroativo_concedido=_dinheiro(str(form.get("retroativo_concedido") or ""), "o retroativo do aditivo"),
            usuario=usuario, hoje=config.hoje(), config=config, ip=ip_de(request),
        )  # fmt: skip
        return f"Cobrança do êxito gerada em {cobranca.parcelas} parcela(s)."

    return await _executar(request, db, caso, acao, "Aditivo publicado registrado.")
