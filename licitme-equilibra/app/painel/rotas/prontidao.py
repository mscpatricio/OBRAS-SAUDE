"""Prontidão: o que falta para o primeiro dossiê real (servidor, base curada, equipe).

A tela só faz conferências locais. Os testes que falam com a IA, o PNCP e o servidor de
e-mail rodam pelo comando `python -m app.cli verificar --tudo`.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.config import Config
from app.db.models import Usuario
from app.painel.web import obter_config, obter_db, render, usuario_atual
from app.servicos import prontidao

rotas = APIRouter()


@rotas.get("/prontidao")
def ver(
    request: Request,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    _usuario: Usuario = Depends(usuario_atual),
):
    itens = prontidao.itens_locais(db, config)
    return render(request, "prontidao.html", grupos=prontidao.por_grupo(itens), resumo=prontidao.resumo(itens))
