"""Cadastro da equipe (somente admin)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Usuario
from app.dominio.enums import Perfil
from app.painel.formularios import UsuarioForm, validar
from app.painel.web import SO_ADMIN, avisar, exigir_perfil, ip_de, obter_db, obter_ou_404, render
from app.servicos import eventos
from app.servicos.auth import SENHA_MINIMA, gerar_hash

rotas = APIRouter()


def _lista(request: Request, db: Session, valores, erros, status_code=200):
    return render(
        request,
        "usuarios/lista.html",
        status_code=status_code,
        usuarios=db.scalars(select(Usuario).order_by(Usuario.nome)).all(),
        perfis=list(Perfil),
        v=valores,
        erros=erros,
    )


@rotas.get("/usuarios")
def listar(request: Request, db: Session = Depends(obter_db), _: Usuario = Depends(exigir_perfil(*SO_ADMIN))):
    return _lista(request, db, {}, {})


@rotas.post("/usuarios")
async def criar(request: Request, db: Session = Depends(obter_db), admin: Usuario = Depends(exigir_perfil(*SO_ADMIN))):
    dados = await request.form()
    form, erros = validar(UsuarioForm, dados)
    if form and db.scalar(select(Usuario.id).where(Usuario.email == form.email)):
        erros["email"] = "Já existe um usuário com este e-mail."
    if erros or not form:
        valores = {k: v for k, v in dados.items() if k != "senha"}
        return _lista(request, db, valores, erros, 422)
    novo = Usuario(
        nome=form.nome,
        email=form.email,
        perfil=form.perfil,
        registro_profissional=form.registro_profissional,
        whatsapp=form.whatsapp,
        senha_hash=gerar_hash(form.senha),
    )
    db.add(novo)
    db.flush()
    eventos.registrar(
        db,
        "USUARIO_CRIADO",
        usuario=admin,
        entidade="usuario",
        entidade_id=novo.id,
        detalhes={"perfil": novo.perfil.value},
        ip=ip_de(request),
    )
    db.commit()
    avisar(request, f"Usuário {novo.nome} criado.")
    return RedirectResponse("/usuarios", 303)


@rotas.post("/usuarios/{usuario_id}/alternar")
def alternar(
    usuario_id: int,
    request: Request,
    db: Session = Depends(obter_db),
    admin: Usuario = Depends(exigir_perfil(*SO_ADMIN)),
):
    alvo = obter_ou_404(db, Usuario, usuario_id)
    if alvo.id == admin.id:
        avisar(request, "Você não pode desativar o próprio usuário.", "erro")
        return RedirectResponse("/usuarios", 303)
    alvo.ativo = not alvo.ativo
    eventos.registrar(
        db,
        "USUARIO_ATIVADO" if alvo.ativo else "USUARIO_DESATIVADO",
        usuario=admin,
        entidade="usuario",
        entidade_id=alvo.id,
        ip=ip_de(request),
    )
    db.commit()
    avisar(request, f"Usuário {alvo.nome} {'ativado' if alvo.ativo else 'desativado'}.")
    return RedirectResponse("/usuarios", 303)


@rotas.post("/usuarios/{usuario_id}/whatsapp")
async def whatsapp(
    usuario_id: int,
    request: Request,
    db: Session = Depends(obter_db),
    admin: Usuario = Depends(exigir_perfil(*SO_ADMIN)),
):
    """Número para os alertas da Gestão Contínua (só é usado se o provedor estiver configurado)."""
    alvo = obter_ou_404(db, Usuario, usuario_id)
    numero = " ".join(str((await request.form()).get("whatsapp") or "").split())[:30]
    alvo.whatsapp = numero or None
    eventos.registrar(db, "USUARIO_WHATSAPP_ALTERADO", usuario=admin, entidade="usuario", entidade_id=alvo.id, ip=ip_de(request))
    db.commit()
    avisar(request, f"WhatsApp de {alvo.nome} {'atualizado' if numero else 'removido'}.")
    return RedirectResponse("/usuarios", 303)


@rotas.post("/usuarios/{usuario_id}/senha")
async def redefinir_senha(
    usuario_id: int,
    request: Request,
    db: Session = Depends(obter_db),
    admin: Usuario = Depends(exigir_perfil(*SO_ADMIN)),
):
    """O admin define uma senha nova para quem esqueceu a sua (a própria se troca em "Minha senha")."""
    alvo = obter_ou_404(db, Usuario, usuario_id)
    senha = str((await request.form()).get("senha") or "")
    if alvo.id == admin.id:
        avisar(request, "A própria senha se troca em Minha senha, informando a atual.", "erro")
    elif not SENHA_MINIMA <= len(senha) <= 200:
        avisar(request, f"A nova senha precisa de {SENHA_MINIMA} a 200 caracteres. Nada foi alterado.", "erro")
    else:
        alvo.senha_hash = gerar_hash(senha)
        eventos.registrar(
            db, "SENHA_REDEFINIDA", usuario=admin, entidade="usuario", entidade_id=alvo.id, detalhes={"via": "painel"}, ip=ip_de(request)
        )
        db.commit()
        avisar(request, f"Senha de {alvo.nome} redefinida. Passe a nova senha a essa pessoa e peça que a troque em Minha senha.")
    return RedirectResponse("/usuarios", 303)
