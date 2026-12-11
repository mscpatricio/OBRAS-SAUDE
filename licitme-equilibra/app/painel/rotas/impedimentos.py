"""Cadastro de impedimentos (conflito de interesse) da equipe."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.config import Config
from app.db.models import Impedimento, Orgao, Usuario
from app.painel.formularios import EncerrarImpedimentoForm, ImpedimentoForm, validar
from app.painel.web import (
    SO_ADMIN,
    avisar,
    exigir_perfil,
    ip_de,
    obter_config,
    obter_db,
    obter_ou_404,
    render,
    usuario_atual,
)
from app.servicos.impedimentos import encerrar_impedimento, registrar_impedimento

rotas = APIRouter()


def _lista(request: Request, db: Session, valores, erros, status_code=200):
    impedimentos = db.scalars(
        select(Impedimento)
        .options(selectinload(Impedimento.orgao))
        .join(Orgao)
        .order_by(Orgao.nome, Impedimento.membro_equipe)
    ).all()
    membros = sorted(set(db.scalars(select(Usuario.nome).where(Usuario.ativo))) | {i.membro_equipe for i in impedimentos})
    return render(
        request,
        "impedimentos/lista.html",
        status_code=status_code,
        impedimentos=impedimentos,
        orgaos=db.scalars(select(Orgao).order_by(Orgao.nome)).all(),
        membros=membros,
        v=valores,
        erros=erros,
    )


def _plural(n: int, um: str, varios: str) -> str:
    return f"1 {um}" if n == 1 else f"{n} {varios}"


@rotas.get("/impedimentos")
def listar(
    request: Request,
    orgao_id: int | None = None,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    _: Usuario = Depends(usuario_atual),
):
    return _lista(request, db, {"inicio": config.hoje(), "orgao_id": orgao_id}, {})


@rotas.post("/impedimentos")
async def criar(
    request: Request,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(exigir_perfil(*SO_ADMIN)),
):
    dados = await request.form()
    form, erros = validar(ImpedimentoForm, dados)
    orgao = db.get(Orgao, form.orgao_id) if form else None
    if form and orgao is None:
        erros["orgao_id"] = "Órgão não encontrado."
    if erros or not form or not orgao:
        return _lista(request, db, dados, erros, 422)
    hoje: date = config.hoje()
    impedimento, alcancados = registrar_impedimento(
        db,
        orgao=orgao,
        membro_equipe=form.membro_equipe,
        motivo=form.motivo,
        inicio=form.inicio,
        fim=form.fim,
        usuario=usuario,
        hoje=hoje,
        ip=ip_de(request),
    )
    mensagem = f"Impedimento registrado: novos casos com {orgao.nome} ficam bloqueados"
    if impedimento.inicio > hoje:
        mensagem += f" a partir de {impedimento.inicio:%d/%m/%Y}"
    if alcancados:
        quantos = _plural(len(alcancados), "caso em andamento", "casos em andamento")
        if impedimento.ativo_em(hoje):
            verbo = "foi suspenso" if len(alcancados) == 1 else "foram suspensos"
        else:
            verbo = "será suspenso nessa data" if len(alcancados) == 1 else "serão suspensos nessa data"
        mensagem += f"; {quantos} {verbo}"
    avisar(request, mensagem + ".")
    return RedirectResponse("/impedimentos", 303)


@rotas.post("/impedimentos/{impedimento_id}/encerrar")
async def encerrar(
    impedimento_id: int,
    request: Request,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(exigir_perfil(*SO_ADMIN)),
):
    impedimento = obter_ou_404(db, Impedimento, impedimento_id)
    form, erros = validar(EncerrarImpedimentoForm, await request.form())
    if form and form.fim < impedimento.inicio:
        erros["fim"] = "O fim não pode ser anterior ao início."
    if erros or not form:
        avisar(request, f"Não foi possível encerrar: {erros.get('fim', 'data inválida')}", "erro")
        return RedirectResponse("/impedimentos", 303)
    liberados = encerrar_impedimento(db, impedimento, form.fim, usuario, config.hoje(), ip=ip_de(request))
    mensagem = "Impedimento encerrado na data informada"
    if liberados:
        quantos = _plural(len(liberados), "caso voltou", "casos voltaram")
        mensagem += f"; {quantos} a andar"
    avisar(request, mensagem + ".")
    return RedirectResponse("/impedimentos", 303)
