"""Base curada (M8): índices de reajuste, convenções coletivas, alíquotas tributárias e
parâmetros de jornada, com "fonte" e "conferido em".

Como nas normas, o sistema não traz dado pronto: uma pessoa cadastra com a fonte e outra
conferência o libera. A Gestão Contínua só reage a índice e a CCT conferidos; os cálculos do
6x1 e do tributário só usam jornada, parâmetro e alíquota conferidos.
"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from starlette.datastructures import UploadFile

from app.base_curada import importacao
from app.base_curada import indices as servico
from app.base_curada import parametros as servico_parametros
from app.config import Config
from app.db.models import AliquotaTributaria, Cct, FaixaJornada, Indice, ParametroLegal, Usuario
from app.dominio.enums import NomeIndice, Tributo
from app.dominio.enums import ParametroLegal as ChaveParametro
from app.dominio.validadores import decimal_br
from app.painel.web import (
    PODE_OPERAR_DOCUMENTOS,
    avisar,
    exigir_perfil,
    ip_de,
    obter_config,
    obter_db,
    obter_ou_404,
    render,
    usuario_atual,
)
from app.servicos.casos import ErroDeCaso

rotas = APIRouter()
curador = exigir_perfil(*PODE_OPERAR_DOCUMENTOS)


def _data(texto: str) -> date | None:
    try:
        return date.fromisoformat(texto.strip()) if texto.strip() else None
    except ValueError:
        return None


# ------------------------------------------------------------------ índices


def _tela_indices(request, db, usuario, v=None, erro=None, editando=None, status_code=200):
    return render(
        request, "base_curada/indices.html", status_code=status_code,
        indices=db.scalars(select(Indice).order_by(Indice.competencia.desc(), Indice.nome)).all(),
        nomes=list(NomeIndice), pode_curar=usuario.perfil in PODE_OPERAR_DOCUMENTOS, v=v or {}, erro=erro, editando=editando,
        nomes_do_ibge=list(importacao.SERIES_DO_IBGE), meses_maximo=importacao.MESES_MAXIMO,
    )  # fmt: skip


@rotas.get("/indices")
def indices(request: Request, editar: int | None = None, db: Session = Depends(obter_db), usuario: Usuario = Depends(usuario_atual)):
    editando = db.get(Indice, editar) if editar and usuario.perfil in PODE_OPERAR_DOCUMENTOS else None
    v = {}
    if editando is not None:
        v = {
            "nome": editando.nome.value, "competencia": f"{editando.competencia:%Y-%m}",
            "numero": format(editando.valor_numero_indice.normalize(), "f").replace(".", ","), "fonte": editando.fonte,
        }  # fmt: skip
    return _tela_indices(request, db, usuario, v, editando=editando)


@rotas.post("/indices")
async def salvar_indice(request: Request, db: Session = Depends(obter_db), usuario: Usuario = Depends(curador)):
    form = await request.form()
    v = {k: str(form.get(k) or "").strip() for k in ("id", "nome", "competencia", "numero", "fonte")}
    indice = db.get(Indice, int(v["id"])) if v["id"].isdigit() else None
    try:
        try:
            nome = NomeIndice(v["nome"])
        except ValueError:
            raise servico.ErroDeBaseCurada("Escolha o índice.") from None
        try:
            numero = decimal_br(v["numero"]) if v["numero"] else None
        except ValueError:
            raise servico.ErroDeBaseCurada("Número-índice inválido.") from None
        servico.salvar_indice(
            db, indice, nome=nome, competencia=_data(f"{v['competencia']}-01") if v["competencia"] else None, numero=numero,
            fonte=v["fonte"], usuario=usuario, ip=ip_de(request),
        )  # fmt: skip
    except ErroDeCaso as erro:
        db.rollback()
        return _tela_indices(request, db, usuario, v, str(erro), indice, 422)
    avisar(request, "Índice salvo. Ele só é usado depois de conferido na fonte.")
    return RedirectResponse("/indices", 303)


@rotas.post("/indices/{indice_id}/conferir")
def conferir_indice(
    indice_id: int, request: Request, db: Session = Depends(obter_db), config: Config = Depends(obter_config), usuario: Usuario = Depends(curador)
):
    indice = obter_ou_404(db, Indice, indice_id)
    servico.conferir_indice(db, indice, usuario, config.hoje(), ip_de(request))
    avisar(request, f"{indice.nome.value} de {indice.competencia:%m/%Y} conferido por {usuario.nome}.")
    return RedirectResponse("/indices", 303)


def _avisar_importacao(request: Request, origem: str, resultado: importacao.Resultado) -> None:
    avisar(request, f"{origem}: {resultado.resumo()} Nenhum número é usado antes de ser conferido na fonte.")
    if resultado.divergentes:
        avisar(request, "Valor diferente do cadastrado — confira na fonte e corrija à mão: " + importacao.texto_das_divergencias(resultado), "erro")


@rotas.post("/indices/importar-ibge")
async def importar_do_ibge(
    request: Request, db: Session = Depends(obter_db), config: Config = Depends(obter_config), usuario: Usuario = Depends(curador)
):
    form = await request.form()
    v = {"ibge_nome": str(form.get("ibge_nome") or ""), "ibge_meses": str(form.get("ibge_meses") or "").strip()}
    try:
        try:
            nome = NomeIndice(v["ibge_nome"])
        except ValueError:
            raise servico.ErroDeBaseCurada("Escolha o índice a importar do IBGE.") from None
        if not v["ibge_meses"].isdigit():
            raise servico.ErroDeBaseCurada("Informe quantos meses importar.")
        transporte = getattr(request.app.state, "transporte_ibge", None)  # os testes colocam um transporte falso aqui
        pontos = importacao.buscar_no_ibge(nome, int(v["ibge_meses"]), config.hoje(), transporte)
        resultado = importacao.importar(db, pontos, usuario, ip_de(request))
    except ErroDeCaso as erro:
        db.rollback()
        return _tela_indices(request, db, usuario, v, str(erro), None, 422)
    _avisar_importacao(request, f"{nome.value} do IBGE", resultado)
    return RedirectResponse("/indices", 303)


@rotas.post("/indices/importar-csv")
async def importar_de_csv(request: Request, db: Session = Depends(obter_db), usuario: Usuario = Depends(curador)):
    form = await request.form()
    arquivo = form.get("arquivo")
    try:
        if not isinstance(arquivo, UploadFile) or not arquivo.filename:
            raise servico.ErroDeBaseCurada("Escolha o arquivo CSV.")
        conteudo = await arquivo.read(importacao.CSV_MAXIMO_BYTES + 1)
        resultado = importacao.importar(db, importacao.ler_csv(conteudo), usuario, ip_de(request))
    except ErroDeCaso as erro:
        db.rollback()
        return _tela_indices(request, db, usuario, {}, str(erro), None, 422)
    _avisar_importacao(request, "Arquivo CSV", resultado)
    return RedirectResponse("/indices", 303)


@rotas.post("/indices/conferir-selecionados")
async def conferir_selecionados(
    request: Request, db: Session = Depends(obter_db), config: Config = Depends(obter_config), usuario: Usuario = Depends(curador)
):
    form = await request.form()
    ids = [int(i) for i in form.getlist("ids") if str(i).isdigit()]
    pendentes = db.scalars(select(Indice).where(Indice.id.in_(ids), Indice.conferido_em.is_(None))).all() if ids else []
    if not pendentes:
        avisar(request, "Marque na tabela os índices que você conferiu na fonte.", "erro")
        return RedirectResponse("/indices", 303)
    for indice in pendentes:
        servico.conferir_indice(db, indice, usuario, config.hoje(), ip_de(request))
    avisar(request, f"{len(pendentes)} índice(s) conferido(s) por {usuario.nome}.")
    return RedirectResponse("/indices", 303)


# ------------------------------------------------------------------ convenções coletivas

_CAMPOS_DE_DATA = ("data_base", "vigencia_inicio", "vigencia_fim")


def _form_cct(request, cct, v, erro=None, status_code=200):
    return render(request, "base_curada/cct_form.html", status_code=status_code, cct=cct, v=v, erro=erro, ufs=servico.UFS)


@rotas.get("/ccts")
def ccts(request: Request, db: Session = Depends(obter_db), usuario: Usuario = Depends(usuario_atual)):
    return render(
        request, "base_curada/ccts.html",
        ccts=db.scalars(select(Cct).order_by(Cct.data_base.desc(), Cct.sindicato_laboral)).all(),
        pode_curar=usuario.perfil in PODE_OPERAR_DOCUMENTOS,
    )  # fmt: skip


@rotas.get("/ccts/nova")
def nova_cct(request: Request, _: Usuario = Depends(curador)):
    return _form_cct(request, None, {})


@rotas.get("/ccts/{cct_id}/editar")
def editar_cct(cct_id: int, request: Request, db: Session = Depends(obter_db), _: Usuario = Depends(curador)):
    cct = obter_ou_404(db, Cct, cct_id)
    v = {c: (getattr(cct, c).isoformat() if c in _CAMPOS_DE_DATA else (getattr(cct, c) or "")) for c in servico.CAMPOS_CCT}
    return _form_cct(request, cct, v)


async def _salvar_cct(request: Request, db: Session, usuario: Usuario, cct: Cct | None):
    form = await request.form()
    v = {c: str(form.get(c) or "").strip() for c in servico.CAMPOS_CCT}
    dados = {**v, **{c: _data(v[c]) for c in _CAMPOS_DE_DATA}}
    try:
        servico.salvar_cct(db, cct, dados, usuario, ip_de(request))
    except ErroDeCaso as erro:
        db.rollback()
        return _form_cct(request, cct, v, str(erro), 422)
    avisar(request, "Convenção coletiva salva. A Gestão Contínua só reage a ela depois da conferência na fonte.")
    return RedirectResponse("/ccts", 303)


@rotas.post("/ccts/nova")
async def criar_cct(request: Request, db: Session = Depends(obter_db), usuario: Usuario = Depends(curador)):
    return await _salvar_cct(request, db, usuario, None)


@rotas.post("/ccts/{cct_id}/editar")
async def alterar_cct(cct_id: int, request: Request, db: Session = Depends(obter_db), usuario: Usuario = Depends(curador)):
    return await _salvar_cct(request, db, usuario, obter_ou_404(db, Cct, cct_id))


@rotas.post("/ccts/{cct_id}/conferir")
def conferir_cct(
    cct_id: int, request: Request, db: Session = Depends(obter_db), config: Config = Depends(obter_config), usuario: Usuario = Depends(curador)
):
    cct = obter_ou_404(db, Cct, cct_id)
    servico.conferir_cct(db, cct, usuario, config.hoje(), ip_de(request))
    avisar(request, f"Convenção de {cct.sindicato_laboral} (data-base {cct.data_base:%d/%m/%Y}) conferida por {usuario.nome}.")
    return RedirectResponse("/ccts", 303)


# ------------------------------------------------------------------ alíquotas tributárias


def _decimal(texto: str, nome: str):
    try:
        return decimal_br(texto) if texto else None
    except ValueError:
        raise servico.ErroDeBaseCurada(f"{nome}: número inválido.") from None


def _tela_aliquotas(request, db, usuario, v=None, erro=None, editando=None, status_code=200):
    aliquotas = db.scalars(
        select(AliquotaTributaria).order_by(AliquotaTributaria.ano.desc(), AliquotaTributaria.tributo, AliquotaTributaria.municipio)
    ).all()
    return render(
        request, "base_curada/aliquotas.html", status_code=status_code, aliquotas=aliquotas, tributos=[(t.value, t.value) for t in Tributo],
        pode_curar=usuario.perfil in PODE_OPERAR_DOCUMENTOS, v=v or {}, erro=erro, editando=editando,
    )  # fmt: skip


@rotas.get("/aliquotas")
def aliquotas(request: Request, editar: int | None = None, db: Session = Depends(obter_db), usuario: Usuario = Depends(usuario_atual)):
    editando = db.get(AliquotaTributaria, editar) if editar and usuario.perfil in PODE_OPERAR_DOCUMENTOS else None
    v = {}
    if editando is not None:
        v = {
            "tributo": editando.tributo.value, "ano": str(editando.ano), "municipio": editando.municipio or "",
            "aliquota": format(editando.aliquota.normalize(), "f").replace(".", ","), "observacao": editando.observacao or "",
            "fonte": editando.fonte,
        }  # fmt: skip
    return _tela_aliquotas(request, db, usuario, v, editando=editando)


@rotas.post("/aliquotas")
async def salvar_aliquota(request: Request, db: Session = Depends(obter_db), usuario: Usuario = Depends(curador)):
    form = await request.form()
    v = {k: str(form.get(k) or "").strip() for k in ("id", "tributo", "ano", "municipio", "aliquota", "observacao", "fonte")}
    aliquota = db.get(AliquotaTributaria, int(v["id"])) if v["id"].isdigit() else None
    try:
        try:
            tributo = Tributo(v["tributo"])
        except ValueError:
            raise servico.ErroDeBaseCurada("Escolha o tributo.") from None
        servico_parametros.salvar_aliquota(
            db, aliquota, tributo=tributo, ano=int(v["ano"]) if v["ano"].isdigit() else None, valor=_decimal(v["aliquota"], "Alíquota"),
            municipio=v["municipio"], observacao=v["observacao"], fonte=v["fonte"], usuario=usuario, ip=ip_de(request),
        )  # fmt: skip
    except ErroDeCaso as erro:
        db.rollback()
        return _tela_aliquotas(request, db, usuario, v, str(erro), aliquota, 422)
    avisar(request, "Alíquota salva. Ela só entra em cálculo depois de conferida na fonte.")
    return RedirectResponse("/aliquotas", 303)


@rotas.post("/aliquotas/{aliquota_id}/conferir")
def conferir_aliquota(
    aliquota_id: int, request: Request, db: Session = Depends(obter_db), config: Config = Depends(obter_config), usuario: Usuario = Depends(curador)
):
    aliquota = obter_ou_404(db, AliquotaTributaria, aliquota_id)
    servico_parametros.conferir_aliquota(db, aliquota, usuario, config.hoje(), ip_de(request))
    avisar(request, f"Alíquota de {servico_parametros.rotulo_da_aliquota(aliquota)} conferida por {usuario.nome}.")
    return RedirectResponse("/aliquotas", 303)


# ------------------------------------------------------------------ jornada de trabalho


def _numero_tela(valor) -> str:
    return format(valor.normalize(), "f").replace(".", ",") if valor is not None else ""


def _tela_jornada(request, db, usuario, v=None, erro=None, editando=None, erro_parametro=None, vp=None, status_code=200):
    salvos = servico_parametros.parametros(db)
    valores = {}
    for chave in ChaveParametro:
        p = salvos.get(chave)
        valores[f"valor_{chave.value}"] = "" if p is None else (p.valor_data.isoformat() if chave.e_data else _numero_tela(p.valor_numero))
        valores[f"fonte_{chave.value}"] = p.fonte if p else ""
    valores.update(vp or {})
    return render(
        request, "base_curada/jornada.html", status_code=status_code, faixas=servico_parametros.faixas(db), parametros=salvos,
        chaves=list(ChaveParametro), pode_curar=usuario.perfil in PODE_OPERAR_DOCUMENTOS, v=v or {}, erro=erro, editando=editando,
        vp=valores, erro_parametro=erro_parametro,
    )  # fmt: skip


@rotas.get("/jornada")
def jornada(request: Request, editar: int | None = None, db: Session = Depends(obter_db), usuario: Usuario = Depends(usuario_atual)):
    editando = db.get(FaixaJornada, editar) if editar and usuario.perfil in PODE_OPERAR_DOCUMENTOS else None
    v = {}
    if editando is not None:
        v = {
            "vigente_desde": editando.vigente_desde.isoformat(), "jornada": _numero_tela(editando.jornada_maxima_semanal),
            "dias": _numero_tela(editando.dias_trabalho_semana), "fonte": editando.fonte,
        }  # fmt: skip
    return _tela_jornada(request, db, usuario, v, editando=editando)


@rotas.post("/jornada/faixas")
async def salvar_faixa(request: Request, db: Session = Depends(obter_db), usuario: Usuario = Depends(curador)):
    form = await request.form()
    v = {k: str(form.get(k) or "").strip() for k in ("id", "vigente_desde", "jornada", "dias", "fonte")}
    faixa = db.get(FaixaJornada, int(v["id"])) if v["id"].isdigit() else None
    try:
        servico_parametros.salvar_faixa(
            db, faixa, vigente_desde=_data(v["vigente_desde"]), jornada=_decimal(v["jornada"], "Jornada máxima semanal"),
            dias=_decimal(v["dias"], "Dias de trabalho por semana"), fonte=v["fonte"], usuario=usuario, ip=ip_de(request),
        )  # fmt: skip
    except ErroDeCaso as erro:
        db.rollback()
        return _tela_jornada(request, db, usuario, v, str(erro), faixa, status_code=422)
    avisar(request, "Faixa de jornada salva. Ela só entra em cálculo depois de conferida na fonte.")
    return RedirectResponse("/jornada", 303)


@rotas.post("/jornada/faixas/{faixa_id}/conferir")
def conferir_faixa(
    faixa_id: int, request: Request, db: Session = Depends(obter_db), config: Config = Depends(obter_config), usuario: Usuario = Depends(curador)
):
    faixa = obter_ou_404(db, FaixaJornada, faixa_id)
    servico_parametros.conferir_faixa(db, faixa, usuario, config.hoje(), ip_de(request))
    avisar(request, f"Jornada vigente desde {faixa.vigente_desde:%d/%m/%Y} conferida por {usuario.nome}.")
    return RedirectResponse("/jornada", 303)


@rotas.post("/jornada/parametros/{chave}")
async def salvar_parametro(chave: str, request: Request, db: Session = Depends(obter_db), usuario: Usuario = Depends(curador)):
    try:
        qual = ChaveParametro(chave)
    except ValueError:
        raise HTTPException(404) from None
    form = await request.form()
    valor, fonte = str(form.get("valor") or "").strip(), str(form.get("fonte") or "").strip()
    try:
        servico_parametros.salvar_parametro(
            db, chave=qual, numero=None if qual.e_data else _decimal(valor, qual.rotulo), data=_data(valor) if qual.e_data else None,
            fonte=fonte, usuario=usuario, ip=ip_de(request),
        )  # fmt: skip
    except ErroDeCaso as erro:
        db.rollback()
        vp = {f"valor_{qual.value}": valor, f"fonte_{qual.value}": fonte}
        return _tela_jornada(request, db, usuario, erro_parametro=(qual, str(erro)), vp=vp, status_code=422)
    avisar(request, "Parâmetro salvo. Ele só entra em cálculo depois de conferido na fonte.")
    return RedirectResponse("/jornada#parametros", 303)


@rotas.post("/jornada/parametros/{parametro_id}/conferir")
def conferir_parametro(
    parametro_id: int, request: Request, db: Session = Depends(obter_db), config: Config = Depends(obter_config), usuario: Usuario = Depends(curador)
):
    parametro = obter_ou_404(db, ParametroLegal, parametro_id)
    servico_parametros.conferir_parametro(db, parametro, usuario, config.hoje(), ip_de(request))
    avisar(request, f"“{parametro.chave.rotulo}” conferido por {usuario.nome}.")
    return RedirectResponse("/jornada#parametros", 303)
