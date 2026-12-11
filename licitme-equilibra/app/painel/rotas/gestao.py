"""Gestão Contínua (P6) na tela do cliente: contratação, relatórios mensais e alertas."""

from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Config
from app.db.models import Alerta, Cliente, Contrato, GestaoContinua, RelatorioMensal, Usuario
from app.dominio.enums import Perfil
from app.dominio.validadores import decimal_br
from app.entregaveis import carteira
from app.painel.web import PODE_CADASTRAR, avisar, exigir_perfil, ip_de, obter_config, obter_db, obter_ou_404, render, usuario_atual
from app.radar import pncp
from app.servicos import eventos, financeiro, gestao
from app.servicos.casos import ErroDeCaso

rotas = APIRouter()
PODE_GERAR_RELATORIO = (Perfil.ADMIN, Perfil.ANALISTA, Perfil.COMERCIAL)
MAXIMO_DE_ALERTAS = 200


def _data(texto: str) -> date | None:
    try:
        return date.fromisoformat(texto.strip()) if texto.strip() else None
    except ValueError:
        return None


def _mes(texto: str) -> date | None:
    """"2026-11" (campo de mês do navegador) → 01/11/2026."""
    return _data(f"{texto.strip()}-01") if texto.strip() else None


def contexto_de_gestao(db: Session, cliente: Cliente, usuario: Usuario, config: Config) -> dict:
    """O que a tela do cliente mostra sobre a Gestão Contínua, os relatórios e o radar."""
    hoje = config.hoje()
    gestoes = db.scalars(select(GestaoContinua).where(GestaoContinua.cliente_id == cliente.id).order_by(GestaoContinua.id.desc())).all()
    vigente = next((g for g in gestoes if g.fim is None or g.fim >= hoje), None)
    publicados = pncp.contratos_do_fornecedor(db, cliente.cnpj, hoje)
    importados = set(db.scalars(select(Contrato.id_pncp).where(Contrato.cliente_id == cliente.id, Contrato.id_pncp.is_not(None))))
    ativos = db.scalars(select(Usuario).where(Usuario.ativo).order_by(Usuario.nome)).all()
    return {
        "gestao": vigente,
        "gestoes_encerradas": [g for g in gestoes if g is not vigente],
        "relatorios": db.scalars(select(RelatorioMensal).where(RelatorioMensal.cliente_id == cliente.id).order_by(RelatorioMensal.competencia.desc())).all(),
        "alertas_do_cliente": db.scalars(select(Alerta).where(Alerta.cliente_id == cliente.id).order_by(Alerta.id.desc()).limit(10)).all(),
        "publicados_fora_da_carteira": [c for c in publicados if c.numero_controle not in importados],
        "analistas": [u for u in ativos if u.perfil is Perfil.ANALISTA],
        "comerciais": [u for u in ativos if u.perfil is Perfil.COMERCIAL],
        "pode_ativar_gestao": usuario.perfil in gestao.PODE_ATIVAR,
        "pode_gerar_relatorio": usuario.perfil in PODE_GERAR_RELATORIO,
        "pode_importar": usuario.perfil in PODE_CADASTRAR,
        "mes_anterior": financeiro.primeiro_dia(financeiro.primeiro_dia(hoje) - timedelta(days=1)),
        "mes_por_extenso": carteira.mes_por_extenso,
        "comissao_padrao": config.comissao_comercial_pct,
    }


@rotas.post("/clientes/{cliente_id}/gestao/ativar")
async def ativar(
    cliente_id: int,
    request: Request,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(exigir_perfil(*gestao.PODE_ATIVAR)),
):
    cliente = obter_ou_404(db, Cliente, cliente_id)
    form = await request.form()
    t = {k: str(form.get(k) or "").strip() for k in ("analista_id", "inicio", "valor_mensalidade", "dia_vencimento", "comercial_id", "comissao_comercial_pct")}
    try:
        try:
            analista = db.get(Usuario, int(t["analista_id"])) if t["analista_id"] else None
            comercial = db.get(Usuario, int(t["comercial_id"])) if t["comercial_id"] else None
            dia = int(t["dia_vencimento"])
            mensalidade = decimal_br(t["valor_mensalidade"])
            comissao = decimal_br(t["comissao_comercial_pct"]) if t["comissao_comercial_pct"] else config.comissao_comercial_pct
        except ValueError:
            raise gestao.ErroDeGestao("Preencha a mensalidade, o dia de vencimento e a comissão com números válidos.") from None
        inicio = _data(t["inicio"])
        if inicio is None:
            raise gestao.ErroDeGestao("Informe a data de início da gestão.")
        gestao.ativar(
            db, cliente, analista=analista, inicio=inicio, valor_mensalidade=mensalidade, dia_vencimento=dia, comercial=comercial,
            comissao_comercial_pct=comissao, usuario=usuario, hoje=config.hoje(), ip=ip_de(request),
        )  # fmt: skip
    except ErroDeCaso as erro:
        db.rollback()
        avisar(request, str(erro), "erro")
    else:
        avisar(request, "Gestão Contínua contratada. A rotina diária passa a vigiar os contratos deste cliente; a mensal gera a mensalidade e o relatório.")
    return RedirectResponse(f"/clientes/{cliente.id}#gestao", 303)


@rotas.post("/gestoes/{gestao_id}/encerrar")
async def encerrar(
    gestao_id: int, request: Request, db: Session = Depends(obter_db), usuario: Usuario = Depends(exigir_perfil(*gestao.PODE_ATIVAR))
):
    registro = obter_ou_404(db, GestaoContinua, gestao_id)
    fim = _data(str((await request.form()).get("fim") or ""))
    try:
        if fim is None:
            raise gestao.ErroDeGestao("Informe a data de encerramento.")
        gestao.encerrar(db, registro, fim, usuario, ip_de(request))
    except ErroDeCaso as erro:
        db.rollback()
        avisar(request, str(erro), "erro")
    else:
        avisar(request, f"Gestão Contínua encerrada em {fim:%d/%m/%Y}. O mês do encerramento ainda tem mensalidade.")
    return RedirectResponse(f"/clientes/{registro.cliente_id}#gestao", 303)


@rotas.post("/clientes/{cliente_id}/relatorios")
async def gerar_relatorio(
    cliente_id: int,
    request: Request,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(exigir_perfil(*PODE_GERAR_RELATORIO)),
):
    cliente = obter_ou_404(db, Cliente, cliente_id)
    competencia = _mes(str((await request.form()).get("competencia") or ""))
    try:
        if competencia is None:
            raise gestao.ErroDeGestao("Informe o mês do relatório.")
        existia = db.scalar(select(RelatorioMensal.id).where(RelatorioMensal.cliente_id == cliente.id, RelatorioMensal.competencia == competencia))
        gestao.gerar_relatorio(db, cliente, competencia, config.hoje(), usuario=usuario, fuso=config.fuso_horario)
    except ErroDeCaso as erro:
        db.rollback()
        avisar(request, str(erro), "erro")
    else:
        mes = carteira.mes_por_extenso(competencia)
        avisar(request, f"O relatório de {mes} já existia e não é refeito: ele é o que foi apresentado ao cliente." if existia else f"Relatório de {mes} gerado.")
    return RedirectResponse(f"/clientes/{cliente.id}#relatorios", 303)


@rotas.get("/relatorios/{relatorio_id}/relatorio.pdf")
def baixar_relatorio(relatorio_id: int, request: Request, db: Session = Depends(obter_db), usuario: Usuario = Depends(usuario_atual)):
    relatorio = obter_ou_404(db, RelatorioMensal, relatorio_id)
    pdf = carteira.gerar_relatorio_mensal(relatorio)
    eventos.registrar(
        db, "RELATORIO_MENSAL_BAIXADO", usuario=usuario, entidade="cliente", entidade_id=relatorio.cliente_id,
        detalhes={"relatorio_id": relatorio.id}, ip=ip_de(request),
    )  # fmt: skip
    db.commit()
    nome = carteira.nome_do_relatorio(relatorio)
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{nome}"'})


@rotas.get("/alertas")
def alertas(request: Request, meus: str = "", db: Session = Depends(obter_db), usuario: Usuario = Depends(usuario_atual)):
    consulta = select(Alerta).order_by(Alerta.id.desc()).limit(MAXIMO_DE_ALERTAS)
    if meus:
        consulta = consulta.where(Alerta.destinatario_id == usuario.id)
    return render(request, "gestao/alertas.html", alertas=db.scalars(consulta).all(), meus=bool(meus), maximo=MAXIMO_DE_ALERTAS)
