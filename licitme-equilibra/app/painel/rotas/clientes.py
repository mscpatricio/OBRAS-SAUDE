from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import Config
from app.db.models import Cliente, Contrato, Usuario
from app.dominio import enums as e
from app.painel.formularios import ClienteForm, validar
from app.painel.rotas.gestao import contexto_de_gestao
from app.painel.web import PODE_CADASTRAR, avisar, exigir_perfil, ip_de, obter_config, obter_db, obter_ou_404, render, usuario_atual
from app.servicos import eventos

rotas = APIRouter()


def _form(request: Request, cliente: Cliente | None, valores, erros, status_code=200):
    return render(
        request,
        "clientes/form.html",
        status_code=status_code,
        cliente=cliente,
        v=valores,
        erros=erros,
        portes=list(e.Porte),
        regimes=list(e.RegimeTributario),
    )


@rotas.get("/clientes")
def listar(request: Request, db: Session = Depends(obter_db), _: Usuario = Depends(usuario_atual)):
    linhas = db.execute(
        select(Cliente, func.count(Contrato.id), func.min(Contrato.fim_vigencia))
        .outerjoin(Contrato, Contrato.cliente_id == Cliente.id)
        .group_by(Cliente.id)
        .order_by(Cliente.razao_social)
    ).all()
    return render(request, "clientes/lista.html", linhas=linhas)


@rotas.get("/clientes/novo")
def novo(request: Request, _: Usuario = Depends(exigir_perfil(*PODE_CADASTRAR))):
    return _form(request, None, {}, {})


@rotas.post("/clientes/novo")
async def criar(
    request: Request, db: Session = Depends(obter_db), usuario: Usuario = Depends(exigir_perfil(*PODE_CADASTRAR))
):
    dados = await request.form()
    form, erros = validar(ClienteForm, dados)
    if form and db.scalar(select(Cliente.id).where(Cliente.cnpj == form.cnpj)):
        erros["cnpj"] = "Já existe um cliente com este CNPJ."
    if erros or not form:
        return _form(request, None, dados, erros, 422)
    cliente = Cliente(**form.model_dump())
    db.add(cliente)
    db.flush()
    eventos.registrar(db, "CLIENTE_CRIADO", usuario=usuario, entidade="cliente", entidade_id=cliente.id, ip=ip_de(request))
    db.commit()
    avisar(request, "Cliente cadastrado.")
    return RedirectResponse(f"/clientes/{cliente.id}", 303)


@rotas.get("/clientes/{cliente_id}")
def detalhe(
    cliente_id: int,
    request: Request,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(usuario_atual),
):
    cliente = obter_ou_404(db, Cliente, cliente_id)
    return render(request, "clientes/detalhe.html", cliente=cliente, **contexto_de_gestao(db, cliente, usuario, config))


@rotas.get("/clientes/{cliente_id}/editar")
def editar(
    cliente_id: int,
    request: Request,
    db: Session = Depends(obter_db),
    _: Usuario = Depends(exigir_perfil(*PODE_CADASTRAR)),
):
    cliente = obter_ou_404(db, Cliente, cliente_id)
    valores = {c: getattr(cliente, c) for c in ClienteForm.model_fields}
    return _form(request, cliente, valores, {})


@rotas.post("/clientes/{cliente_id}/editar")
async def atualizar(
    cliente_id: int,
    request: Request,
    db: Session = Depends(obter_db),
    usuario: Usuario = Depends(exigir_perfil(*PODE_CADASTRAR)),
):
    cliente = obter_ou_404(db, Cliente, cliente_id)
    dados = await request.form()
    form, erros = validar(ClienteForm, dados)
    if form and db.scalar(select(Cliente.id).where(Cliente.cnpj == form.cnpj, Cliente.id != cliente.id)):
        erros["cnpj"] = "Já existe um cliente com este CNPJ."
    if erros or not form:
        return _form(request, cliente, dados, erros, 422)
    for campo, valor in form.model_dump().items():
        setattr(cliente, campo, valor)
    eventos.registrar(db, "CLIENTE_ALTERADO", usuario=usuario, entidade="cliente", entidade_id=cliente.id, ip=ip_de(request))
    db.commit()
    avisar(request, "Cliente atualizado.")
    return RedirectResponse(f"/clientes/{cliente.id}", 303)
