"""Aplicação FastAPI do EQUILIBRA·IA (sistema interno — sem acesso de clientes)."""

from __future__ import annotations

from fastapi import Depends, FastAPI, Request
from fastapi.responses import PlainTextResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from starlette.exceptions import HTTPException as HTTPExceptionStarlette
from starlette.middleware.sessions import SessionMiddleware

from app.config import Config, obter_config
from app.db.session import criar_fabrica, criar_motor
from app.painel.rotas import (
    acompanhamento,
    auth,
    base_curada,
    casos,
    clientes,
    comercial,
    contratos,
    documentos,
    fila,
    financeiro,
    gestao,
    impedimentos,
    indicadores,
    normas,
    orgaos,
    producao,
    prontidao,
    radar,
    usuarios,
)
from app.painel.web import PASTA, NaoAutenticado, render, verificar_csrf


def criar_app(config: Config | None = None) -> FastAPI:
    config = config or obter_config()
    app = FastAPI(
        title="EQUILIBRA·IA",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        dependencies=[Depends(verificar_csrf)],
    )
    app.state.config = config
    app.state.motor = criar_motor(config.database_url)
    app.state.fabrica = criar_fabrica(app.state.motor)
    # Cliente de IA: criado sob demanda pela fila; os testes podem colocar um aqui
    app.state.cliente_ia = None

    app.add_middleware(
        SessionMiddleware,
        secret_key=config.chave_sessao(),
        session_cookie="equilibra_sessao",
        max_age=config.sessao_horas * 3600,
        same_site="lax",
        https_only=config.producao,
    )
    app.mount("/static", StaticFiles(directory=PASTA / "static"), name="static")

    for modulo in (
        auth, fila, clientes, contratos, orgaos, casos, documentos, producao, acompanhamento, financeiro, gestao,
        radar, comercial, indicadores, normas, base_curada, impedimentos, usuarios, prontidao,
    ):  # fmt: skip
        app.include_router(modulo.rotas)

    @app.api_route("/saude", methods=["GET", "HEAD"])
    def _saude(request: Request) -> Response:
        """Sem login e sem devolver dado algum: diz se o processo está de pé e se o banco responde.
        Serve à verificação da hospedagem e a um monitor externo, cuja consulta periódica também
        conta como uso do banco (o Supabase gratuito pausa o projeto depois de uma semana parado)."""
        try:
            with request.app.state.fabrica() as db:
                db.execute(text("SELECT 1"))
        except Exception:
            return PlainTextResponse("banco indisponível", status_code=503)
        return PlainTextResponse("ok")

    @app.exception_handler(NaoAutenticado)
    def _ir_para_login(request: Request, _exc: NaoAutenticado) -> Response:
        if request.headers.get("HX-Request"):
            return Response(status_code=401, headers={"HX-Redirect": "/login"})
        return RedirectResponse("/login", 303)

    @app.exception_handler(HTTPExceptionStarlette)
    def _pagina_de_erro(request: Request, exc: HTTPExceptionStarlette) -> Response:
        return render(request, "erro.html", status_code=exc.status_code, codigo=exc.status_code, detalhe=exc.detail)

    @app.middleware("http")
    async def _cabecalhos_de_seguranca(request: Request, chamar):
        resposta = await chamar(request)
        resposta.headers.setdefault("X-Content-Type-Options", "nosniff")
        resposta.headers.setdefault("X-Frame-Options", "DENY")
        resposta.headers.setdefault("Referrer-Policy", "same-origin")
        if not request.url.path.startswith("/static"):
            resposta.headers.setdefault("Cache-Control", "no-store")
        return resposta

    return app


app = criar_app()
