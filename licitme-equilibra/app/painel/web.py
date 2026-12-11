"""Infraestrutura das telas: templates, filtros, sessão, CSRF e dependências."""

from __future__ import annotations

import secrets
from collections.abc import Iterator
from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import Depends, HTTPException, Request
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.config import Config
from app.db.models import Usuario
from app.dominio.enums import Perfil, StatusCaso
from app.dominio.validadores import formatar_brl, formatar_cnpj
from app.motor import prazos

PASTA = Path(__file__).parent
templates = Jinja2Templates(directory=PASTA / "templates")


# ------------------------------------------------------------------ filtros


def _data_br(valor: date | None) -> str:
    return valor.strftime("%d/%m/%Y") if valor else "—"


def _numero_br(valor) -> str:
    if valor is None:
        return "—"
    texto = format(valor.normalize(), "f") if hasattr(valor, "normalize") else str(valor)
    return texto.replace(".", ",")


def _opcoes(itens) -> list[tuple[str, str]]:
    """(valor, rótulo) de cada membro de uma enumeração, para os campos de seleção."""
    return [(i.value, i.rotulo) for i in itens]


templates.env.globals["opcoes"] = _opcoes
templates.env.filters["brl"] = formatar_brl
templates.env.filters["cnpj"] = formatar_cnpj
templates.env.filters["data_br"] = _data_br
templates.env.filters["numero_br"] = _numero_br


# Só formatação de números que o motor já calculou e gravou como texto (JSON).
def _decimal_texto(valor) -> Decimal | None:
    try:
        return Decimal(str(valor)) if valor is not None else None
    except ArithmeticError:
        return None


def _numero2(valor) -> str:
    valor = _decimal_texto(valor)
    if valor is None:
        return "—"
    return format(valor.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP).normalize(), "f").replace(".", ",")


def _data_iso(valor) -> str:
    try:
        return date.fromisoformat(str(valor)).strftime("%d/%m/%Y")
    except ValueError:
        return "—"


templates.env.filters["decimal_texto"] = _decimal_texto
templates.env.filters["numero2"] = _numero2
templates.env.filters["data_iso"] = _data_iso


# ------------------------------------------------------------------ dependências


class NaoAutenticado(Exception):
    pass


def obter_config(request: Request) -> Config:
    return request.app.state.config


def obter_db(request: Request) -> Iterator[Session]:
    with request.app.state.fabrica() as db:
        yield db


def usuario_atual(request: Request, db: Session = Depends(obter_db)) -> Usuario:
    uid = request.session.get("uid")
    usuario = db.get(Usuario, uid) if uid else None
    if usuario is None or not usuario.ativo:
        request.session.clear()
        raise NaoAutenticado
    request.state.usuario = usuario
    return usuario


def exigir_perfil(*perfis: Perfil):
    def dependencia(usuario: Usuario = Depends(usuario_atual)) -> Usuario:
        if usuario.perfil not in perfis:
            raise HTTPException(403, "Seu perfil não tem permissão para esta operação.")
        return usuario

    return dependencia


# Quem pode o quê na Fase 1
PODE_CADASTRAR = (Perfil.ADMIN, Perfil.ANALISTA, Perfil.COMERCIAL)
PODE_ABRIR_CASO = (Perfil.ADMIN, Perfil.ANALISTA)
# Documentos têm dados pessoais (folha): comercial e financeiro não os abrem
PODE_OPERAR_DOCUMENTOS = (Perfil.ADMIN, Perfil.ANALISTA)
SO_ADMIN = (Perfil.ADMIN,)


def token_csrf(request: Request) -> str:
    token = request.session.get("csrf")
    if not token:
        token = request.session["csrf"] = secrets.token_urlsafe(32)
    return token


async def verificar_csrf(request: Request) -> None:
    """Todo POST precisa do token da sessão (campo `csrf_token` ou cabeçalho X-CSRF-Token)."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    # Recusa o envio grande demais antes de ler o corpo (o limite por arquivo é conferido depois)
    limite = (request.app.state.config.upload_max_mb * 4 + 1) * 1024 * 1024
    if int(request.headers.get("content-length") or 0) > limite:
        raise HTTPException(413, "O envio passa do tamanho máximo aceito.")
    enviado = request.headers.get("X-CSRF-Token") or (await request.form()).get("csrf_token")
    esperado = request.session.get("csrf")
    if not esperado or not isinstance(enviado, str) or not secrets.compare_digest(enviado, esperado):
        raise HTTPException(403, "Sessão expirada ou formulário inválido. Recarregue a página e tente de novo.")


def ip_de(request: Request) -> str | None:
    return request.client.host if request.client else None


# ------------------------------------------------------------------ renderização


def avisar(request: Request, mensagem: str, tipo: str = "ok") -> None:
    """Mensagem mostrada uma vez na próxima página."""
    request.session.setdefault("avisos", []).append({"tipo": tipo, "texto": mensagem})


def _alerta(config: Config):
    def alerta(data_limite: date | None) -> dict[str, Any] | None:
        if data_limite is None:
            return None
        hoje = config.hoje()
        return {"nivel": prazos.nivel_alerta(data_limite, hoje).value, "dias": (data_limite - hoje).days}

    return alerta


def _data_hora(config: Config):
    fuso = ZoneInfo(config.fuso_horario)

    def data_hora(valor: datetime | None) -> str:
        if valor is None:
            return "—"
        if valor.tzinfo is None:  # o SQLite devolve sem fuso; o valor gravado é UTC
            valor = valor.replace(tzinfo=UTC)
        return valor.astimezone(fuso).strftime("%d/%m/%Y %H:%M")

    return data_hora


def render(request: Request, nome: str, status_code: int = 200, **contexto: Any):
    config: Config = request.app.state.config
    contexto.update(
        usuario=getattr(request.state, "usuario", None),
        csrf_token=token_csrf(request),
        avisos=request.session.pop("avisos", []),
        alerta=_alerta(config),
        data_hora=_data_hora(config),
        limite_de=lambda c: prazos.data_limite_protocolo(c.fim_vigencia, c.data_prevista_prorrogacao)[0],
        hoje=config.hoje(),
        Perfil=Perfil,
        StatusCaso=StatusCaso,
    )
    return templates.TemplateResponse(request, nome, contexto, status_code=status_code)


def obter_ou_404(db: Session, modelo: type, ident: int):
    objeto = db.get(modelo, ident)
    if objeto is None:
        raise HTTPException(404, "Registro não encontrado.")
    return objeto
