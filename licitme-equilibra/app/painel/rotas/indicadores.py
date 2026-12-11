"""Indicadores (M7.7): dossiês por mês, tempo por etapa, deferimento, valor concedido e receita."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.config import Config
from app.db.models import Usuario
from app.entregaveis.carteira import MESES
from app.painel.web import obter_config, obter_db, render, usuario_atual
from app.servicos import indicadores

rotas = APIRouter()


@rotas.get("/indicadores")
def painel(request: Request, db: Session = Depends(obter_db), config: Config = Depends(obter_config), _: Usuario = Depends(usuario_atual)):
    dados = indicadores.calcular(db, config.hoje(), config.fuso_horario)
    maior = max((n for _mes, n in dados.dossies_por_mes), default=0)
    # largura da barra em %, só para o desenho (o número exato vai escrito ao lado)
    meses = [(f"{MESES[mes.month - 1][:3]}/{mes:%y}", n, (n * 100) // maior if maior else 0) for mes, n in dados.dossies_por_mes]
    return render(request, "indicadores/painel.html", i=dados, meses=meses)
