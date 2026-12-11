"""Comercial (M7.4): CRM simples — prospects do radar, funil, Raio-X e premissas."""

from __future__ import annotations

from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Config
from app.db.models import Contrato, ContratoPncp, Estimativa, Evento, Prospect, Usuario
from app.dominio.enums import Escala, EtapaFunil
from app.dominio.validadores import decimal_br
from app.entregaveis import carteira
from app.entregaveis.dossie import ErroDeEntregavel
from app.motor import prazos
from app.painel.rotas.radar import referencia_mensal
from app.painel.web import avisar, exigir_perfil, ip_de, obter_config, obter_db, obter_ou_404, render
from app.radar import pncp
from app.servicos import comercial, eventos
from app.servicos.casos import ErroDeCaso

rotas = APIRouter()
prospector = exigir_perfil(*comercial.PODE_PROSPECTAR)
E = EtapaFunil
# O que cada etapa oferece como próximo passo (a regra está em comercial.mudar_etapa)
PROXIMAS = {
    E.PROSPECTADO: (E.RAIO_X_ENVIADO, E.PROPOSTA_ENVIADA, E.FECHADO, E.PERDIDO),
    E.RAIO_X_ENVIADO: (E.PROPOSTA_ENVIADA, E.FECHADO, E.PERDIDO),
    E.PROPOSTA_ENVIADA: (E.FECHADO, E.PERDIDO),
    E.PERDIDO: (E.PROSPECTADO,),
    E.FECHADO: (),
}
ROTULOS_DE_ACAO = {
    E.RAIO_X_ENVIADO: "Registrar envio do Raio-X",
    E.PROPOSTA_ENVIADA: "Registrar envio da proposta",
    E.FECHADO: "Fechar negócio (vira cliente)",
    E.PERDIDO: "Marcar como perdido",
    E.PROSPECTADO: "Reabrir o prospect",
}


@rotas.get("/comercial")
def funil(request: Request, etapa: str = "", db: Session = Depends(obter_db), usuario: Usuario = Depends(prospector)):
    prospects = db.scalars(select(Prospect).order_by(Prospect.id.desc())).all()
    contagem = {e: sum(1 for p in prospects if p.etapa is e) for e in E}
    filtro = E(etapa) if etapa in {e.value for e in E} else None
    return render(
        request,
        "comercial/funil.html",
        prospects=[p for p in prospects if filtro is None or p.etapa is filtro],
        contagem=contagem,
        etapas=list(E),
        filtro=filtro,
        premissas_definidas=len(comercial.premissas_atuais(db)),
        premissas_total=len(comercial.PREMISSAS),
    )


# ------------------------------------------------------------------ prospect


@rotas.get("/comercial/prospects/novo")
def novo(request: Request, _: Usuario = Depends(prospector)):
    return render(request, "comercial/prospect_form.html", v={}, erro=None)


@rotas.post("/comercial/prospects/novo")
async def criar(request: Request, db: Session = Depends(obter_db), usuario: Usuario = Depends(prospector)):
    form = await request.form()
    v = {k: str(form.get(k) or "").strip() for k in ("cnpj", "razao_social", "contato", "whatsapp", "email", "observacoes")}
    try:
        prospect = comercial.criar_prospect(
            db, cnpj=v["cnpj"], razao_social=v["razao_social"], usuario=usuario, contato=v["contato"][:120] or None,
            whatsapp=v["whatsapp"][:30] or None, email=v["email"][:254] or None, observacoes=v["observacoes"][:2000] or None,
            ip=ip_de(request),
        )  # fmt: skip
    except ErroDeCaso as erro:
        db.rollback()
        return render(request, "comercial/prospect_form.html", status_code=422, v=v, erro=str(erro))
    avisar(request, "Prospect cadastrado.")
    return RedirectResponse(f"/comercial/prospects/{prospect.id}", 303)


@rotas.get("/comercial/prospects/{prospect_id}")
def detalhe(
    prospect_id: int,
    request: Request,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(prospector),
):
    prospect = obter_ou_404(db, Prospect, prospect_id)
    hoje = config.hoje()
    publicados = pncp.contratos_do_fornecedor(db, prospect.cnpj, hoje, so_vigentes=False)
    importados = set(db.scalars(select(Contrato.id_pncp).where(Contrato.id_pncp.in_({c.numero_controle for c in publicados})))) if publicados else set()
    historico = db.scalars(select(Evento).where(Evento.entidade == "prospect", Evento.entidade_id == prospect.id).order_by(Evento.id)).all()
    return render(
        request,
        "comercial/prospect.html",
        p=prospect,
        publicados=publicados,
        importados=importados,
        limites={c.id: prazos.data_limite_protocolo(c.vigencia_fim)[0] for c in publicados if c.vigencia_fim},
        proximas=[(e, ROTULOS_DE_ACAO[e]) for e in PROXIMAS[prospect.etapa]],
        historico=historico,
        E=E,
    )  # fmt: skip


@rotas.post("/comercial/prospects/{prospect_id}/contato")
async def contato(prospect_id: int, request: Request, db: Session = Depends(obter_db), usuario: Usuario = Depends(prospector)):
    prospect = obter_ou_404(db, Prospect, prospect_id)
    form = await request.form()
    try:
        comercial.atualizar_prospect(
            db, prospect, contato=str(form.get("contato") or ""), whatsapp=str(form.get("whatsapp") or ""),
            email=str(form.get("email") or ""), observacoes=str(form.get("observacoes") or ""), usuario=usuario, ip=ip_de(request),
        )  # fmt: skip
    except ErroDeCaso as erro:
        db.rollback()
        avisar(request, str(erro), "erro")
    else:
        avisar(request, "Dados do prospect atualizados.")
    return RedirectResponse(f"/comercial/prospects/{prospect.id}", 303)


@rotas.post("/comercial/prospects/{prospect_id}/etapa")
async def etapa(
    prospect_id: int,
    request: Request,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(prospector),
):
    prospect = obter_ou_404(db, Prospect, prospect_id)
    form = await request.form()
    try:
        nova = E(str(form.get("etapa") or ""))
    except ValueError:
        raise HTTPException(422, "Etapa inválida.") from None
    try:
        comercial.mudar_etapa(db, prospect, nova, usuario, config.hoje(), str(form.get("motivo") or ""), ip_de(request))
    except ErroDeCaso as erro:
        db.rollback()
        avisar(request, str(erro), "erro")
        return RedirectResponse(f"/comercial/prospects/{prospect.id}", 303)
    if nova is E.FECHADO:
        avisar(request, "Negócio fechado. O cliente está cadastrado: importe os contratos do PNCP para a carteira.")
        return RedirectResponse(f"/clientes/{prospect.cliente_id}", 303)
    avisar(request, f"Prospect em “{nova.rotulo}”.")
    return RedirectResponse(f"/comercial/prospects/{prospect.id}", 303)


# ------------------------------------------------------------------ Raio-X


def _linhas_de_postos(form) -> list[dict[str, str]]:
    return [
        {k: str(form.get(f"{k}_{i}") or "").strip() for k in ("funcao", "escala", "postos", "trab", "dias", "horas")}
        for i in range(1, comercial.MAXIMO_DE_POSTOS + 1)
    ]


def _postos_informados(linhas: list[dict[str, str]]) -> list[comercial.PostoInformado]:
    postos = []
    for n, linha in enumerate(linhas, start=1):
        if not any(linha.values()):
            continue
        try:
            postos.append(
                comercial.PostoInformado(
                    funcao=linha["funcao"][:120] or f"Grupo {n}",
                    escala=Escala(linha["escala"]),
                    postos=int(linha["postos"]),
                    trabalhadores_por_posto=decimal_br(linha["trab"]),
                    dias_cobertura=int(linha["dias"]),
                    horas_cobertura=decimal_br(linha["horas"]),
                )
            )
        except ValueError:
            raise comercial.ErroComercial(f"Grupo de postos {n}: preencha todos os campos com números válidos.") from None
    return postos


def _form_raio_x(request, db, prospect, publicado, v, linhas, erro=None, status_code=200):
    premissas = comercial.premissas_atuais(db)
    referencia, meses = referencia_mensal(publicado)
    return render(
        request, "comercial/raio_x.html", status_code=status_code, p=prospect, c=publicado, v=v, linhas=linhas, erro=erro,
        definicoes=comercial.PREMISSAS, premissas=premissas, referencia=referencia, meses=meses, escalas=list(Escala),
    )  # fmt: skip


def _prospect_e_contrato(db: Session, prospect_id: int, contrato: int) -> tuple[Prospect, ContratoPncp]:
    prospect = obter_ou_404(db, Prospect, prospect_id)
    publicado = obter_ou_404(db, ContratoPncp, contrato)
    if publicado.fornecedor_ni != prospect.cnpj:
        raise HTTPException(404, "O contrato não é deste prospect.")
    return prospect, publicado


@rotas.get("/comercial/prospects/{prospect_id}/raio-x")
def raio_x(prospect_id: int, contrato: int, request: Request, db: Session = Depends(obter_db), _: Usuario = Depends(prospector)):
    prospect, publicado = _prospect_e_contrato(db, prospect_id, contrato)
    referencia, _meses = referencia_mensal(publicado)
    v = {"valor_mensal": format(referencia, "f").replace(".", ",") if referencia is not None else ""}
    vazias = [dict.fromkeys(("funcao", "escala", "postos", "trab", "dias", "horas"), "") for _ in range(comercial.MAXIMO_DE_POSTOS)]
    return _form_raio_x(request, db, prospect, publicado, v, vazias)


@rotas.post("/comercial/prospects/{prospect_id}/raio-x")
async def raio_x_gerar(
    prospect_id: int,
    contrato: int,
    request: Request,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(prospector),
):
    prospect, publicado = _prospect_e_contrato(db, prospect_id, contrato)
    form = await request.form()
    v = {"valor_mensal": str(form.get("valor_mensal") or "").strip()}
    linhas = _linhas_de_postos(form)
    try:
        try:
            valor_mensal = decimal_br(v["valor_mensal"])
        except ValueError:
            raise comercial.ErroComercial("Informe o valor mensal do contrato.") from None
        if valor_mensal <= Decimal(0):
            raise comercial.ErroComercial("O valor mensal deve ser maior que zero.")
        estimativa = comercial.gerar_estimativa(
            db, prospect=prospect, publicado=publicado, valor_mensal=valor_mensal, postos=_postos_informados(linhas),
            usuario=usuario, hoje=config.hoje(), ip=ip_de(request),
        )  # fmt: skip
    except ErroDeCaso as erro:
        db.rollback()
        return _form_raio_x(request, db, prospect, publicado, v, linhas, str(erro), 422)
    avisar(request, f"Raio-X nº {estimativa.id:04d} gerado. Baixe o one-pager e, quando enviar ao prospect, registre o envio.")
    return RedirectResponse(f"/comercial/prospects/{prospect.id}#raio-x", 303)


@rotas.get("/comercial/estimativas/{estimativa_id}/one-pager.pdf")
def one_pager(
    estimativa_id: int,
    request: Request,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(prospector),
):
    estimativa = obter_ou_404(db, Estimativa, estimativa_id)
    try:
        pdf = carteira.gerar_one_pager(db, estimativa, config.hoje())
    except ErroDeEntregavel as erro:
        raise HTTPException(409, str(erro)) from erro
    eventos.registrar(db, "RAIO_X_BAIXADO", usuario=usuario, entidade="estimativa", entidade_id=estimativa.id, ip=ip_de(request))
    db.commit()
    nome = carteira.nome_do_one_pager(estimativa)
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{nome}"'})


# ------------------------------------------------------------------ premissas


def _tela_premissas(request, db, usuario, v=None, erro=None, chave_com_erro=None, status_code=200):
    return render(
        request, "comercial/premissas.html", status_code=status_code, definicoes=comercial.PREMISSAS,
        premissas=comercial.premissas_atuais(db), pode_definir=usuario.perfil in comercial.PODE_DEFINIR_PREMISSAS,
        v=v or {}, erro=erro, chave_com_erro=chave_com_erro,
    )  # fmt: skip


@rotas.get("/comercial/premissas")
def premissas(request: Request, db: Session = Depends(obter_db), usuario: Usuario = Depends(prospector)):
    return _tela_premissas(request, db, usuario)


@rotas.post("/comercial/premissas/{chave}")
async def salvar_premissa(
    chave: str,
    request: Request,
    db: Session = Depends(obter_db),
    usuario: Usuario = Depends(exigir_perfil(*comercial.PODE_DEFINIR_PREMISSAS)),
):
    definicao = comercial.DEFINICOES.get(chave)
    if definicao is None:
        raise HTTPException(404, "Premissa desconhecida.")
    form = await request.form()
    v = {k: str(form.get(k) or "").strip() for k in ("minimo", "provavel", "maximo", "justificativa")}
    if definicao.ordem == "unico":
        v["minimo"] = v["maximo"] = v["provavel"]
    try:
        try:
            minimo, provavel, maximo = (decimal_br(v[k]) for k in ("minimo", "provavel", "maximo"))
        except ValueError:
            raise comercial.ErroComercial(f"{definicao.rotulo}: preencha os valores com números.") from None
        comercial.salvar_premissa(
            db, chave, minimo=minimo, provavel=provavel, maximo=maximo, justificativa=v["justificativa"], usuario=usuario, ip=ip_de(request)
        )
    except ErroDeCaso as erro:
        db.rollback()
        return _tela_premissas(request, db, usuario, v, str(erro), chave, 422)
    avisar(request, f"Premissa “{definicao.rotulo}” definida. Vale para os próximos Raios-X; os já gerados não mudam.")
    return RedirectResponse("/comercial/premissas", 303)
