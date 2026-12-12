from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.db.models import Usuario
from app.painel.web import avisar, ip_de, obter_db, render, token_csrf, usuario_atual
from app.servicos import eventos
from app.servicos.auth import SENHA_MINIMA, ErroDeSenha, autenticar, trocar_senha

rotas = APIRouter()


@rotas.get("/login")
def tela_login(request: Request):
    if request.session.get("uid"):
        return RedirectResponse("/", 303)
    return render(request, "login.html")


@rotas.post("/login")
async def entrar(request: Request, db: Session = Depends(obter_db)):
    form = await request.form()
    email, senha = str(form.get("email", "")), str(form.get("senha", ""))
    usuario = autenticar(db, email, senha)
    if usuario is None:
        eventos.registrar(db, "LOGIN_FALHOU", detalhes={"email": email[:254]}, ip=ip_de(request))
        db.commit()
        return render(request, "login.html", status_code=401, erro="E-mail ou senha incorretos.", email=email)
    request.session.clear()  # sessão nova a cada login
    request.session["uid"] = usuario.id
    token_csrf(request)
    eventos.registrar(db, "LOGIN", usuario=usuario, ip=ip_de(request))
    db.commit()
    return RedirectResponse("/", 303)


@rotas.post("/logout")
def sair(request: Request, db: Session = Depends(obter_db), usuario=Depends(usuario_atual)):
    eventos.registrar(db, "LOGOUT", usuario=usuario, ip=ip_de(request))
    db.commit()
    request.session.clear()
    return RedirectResponse("/login", 303)


@rotas.get("/minha-senha")
def tela_minha_senha(request: Request, _: Usuario = Depends(usuario_atual)):
    return render(request, "minha_senha.html", minimo=SENHA_MINIMA)


@rotas.post("/minha-senha")
async def trocar_minha_senha(request: Request, db: Session = Depends(obter_db), usuario: Usuario = Depends(usuario_atual)):
    form = await request.form()
    try:
        trocar_senha(
            db, usuario, str(form.get("atual", "")), str(form.get("nova", "")), str(form.get("confirmacao", "")), ip=ip_de(request)
        )
    except ErroDeSenha as erro:
        eventos.registrar(db, "SENHA_TROCA_RECUSADA", usuario=usuario, entidade="usuario", entidade_id=usuario.id, ip=ip_de(request))
        db.commit()
        return render(request, "minha_senha.html", status_code=422, erro=str(erro), minimo=SENHA_MINIMA)
    db.commit()
    avisar(request, "Senha trocada.")
    return RedirectResponse("/", 303)
