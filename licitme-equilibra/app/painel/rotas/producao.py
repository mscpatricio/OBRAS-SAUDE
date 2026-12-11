"""Produção do dossiê na tela: cálculo, textos, auditoria, revisão humana e entrega (Fase 4)."""

from __future__ import annotations

from urllib.parse import quote

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Config
from app.db.models import Aprovacao, Caso, Entrega, Usuario
from app.dominio.enums import Escala, NomeIndice, Perfil, StatusCaso, TipoAuditoria, TipoTexto
from app.entregaveis import pacote
from app.entregaveis.pdf import ROTULOS_MOTIVO, markdown_para_html
from app.entregaveis.xlsx import ROTULOS_CLASSIFICACAO
from app.ingestao.fila import ErroDeFila, enfileirar_producao
from app.motor.incidencia import FIXO, FIXO_MAIS_PERCENTUAL, PERCENTUAL
from app.painel.web import (
    PODE_OPERAR_DOCUMENTOS,
    avisar,
    exigir_perfil,
    ip_de,
    obter_config,
    obter_db,
    obter_ou_404,
    render,
)
from app.redator import marcadores as mk
from app.redator import redator
from app.servicos import calculo as servico_calculo
from app.servicos import producao as servico
from app.servicos.calculo_reajuste import texto_da_conferencia
from app.servicos.calculo_tributario import ROTULOS_NATUREZA
from app.servicos.casos import ErroDeCaso, impedimentos_do_caso
from app.servicos.cofre import Cofre, ErroDeCofre

rotas = APIRouter()
operador = exigir_perfil(*PODE_OPERAR_DOCUMENTOS)
S = StatusCaso
ETAPAS_DO_DOSSIE = (S.REDIGINDO, S.AUDITANDO, S.REVISAO_HUMANA)
ROTULOS_DE_ARQUIVO = {
    pacote.NOME_DOSSIE: "Dossiê para protocolo (PDF)",
    pacote.NOME_PLANILHA: "Planilha de custos (XLSX)",
    pacote.NOME_REQUERIMENTO: "Requerimento (DOCX)",
    pacote.NOME_RESUMO: "Resumo para a diretoria (PDF)",
    pacote.NOME_APOSTILAMENTO: "Minuta do termo de apostilamento (DOCX)",
}


def _ia_simulada(config: Config) -> bool:
    try:
        return config.ia_simulada()
    except RuntimeError:
        return False


def _para(caso: Caso, ancora: str = "") -> RedirectResponse:
    return RedirectResponse(f"/casos/{caso.id}/dossie{ancora}", 303)


def _agendar(request: Request, db: Session, caso: Caso, tarefa: str, tarefas: BackgroundTasks, *argumentos) -> None:
    try:
        enfileirar_producao(request.app.state, tarefa, caso.id, tarefas, *argumentos)
    except ErroDeFila as erro:
        servico.cancelar_tarefa(db, caso, f"{erro} Tente de novo quando ela voltar.")
        avisar(request, str(erro), "erro")


# ------------------------------------------------------------------ cálculo


TELAS_DE_CALCULO = {
    "repactuacao": "producao/calculo.html",
    "dimensionamento_6x1": "producao/calculo_6x1.html",
    "tributario": "producao/calculo_tributario.html",
    "reajuste": "producao/calculo_reajuste.html",
}


def _reaproveitar(parametros: dict, anteriores: dict) -> None:
    """Põe sobre a proposta da tela o que o analista já tinha informado no último cálculo.
    Nas listas por rubrica ou por posto, só o que ainda existe nos documentos."""
    for chave, valor in anteriores.items():
        atual = parametros.get(chave)
        if isinstance(atual, dict) and isinstance(valor, dict):
            for item, informado in valor.items():
                if item not in atual:
                    continue
                if isinstance(atual[item], dict) and isinstance(informado, dict):
                    atual[item].update(informado)
                else:
                    atual[item] = informado
        else:
            parametros[chave] = valor


def _contexto_do_modulo(nome: str) -> dict:
    """O que a tela de cada produto usa além da leitura dos documentos: rótulos e opções."""
    if nome == "dimensionamento_6x1":
        return {
            "escalas": [(e.value, e.rotulo) for e in Escala],
            "motivos": {str(k.value): v for k, v in ROTULOS_MOTIVO.items()},
            "cenarios": {str(k.value): v for k, v in mk.ROTULOS_CENARIO.items()},
            "escolhas": {str(k.value): v for k, v in mk.ROTULOS_ESCOLHA.items()},
        }
    if nome == "tributario":
        return {"naturezas": [(n.value, rotulo) for n, rotulo in ROTULOS_NATUREZA.items()]}
    if nome == "reajuste":
        return {"nomes_de_indice": [n.value for n in NomeIndice], "texto_da_conferencia": texto_da_conferencia}
    return {
        "formas": ((FIXO, "Valor fixo"), (PERCENTUAL, "Percentual sobre a base"), (FIXO_MAIS_PERCENTUAL, "Fixo + percentual")),
        "rotulos_forma": servico_calculo.ROTULOS_FORMA,
        "situacoes": {str(c.value): rotulo for c, rotulo in ROTULOS_CLASSIFICACAO.items()},
    }


def _tela_do_calculo(request, db, config, caso, parametros=None, erro=None, status_code=200):
    hoje = config.hoje()
    leitura = falta = None
    nome = "repactuacao"  # produto sem módulo: a tela só diz o que falta
    try:
        nome = servico_calculo.modulo_do_produto(caso.produto).nome
        leitura = servico_calculo.ler_documentos(caso)
    except ErroDeCaso as problema:
        falta = str(problema)
    calculo = servico_calculo.ultimo_calculo(db, caso)
    if parametros is None and leitura is not None:
        parametros = servico_calculo.parametros_propostos(leitura)
        if calculo is not None:  # reaproveita o que o analista já informou
            _reaproveitar(parametros, calculo.entrada_json.get("parametros") or {})
    return render(
        request,
        TELAS_DE_CALCULO[nome],
        status_code=status_code,
        caso=caso,
        suspensao=impedimentos_do_caso(db, caso, hoje),
        leitura=leitura,
        falta=falta,
        p=parametros,
        erro=erro,
        calculo=calculo,
        pendencias=servico_calculo.pendencias_do_calculo(calculo, leitura) if calculo else [],
        editavel=caso.status is S.CALCULANDO,
        **_contexto_do_modulo(nome),
    )


@rotas.get("/casos/{caso_id}/calculo")
def calculo(
    caso_id: int,
    request: Request,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    _usuario: Usuario = Depends(operador),
):
    return _tela_do_calculo(request, db, config, obter_ou_404(db, Caso, caso_id))


@rotas.post("/casos/{caso_id}/calculo")
async def calcular(
    caso_id: int,
    request: Request,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(operador),
):
    caso = obter_ou_404(db, Caso, caso_id)
    form = await request.form()
    parametros = None
    try:
        parametros = servico_calculo.parametros_do_formulario(servico_calculo.ler_documentos(caso), form)
        servico_calculo.calcular(db, caso, parametros, usuario, config.hoje(), ip_de(request))
    except ErroDeCaso as erro:
        db.rollback()
        return _tela_do_calculo(request, db, config, caso, parametros, str(erro), 422)
    avisar(request, "Cálculo feito pelo motor. Confira o resultado antes de concluir.")
    return RedirectResponse(f"/casos/{caso.id}/calculo#resultado", 303)


@rotas.post("/casos/{caso_id}/calculo/concluir")
def concluir_calculo(
    caso_id: int,
    request: Request,
    tarefas: BackgroundTasks,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(operador),
):
    caso = obter_ou_404(db, Caso, caso_id)
    hoje = config.hoje()
    try:
        servico_calculo.concluir_calculo(db, caso, usuario, hoje, ip_de(request))
    except ErroDeCaso as erro:
        db.rollback()
        avisar(request, str(erro), "erro")
        return RedirectResponse(f"/casos/{caso.id}/calculo#resultado", 303)
    # Primeira passagem pela redação: a IA já escreve os três textos. Texto existente é mantido —
    # os marcadores acompanham o cálculo novo sozinhos.
    if not servico.textos_atuais(db, caso):
        try:
            servico.iniciar_redacao(db, caso, usuario, hoje, ip_de(request))
            _agendar(request, db, caso, servico.TAREFA_REDACAO, tarefas, None)
        except ErroDeCaso as erro:
            db.rollback()
            avisar(request, f"Cálculo concluído, mas a redação não começou: {erro}", "erro")
            return _para(caso)
    avisar(request, "Cálculo concluído. O caso está na etapa de redação.")
    return _para(caso)


# ------------------------------------------------------------------ a tela do dossiê


def _contexto_do_dossie(db: Session, caso: Caso, usuario: Usuario, config: Config) -> dict:
    hoje = config.hoje()
    base = erro_da_base = None
    try:
        base = servico.base_do_caso(db, caso, hoje)
    except ErroDeCaso as erro:
        erro_da_base = str(erro)
    textos = servico.textos_atuais(db, caso)
    previas, problemas = {}, {}
    if base is not None:
        for tipo, texto in textos.items():
            problemas[tipo] = redator.validar_texto(tipo, texto.conteudo_md, base.marcadores, base.normas)
            try:
                previas[tipo] = markdown_para_html(mk.substituir(texto.conteudo_md, base.marcadores, base.normas, mk.escapar_markdown))
            except mk.ErroDeMarcador:
                previas[tipo] = None
    auditorias = servico.auditorias_atuais(db, caso)
    da_ia = auditorias.get(TipoAuditoria.IA)
    deterministica = auditorias.get(TipoAuditoria.DETERMINISTICA)
    aprovacoes = db.scalars(select(Aprovacao).where(Aprovacao.caso_id == caso.id).order_by(Aprovacao.id.desc())).all()
    try:
        titulo = servico_calculo.modulo_do_produto(caso.produto).titulo
    except ErroDeCaso:
        titulo = "Dossiê"
    return {
        "caso": caso,
        "titulo_do_dossie": titulo,
        "destaques": mk.DESTAQUES[base.modulo.nome] if base is not None else (),
        "suspensao": impedimentos_do_caso(db, caso, hoje),
        "base": base,
        "erro_da_base": erro_da_base,
        "tipos": list(servico_calculo.tipos_de_texto(caso)),
        "rotulos": redator.ROTULOS,
        "textos": textos,
        "previas": previas,
        "problemas": problemas,
        "tarefa": servico.tarefa_em_andamento(caso),
        "rotulos_de_tarefa": servico.ROTULOS_DE_TAREFA,
        "deterministica": deterministica,
        "da_ia": da_ia,
        "deterministica_atual": servico.cobre_o_estado(db, caso, deterministica),
        "ia_atual": servico.cobre_o_estado(db, caso, da_ia),
        "pendencias_da_ia": servico.pendencias_da_ia(da_ia) if da_ia else [],
        "pode_seguir": servico.pode_seguir_para_revisao(db, caso),
        "impedimentos_da_aprovacao": servico.impedimentos_da_aprovacao(db, caso, hoje) if caso.status is S.REVISAO_HUMANA else [],
        "pode_revisar": usuario.perfil is Perfil.ANALISTA and bool(usuario.registro_profissional),
        "chances": servico.CHANCES,
        "aprovacoes": aprovacoes,
        "entregas": servico.entregas_do_caso(db, caso),
        "arquivos": {n: ROTULOS_DE_ARQUIVO[n] for n in pacote.nomes_dos_tipos(servico_calculo.tipos_de_texto(caso))},
        "tem_minuta": caso.status in servico.ETAPAS_COM_MINUTA and base is not None and len(textos) == len(servico_calculo.tipos_de_texto(caso)),
        "voltas": servico.VOLTAS.get(caso.status, ()),
        "destinos_da_devolucao": servico.DESTINOS_DA_DEVOLUCAO,
        "ia_simulada": _ia_simulada(config),
        "sem_normas": base is not None and not base.normas,
    }


@rotas.get("/casos/{caso_id}/dossie")
def dossie(
    caso_id: int,
    request: Request,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(operador),
):
    caso = obter_ou_404(db, Caso, caso_id)
    return render(request, "producao/dossie.html", **_contexto_do_dossie(db, caso, usuario, config))


@rotas.get("/casos/{caso_id}/dossie/andamento")
def andamento(
    caso_id: int,
    request: Request,
    db: Session = Depends(obter_db),
    _usuario: Usuario = Depends(operador),
):
    """Consultado pela tela enquanto a redação ou a auditoria roda; ao terminar, a tela recarrega."""
    caso = obter_ou_404(db, Caso, caso_id)
    tarefa = servico.tarefa_em_andamento(caso)
    if tarefa is None:
        return Response(status_code=200, headers={"HX-Refresh": "true"})
    return render(request, "producao/_andamento.html", caso=caso, tarefa=tarefa, rotulos_de_tarefa=servico.ROTULOS_DE_TAREFA)


# ------------------------------------------------------------------ textos


@rotas.post("/casos/{caso_id}/textos/redigir")
async def redigir(
    caso_id: int,
    request: Request,
    tarefas: BackgroundTasks,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(operador),
):
    caso = obter_ou_404(db, Caso, caso_id)
    pedido = str((await request.form()).get("tipo") or "")
    try:
        tipos = [TipoTexto(pedido)] if pedido else None
        tipos = servico.iniciar_redacao(db, caso, usuario, config.hoje(), ip_de(request), tipos)
    except ValueError:
        raise HTTPException(400, "Texto desconhecido.") from None
    except ErroDeCaso as erro:
        db.rollback()
        avisar(request, str(erro), "erro")
        return _para(caso, "#textos")
    _agendar(request, db, caso, servico.TAREFA_REDACAO, tarefas, [t.value for t in tipos])
    return _para(caso, "#textos")


@rotas.post("/casos/{caso_id}/textos/{tipo}")
async def salvar_texto(
    caso_id: int,
    tipo: str,
    request: Request,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(operador),
):
    caso = obter_ou_404(db, Caso, caso_id)
    try:
        qual = TipoTexto(tipo)
    except ValueError:
        raise HTTPException(404, "Texto desconhecido.") from None
    conteudo = str((await request.form()).get("conteudo") or "")
    try:
        texto = servico.salvar_texto(db, caso, qual, conteudo, usuario, config.hoje(), ip_de(request))
    except ErroDeCaso as erro:
        db.rollback()
        avisar(request, str(erro), "erro")
        return _para(caso, f"#texto-{qual.value}")
    avisar(request, f"{redator.ROTULOS[qual]}: versão {texto.versao} salva.")
    return _para(caso, f"#texto-{qual.value}")


# ------------------------------------------------------------------ auditoria e voltas


@rotas.post("/casos/{caso_id}/auditoria")
def auditar(
    caso_id: int,
    request: Request,
    tarefas: BackgroundTasks,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(operador),
):
    caso = obter_ou_404(db, Caso, caso_id)
    try:
        servico.iniciar_auditoria(db, caso, usuario, config.hoje(), ip_de(request))
    except ErroDeCaso as erro:
        db.rollback()
        avisar(request, str(erro), "erro")
        return _para(caso, "#auditoria")
    _agendar(request, db, caso, servico.TAREFA_AUDITORIA, tarefas)
    return _para(caso, "#auditoria")


@rotas.post("/casos/{caso_id}/auditoria/dispensar")
async def dispensar(
    caso_id: int,
    request: Request,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(operador),
):
    caso = obter_ou_404(db, Caso, caso_id)
    form = await request.form()
    try:
        indice = int(str(form.get("achado") or ""))
    except ValueError:
        raise HTTPException(400, "Achado inválido.") from None
    try:
        servico.dispensar_achado(db, caso, indice, str(form.get("justificativa") or ""), usuario, config.hoje(), ip_de(request))
    except ErroDeCaso as erro:
        db.rollback()
        avisar(request, str(erro), "erro")
    else:
        avisar(request, "Achado dispensado, com a justificativa registrada.")
    return _para(caso, "#auditoria")


@rotas.post("/casos/{caso_id}/auditoria/seguir")
def seguir(
    caso_id: int,
    request: Request,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(operador),
):
    caso = obter_ou_404(db, Caso, caso_id)
    try:
        servico.seguir_para_revisao(db, caso, usuario, config.hoje(), ip_de(request))
    except ErroDeCaso as erro:
        db.rollback()
        avisar(request, str(erro), "erro")
        return _para(caso, "#auditoria")
    return _para(caso, "#revisao")


@rotas.post("/casos/{caso_id}/voltar")
async def voltar(
    caso_id: int,
    request: Request,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(operador),
):
    caso = obter_ou_404(db, Caso, caso_id)
    try:
        destino = StatusCaso(str((await request.form()).get("destino") or ""))
    except ValueError:
        raise HTTPException(400, "Etapa desconhecida.") from None
    try:
        servico.voltar(db, caso, destino, usuario, config.hoje(), ip_de(request))
    except ErroDeCaso as erro:
        db.rollback()
        avisar(request, str(erro), "erro")
        return RedirectResponse(request.headers.get("referer") or f"/casos/{caso.id}", 303)
    avisar(request, f"O caso voltou para “{destino.rotulo}”.")
    return _depois_de_voltar(caso)


def _depois_de_voltar(caso: Caso) -> RedirectResponse:
    if caso.status is S.CALCULANDO:
        return RedirectResponse(f"/casos/{caso.id}/calculo", 303)
    if caso.status in ETAPAS_DO_DOSSIE:
        return _para(caso)
    return RedirectResponse(f"/casos/{caso.id}", 303)


# ------------------------------------------------------------------ revisão humana


@rotas.post("/casos/{caso_id}/aprovar")
async def aprovar(
    caso_id: int,
    request: Request,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(operador),
):
    caso = obter_ou_404(db, Caso, caso_id)
    form = await request.form()
    try:
        servico.aprovar(
            db,
            caso,
            usuario,
            senha=str(form.get("senha") or ""),
            chance=str(form.get("chance") or ""),
            observacao=str(form.get("observacao") or ""),
            cofre=Cofre.da_config(config),
            hoje=config.hoje(),
            fuso=config.fuso_horario,
            ip=ip_de(request),
            dias_vencimento=config.cobranca_dias_vencimento,
        )
    except (ErroDeCaso, ErroDeCofre) as erro:
        db.rollback()
        avisar(request, str(erro), "erro")
        return _para(caso, "#revisao")
    avisar(request, "Dossiê aprovado. Os arquivos finais foram gerados e o caso está entregue.")
    return _para(caso, "#entrega")


@rotas.post("/casos/{caso_id}/devolver")
async def devolver(
    caso_id: int,
    request: Request,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(operador),
):
    caso = obter_ou_404(db, Caso, caso_id)
    form = await request.form()
    try:
        destino = StatusCaso(str(form.get("destino") or ""))
    except ValueError:
        raise HTTPException(400, "Etapa desconhecida.") from None
    try:
        servico.devolver(db, caso, destino, str(form.get("observacao") or ""), usuario, config.hoje(), ip_de(request))
    except ErroDeCaso as erro:
        db.rollback()
        avisar(request, str(erro), "erro")
        return _para(caso, "#revisao")
    avisar(request, f"Dossiê devolvido para “{destino.rotulo}”.")
    return _depois_de_voltar(caso)


# ------------------------------------------------------------------ arquivos


def _baixar(conteudo: bytes, nome: str, tipo: str) -> Response:
    return Response(
        conteudo,
        media_type=tipo,
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(nome)}",
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@rotas.get("/casos/{caso_id}/minuta/{nome}")
def minuta(
    caso_id: int,
    nome: str,
    request: Request,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(operador),
):
    caso = obter_ou_404(db, Caso, caso_id)
    if nome not in pacote.GERADORES:
        raise HTTPException(404, "Arquivo desconhecido.")
    try:
        conteudo = servico.gerar_minuta(
            db, caso, nome, Cofre.da_config(config), usuario, config.hoje(), config.fuso_horario, ip_de(request)
        )
    except (ErroDeCaso, ErroDeCofre) as erro:
        # sem rollback: nada foi gravado, e a página de erro ainda precisa do usuário carregado
        raise HTTPException(409, str(erro)) from erro
    return _baixar(conteudo, f"MINUTA_caso{caso.id}_{nome}", pacote.TIPOS_MIME[nome])


@rotas.get("/entregas/{entrega_id}/pacote.zip")
def baixar_pacote(
    entrega_id: int,
    request: Request,
    db: Session = Depends(obter_db),
    config: Config = Depends(obter_config),
    usuario: Usuario = Depends(operador),
):
    entrega = obter_ou_404(db, Entrega, entrega_id)
    try:
        conteudo = servico.abrir_pacote(db, entrega, Cofre.da_config(config), usuario, ip_de(request))
    except (ErroDeCaso, ErroDeCofre) as erro:
        raise HTTPException(409, str(erro)) from erro
    return _baixar(conteudo, f"Dossie_caso{entrega.caso_id}_entrega{entrega.id}.zip", "application/zip")


@rotas.post("/entregas/{entrega_id}/envio")
async def registrar_envio(
    entrega_id: int,
    request: Request,
    db: Session = Depends(obter_db),
    usuario: Usuario = Depends(operador),
):
    entrega = obter_ou_404(db, Entrega, entrega_id)
    try:
        servico.registrar_envio(db, entrega, str((await request.form()).get("canal") or ""), usuario, ip_de(request))
    except ErroDeCaso as erro:
        db.rollback()
        avisar(request, str(erro), "erro")
    else:
        avisar(request, "Envio ao cliente registrado.")
    return RedirectResponse(f"/casos/{entrega.caso_id}/dossie#entrega", 303)
