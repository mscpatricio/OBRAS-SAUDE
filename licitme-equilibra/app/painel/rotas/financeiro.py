"""Financeiro (M7.5): cobranças, parcelas, comissões e condições de honorários do caso."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Config
from app.db.models import Caso, Cobranca, Evento, Usuario
from app.dominio.enums import ROTULOS_STATUS_COBRANCA, ROTULOS_TIPO_COBRANCA, Perfil, StatusCaso, StatusCobranca, TipoCobranca
from app.dominio.validadores import decimal_br
from app.painel.web import avisar, exigir_perfil, ip_de, obter_config, obter_db, obter_ou_404, render
from app.servicos import acompanhamento, financeiro
from app.servicos.casos import ErroDeCaso

rotas = APIRouter()
operador = exigir_perfil(*financeiro.PODE_OPERAR_FINANCEIRO)
SITUACOES = {"abertas": "Em aberto", "pagas": "Pagas", "canceladas": "Canceladas", "todas": "Todas"}
_STATUS_DA_SITUACAO = {"abertas": StatusCobranca.PENDENTE, "pagas": StatusCobranca.PAGA, "canceladas": StatusCobranca.CANCELADA}


def _data(texto: str) -> date | None:
    try:
        return date.fromisoformat(texto.strip()) if texto.strip() else None
    except ValueError:
        return None


def _decimal(texto: str, nome: str, obrigatorio: bool = False) -> Decimal | None:
    texto = (texto or "").strip()
    if not texto:
        if obrigatorio:
            raise financeiro.ErroFinanceiro(f"Informe {nome}.")
        return None
    try:
        return decimal_br(texto)
    except ValueError:
        raise financeiro.ErroFinanceiro(f"Valor inválido em {nome}.") from None


def referencia(c: Cobranca) -> str:
    if c.tipo is TipoCobranca.MENSALIDADE and c.competencia:
        return f"Gestão Contínua · {c.competencia:%m/%Y}"
    return f"Caso nº {c.caso_id}" if c.caso_id else "—"


@rotas.get("/financeiro")
def painel(
    request: Request,
    situacao: str = "abertas",
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    _: Usuario = Depends(operador),
):
    situacao = situacao if situacao in SITUACOES else "abertas"
    hoje = config.hoje()
    todas = db.scalars(select(Cobranca).order_by(Cobranca.id.desc())).all()
    filtro = _STATUS_DA_SITUACAO.get(situacao)
    lista = [c for c in todas if filtro is None or c.status is filtro]
    aguardando = db.scalars(select(Caso).where(Caso.status == StatusCaso.ADITIVO_PUBLICADO).order_by(Caso.id)).all()
    return render(
        request,
        "financeiro/painel.html",
        cobrancas=[(c, financeiro.parcelas_de(c), referencia(c)) for c in lista],
        resumo=financeiro.resumo(list(todas), hoje),
        comissoes=financeiro.comissoes(list(todas)),
        situacao=situacao,
        situacoes=SITUACOES,
        aguardando=aguardando,
        tipos=ROTULOS_TIPO_COBRANCA,
        status=ROTULOS_STATUS_COBRANCA,
        referencia=referencia,
    )


@rotas.get("/financeiro/cobrancas/{cobranca_id}")
def detalhe(cobranca_id: int, request: Request, db: Session = Depends(obter_db), _: Usuario = Depends(operador)):
    cobranca = obter_ou_404(db, Cobranca, cobranca_id)
    historico = db.scalars(select(Evento).where(Evento.entidade == "cobranca", Evento.entidade_id == cobranca.id).order_by(Evento.id)).all()
    return render(
        request,
        "financeiro/cobranca.html",
        c=cobranca,
        parcelas=financeiro.parcelas_de(cobranca),
        pago=financeiro.valor_pago(cobranca),
        comissoes=financeiro.comissoes([cobranca]),
        historico=historico,
        tipos=ROTULOS_TIPO_COBRANCA,
        status=ROTULOS_STATUS_COBRANCA,
        referencia=referencia(cobranca),
        StatusCobranca=StatusCobranca,
    )


def _voltar(cobranca: Cobranca) -> RedirectResponse:
    return RedirectResponse(f"/financeiro/cobrancas/{cobranca.id}", 303)


@rotas.post("/financeiro/cobrancas/{cobranca_id}/parcelas/{numero}/pagar")
async def pagar(
    cobranca_id: int,
    numero: int,
    request: Request,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(operador),
):
    cobranca = obter_ou_404(db, Cobranca, cobranca_id)
    pago_em = _data(str((await request.form()).get("pago_em") or ""))
    try:
        if pago_em is None:
            raise financeiro.ErroFinanceiro("Informe a data do pagamento.")
        financeiro.registrar_pagamento(db, cobranca, numero, pago_em, usuario, config.hoje(), ip_de(request))
    except ErroDeCaso as erro:
        db.rollback()
        avisar(request, str(erro), "erro")
    else:
        avisar(request, f"Pagamento da parcela {numero} registrado.")
    return _voltar(cobranca)


@rotas.post("/financeiro/cobrancas/{cobranca_id}/parcelas/{numero}/desfazer")
def desfazer(cobranca_id: int, numero: int, request: Request, db: Session = Depends(obter_db), usuario: Usuario = Depends(operador)):
    cobranca = obter_ou_404(db, Cobranca, cobranca_id)
    try:
        financeiro.desfazer_pagamento(db, cobranca, numero, usuario, ip_de(request))
    except ErroDeCaso as erro:
        db.rollback()
        avisar(request, str(erro), "erro")
    else:
        avisar(request, f"Pagamento da parcela {numero} desfeito. O lançamento e a correção ficam no histórico.")
    return _voltar(cobranca)


@rotas.post("/financeiro/cobrancas/{cobranca_id}/cancelar")
async def cancelar(cobranca_id: int, request: Request, db: Session = Depends(obter_db), usuario: Usuario = Depends(operador)):
    cobranca = obter_ou_404(db, Cobranca, cobranca_id)
    try:
        financeiro.cancelar_cobranca(db, cobranca, str((await request.form()).get("motivo") or ""), usuario, ip_de(request))
    except ErroDeCaso as erro:
        db.rollback()
        avisar(request, str(erro), "erro")
    else:
        avisar(request, "Cobrança cancelada.")
    return _voltar(cobranca)


# ------------------------------------------------------------------ no caso: honorários e êxito


def contexto_financeiro(db: Session, caso: Caso, usuario: Usuario, config: Config) -> dict:
    """O que a tela do caso mostra sobre honorários e cobranças."""
    comerciais = db.scalars(select(Usuario).where(Usuario.perfil == Perfil.COMERCIAL, Usuario.ativo).order_by(Usuario.nome)).all()
    exito_cobrado = any(c.tipo is TipoCobranca.EXITO and c.status is not StatusCobranca.CANCELADA for c in caso.cobrancas)
    return {
        "condicoes": financeiro.condicoes_do_caso(caso, config),
        "cobrancas_do_caso": [(c, financeiro.parcelas_de(c)) for c in caso.cobrancas],
        "comerciais": comerciais,
        "pode_definir_condicoes": usuario.perfil in financeiro.PODE_DEFINIR_CONDICOES and not caso.produto.de_carteira and not exito_cobrado,
        "pode_operar_financeiro": usuario.perfil in financeiro.PODE_OPERAR_FINANCEIRO,
        "tem_honorarios": not caso.produto.de_carteira,
        "parcelas_max": config.exito_parcelas_max,
        "tipos_de_cobranca": ROTULOS_TIPO_COBRANCA,
        "status_de_cobranca": ROTULOS_STATUS_COBRANCA,
    }


@rotas.post("/casos/{caso_id}/honorarios")
async def honorarios(
    caso_id: int,
    request: Request,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(exigir_perfil(*financeiro.PODE_DEFINIR_CONDICOES)),
):
    caso = obter_ou_404(db, Caso, caso_id)
    form = await request.form()
    texto = {k: str(form.get(k) or "").strip() for k in ("valor_fixo", "percentual_exito", "parcelas_exito", "comercial_id", "comissao_comercial_pct", "advogado_parceiro", "comissao_advogado_pct")}
    try:
        try:
            parcelas = int(texto["parcelas_exito"])
            comercial = db.get(Usuario, int(texto["comercial_id"])) if texto["comercial_id"] else None
        except ValueError:
            raise financeiro.ErroFinanceiro("Informe o número de parcelas do êxito.") from None
        if texto["comercial_id"] and comercial is None:
            raise financeiro.ErroFinanceiro("Comercial não encontrado.")
        financeiro.salvar_honorarios(
            db, caso,
            valor_fixo=_decimal(texto["valor_fixo"], "o valor fixo"),
            percentual_exito=_decimal(texto["percentual_exito"], "o percentual de êxito", True),
            parcelas_exito=parcelas,
            comercial=comercial,
            comissao_comercial_pct=_decimal(texto["comissao_comercial_pct"], "a comissão do comercial", True),
            advogado_parceiro=texto["advogado_parceiro"],
            comissao_advogado_pct=_decimal(texto["comissao_advogado_pct"], "a comissão do advogado parceiro", True),
            usuario=usuario, config=config, ip=ip_de(request),
        )  # fmt: skip
    except ErroDeCaso as erro:
        db.rollback()
        avisar(request, str(erro), "erro")
    else:
        avisar(request, "Condições de cobrança registradas.")
    return RedirectResponse(f"/casos/{caso.id}#financeiro", 303)


@rotas.post("/casos/{caso_id}/exito/confirmar")
async def confirmar_exito(
    caso_id: int,
    request: Request,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(operador),
):
    caso = obter_ou_404(db, Caso, caso_id)
    try:
        acompanhamento.confirmar_cobranca_do_exito(db, caso, usuario, config.hoje(), ip_de(request))
    except ErroDeCaso as erro:
        db.rollback()
        avisar(request, str(erro), "erro")
    else:
        avisar(request, f"Caso nº {caso.id}: cobrança do êxito confirmada. O caso está encerrado; os pagamentos seguem aqui no financeiro.")
    do_painel = (await request.form()).get("voltar") == "financeiro"
    return RedirectResponse("/financeiro" if do_painel else f"/casos/{caso.id}#financeiro", 303)

