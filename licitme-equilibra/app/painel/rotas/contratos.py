from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Config
from app.db.models import Cliente, Contrato, Orgao, Posto, Usuario
from app.dominio import enums as e
from app.motor import prazos
from app.painel.formularios import ContratoForm, PostoForm, validar
from app.painel.web import (
    PODE_CADASTRAR,
    avisar,
    exigir_perfil,
    ip_de,
    obter_config,
    obter_db,
    obter_ou_404,
    render,
    usuario_atual,
)
from app.servicos import eventos
from app.servicos.casos import recalcular_prazos
from app.servicos.conflito import impedimentos_ativos

rotas = APIRouter()


def _form(request: Request, db: Session, cliente: Cliente, contrato: Contrato | None, valores, erros, status_code=200):
    return render(
        request,
        "contratos/form.html",
        status_code=status_code,
        cliente=cliente,
        contrato=contrato,
        v=valores,
        erros=erros,
        esferas=list(e.Esfera),
        categorias=list(e.CategoriaContrato),
        indices=list(e.NomeIndice),
        orgaos=db.scalars(select(Orgao).order_by(Orgao.nome)).all(),
    )


def _detalhe(request: Request, db: Session, config: Config, contrato: Contrato, valores=None, erros=None, status_code=200):
    hoje = config.hoje()
    return render(
        request,
        "contratos/detalhe.html",
        status_code=status_code,
        contrato=contrato,
        prazo=prazos.prazo_protocolo(contrato.fim_vigencia, hoje, contrato.data_prevista_prorrogacao),
        impedimentos=impedimentos_ativos(db, [contrato.orgao_id], hoje),
        escalas=list(e.Escala),
        v=valores or {},
        erros=erros or {},
    )


def _duplicado(db: Session, cliente: Cliente, form: ContratoForm, ignorar_id: int | None = None) -> bool:
    consulta = select(Contrato.id).where(
        Contrato.cliente_id == cliente.id,
        Contrato.orgao_id == form.orgao_id,
        Contrato.numero == form.numero,
    )
    if ignorar_id is not None:
        consulta = consulta.where(Contrato.id != ignorar_id)
    return db.scalar(consulta) is not None


@rotas.get("/clientes/{cliente_id}/contratos/novo")
def novo(
    cliente_id: int,
    request: Request,
    orgao_id: int | None = None,
    db: Session = Depends(obter_db),
    _: Usuario = Depends(exigir_perfil(*PODE_CADASTRAR)),
):
    return _form(request, db, obter_ou_404(db, Cliente, cliente_id), None, {"orgao_id": orgao_id}, {})


@rotas.post("/clientes/{cliente_id}/contratos/novo")
async def criar(
    cliente_id: int,
    request: Request,
    db: Session = Depends(obter_db),
    usuario: Usuario = Depends(exigir_perfil(*PODE_CADASTRAR)),
):
    cliente = obter_ou_404(db, Cliente, cliente_id)
    dados = await request.form()
    form, erros = validar(ContratoForm, dados)
    if form and db.get(Orgao, form.orgao_id) is None:
        erros["orgao_id"] = "Órgão não encontrado. Cadastre o órgão antes do contrato."
    elif form and _duplicado(db, cliente, form):
        erros["numero"] = "Este cliente já tem um contrato com este número neste órgão."
    if erros or not form:
        return _form(request, db, cliente, None, dados, erros, 422)
    contrato = Contrato(cliente_id=cliente.id, **form.model_dump())
    db.add(contrato)
    db.flush()
    eventos.registrar(db, "CONTRATO_CRIADO", usuario=usuario, entidade="contrato", entidade_id=contrato.id, ip=ip_de(request))
    db.commit()
    avisar(request, "Contrato cadastrado.")
    return RedirectResponse(f"/contratos/{contrato.id}", 303)


@rotas.get("/contratos/{contrato_id}")
def detalhe(
    contrato_id: int,
    request: Request,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    _: Usuario = Depends(usuario_atual),
):
    return _detalhe(request, db, config, obter_ou_404(db, Contrato, contrato_id))


@rotas.get("/contratos/{contrato_id}/editar")
def editar(
    contrato_id: int,
    request: Request,
    orgao_id: int | None = None,
    db: Session = Depends(obter_db),
    _: Usuario = Depends(exigir_perfil(*PODE_CADASTRAR)),
):
    contrato = obter_ou_404(db, Contrato, contrato_id)
    valores = {c: getattr(contrato, c) for c in ContratoForm.model_fields}
    if orgao_id is not None:
        valores["orgao_id"] = orgao_id
    return _form(request, db, contrato.cliente, contrato, valores, {})


@rotas.post("/contratos/{contrato_id}/editar")
async def atualizar(
    contrato_id: int,
    request: Request,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(exigir_perfil(*PODE_CADASTRAR)),
):
    contrato = obter_ou_404(db, Contrato, contrato_id)
    dados = await request.form()
    form, erros = validar(ContratoForm, dados)
    if form and db.get(Orgao, form.orgao_id) is None:
        erros["orgao_id"] = "Órgão não encontrado. Cadastre o órgão antes do contrato."
    elif form and _duplicado(db, contrato.cliente, form, ignorar_id=contrato.id):
        erros["numero"] = "Este cliente já tem um contrato com este número neste órgão."
    if erros or not form:
        return _form(request, db, contrato.cliente, contrato, dados, erros, 422)
    for campo, valor in form.model_dump().items():
        setattr(contrato, campo, valor)
    db.flush()
    recalcular_prazos(db, contrato.cliente, config.hoje())
    eventos.registrar(db, "CONTRATO_ALTERADO", usuario=usuario, entidade="contrato", entidade_id=contrato.id, ip=ip_de(request))
    db.commit()
    avisar(request, "Contrato atualizado. Prazos dos casos em andamento recalculados.")
    return RedirectResponse(f"/contratos/{contrato.id}", 303)


@rotas.post("/contratos/{contrato_id}/postos")
async def criar_posto(
    contrato_id: int,
    request: Request,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(exigir_perfil(*PODE_CADASTRAR)),
):
    contrato = obter_ou_404(db, Contrato, contrato_id)
    dados = await request.form()
    form, erros = validar(PostoForm, dados)
    if erros or not form:
        return _detalhe(request, db, config, contrato, dados, erros, 422)
    posto = Posto(contrato_id=contrato.id, **form.model_dump())
    db.add(posto)
    db.flush()
    eventos.registrar(db, "POSTO_CRIADO", usuario=usuario, entidade="posto", entidade_id=posto.id, ip=ip_de(request))
    db.commit()
    avisar(request, "Posto incluído.")
    return RedirectResponse(f"/contratos/{contrato.id}#postos", 303)


@rotas.post("/postos/{posto_id}/excluir")
def excluir_posto(
    posto_id: int,
    request: Request,
    db: Session = Depends(obter_db),
    usuario: Usuario = Depends(exigir_perfil(*PODE_CADASTRAR)),
):
    posto = obter_ou_404(db, Posto, posto_id)
    contrato_id = posto.contrato_id
    eventos.registrar(
        db,
        "POSTO_EXCLUIDO",
        usuario=usuario,
        entidade="posto",
        entidade_id=posto.id,
        detalhes={"contrato_id": contrato_id, "funcao": posto.funcao, "quantidade": posto.quantidade},
        ip=ip_de(request),
    )
    db.delete(posto)
    db.commit()
    avisar(request, "Posto excluído.")
    return RedirectResponse(f"/contratos/{contrato_id}#postos", 303)
