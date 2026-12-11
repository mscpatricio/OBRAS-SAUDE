"""Produção do dossiê (Fase 4): redação, auditoria, revisão humana e entrega.

    CALCULANDO ──concluir──▶ REDIGINDO ──auditar──▶ AUDITANDO ──▶ REVISAO_HUMANA ──aprovar──▶ ENTREGUE

- A redação e a auditoria por IA rodam em segundo plano; `casos.tarefa` diz qual está em curso.
- A auditoria determinística reprova sozinha e devolve o caso para a redação. Os achados
  dela não podem ser dispensados: corrige-se a causa.
- Um achado "bloqueante" do auditor de IA segura o caso em AUDITANDO até o analista corrigir
  o texto ou dispensar o achado com justificativa — a IA pode errar, e quem responde é a pessoa.
- Só um analista com registro profissional aprova. A aprovação confere tudo de novo, gera os
  arquivos finais e os guarda cifrados; só então o caso vai a ENTREGUE (regra inegociável 3).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.auditor import auditor_ia, checagens
from app.base_curada import normas as base_curada
from app.config import Config
from app.db.models import Aprovacao, Auditoria, Calculo, Caso, Entrega, Norma, Texto, Usuario, agora_utc
from app.dominio.enums import (
    DecisaoAprovacao,
    Perfil,
    ResultadoAuditoria,
    StatusCaso,
    TipoAuditoria,
    TipoTexto,
)
from app.entregaveis import pacote
from app.entregaveis.dossie import ErroDeEntregavel, montar_dossie
from app.ia.cliente import ClienteIA, ErroIA, criar_cliente
from app.motor.base import formatar_numero
from app.redator import marcadores as mk
from app.redator import redator
from app.servicos import calculo as servico_calculo
from app.servicos import eventos, financeiro
from app.servicos.auth import conferir_senha
from app.servicos.casos import CasoSuspenso, ErroDeCaso, impedimentos_do_caso, mudar_status
from app.servicos.cofre import Cofre, ErroDeCofre
from app.servicos.documentos import valor_para_tela

S = StatusCaso
TAREFA_REDACAO = "redacao"
TAREFA_AUDITORIA = "auditoria"
ROTULOS_DE_TAREFA = {TAREFA_REDACAO: "Redação em andamento", TAREFA_AUDITORIA: "Auditoria em andamento"}
# Uma tarefa que não terminou neste prazo é dada por perdida (worker caiu) e pode ser refeita.
PRAZO_DA_TAREFA = timedelta(minutes=30)
OPERADORES = (Perfil.ADMIN, Perfil.ANALISTA)
CHANCES = {"alta": "Alta", "media": "Média", "baixa": "Baixa"}
TAMANHO_MAXIMO_DO_TEXTO = 60_000
ETAPAS_COM_MINUTA = (S.REDIGINDO, S.AUDITANDO, S.REVISAO_HUMANA)
VOLTAS = {
    S.CALCULANDO: (S.VALIDACAO_CAMPOS,),
    S.REDIGINDO: (S.CALCULANDO, S.VALIDACAO_CAMPOS),
    S.AUDITANDO: (S.REDIGINDO,),
}
DESTINOS_DA_DEVOLUCAO = (S.REDIGINDO, S.CALCULANDO, S.VALIDACAO_CAMPOS)

registro = logging.getLogger(__name__)


class ErroDeProducao(ErroDeCaso):
    """Operação recusada; a mensagem pode ser mostrada ao analista."""


# ------------------------------------------------------------------ apoio


def _exigir_operador(usuario: Usuario) -> None:
    if usuario.perfil not in OPERADORES:
        raise ErroDeProducao("Só o admin ou um analista opera a produção do dossiê.")


def _exigir_livre(db: Session, caso: Caso, hoje: date) -> None:
    suspensivos = impedimentos_do_caso(db, caso, hoje)
    if suspensivos:
        raise CasoSuspenso(suspensivos)


def _com_fuso(momento: datetime) -> datetime:
    # o SQLite devolve sem fuso; o valor gravado é UTC
    return momento if momento.tzinfo else momento.replace(tzinfo=agora_utc().tzinfo)


def tarefa_em_andamento(caso: Caso) -> str | None:
    if not caso.tarefa or caso.tarefa_iniciada_em is None:
        return None
    if agora_utc() - _com_fuso(caso.tarefa_iniciada_em) > PRAZO_DA_TAREFA:
        return None
    return caso.tarefa


def _exigir_sem_tarefa(caso: Caso) -> None:
    tarefa = tarefa_em_andamento(caso)
    if tarefa:
        raise ErroDeProducao(f"{ROTULOS_DE_TAREFA[tarefa]}: aguarde terminar.")


def _marcar_tarefa(caso: Caso, tarefa: str) -> None:
    caso.tarefa, caso.tarefa_iniciada_em, caso.tarefa_erro = tarefa, agora_utc(), None


def cancelar_tarefa(db: Session, caso: Caso, erro: str) -> None:
    """A tarefa não pôde nem ser agendada (fila fora do ar)."""
    caso.tarefa, caso.tarefa_iniciada_em, caso.tarefa_erro = None, None, erro
    db.commit()


def textos_atuais(db: Session, caso: Caso) -> dict[TipoTexto, Texto]:
    """A versão mais recente de cada texto do caso."""
    atuais: dict[TipoTexto, Texto] = {}
    for texto in db.scalars(select(Texto).where(Texto.caso_id == caso.id).order_by(Texto.versao, Texto.id)):
        atuais[texto.tipo] = texto
    return {tipo: atuais[tipo] for tipo in servico_calculo.tipos_de_texto(caso) if tipo in atuais}


def versoes(db: Session, caso: Caso, tipo: TipoTexto) -> list[Texto]:
    return list(
        db.scalars(select(Texto).where(Texto.caso_id == caso.id, Texto.tipo == tipo).order_by(Texto.versao.desc(), Texto.id.desc()))
    )


def normas_permitidas(db: Session, hoje: date) -> dict[str, Norma]:
    return {n.codigo: n for n in base_curada.permitidas(db, hoje)}


@dataclass
class Base:
    """O que redator, auditor e entregáveis usam: o cálculo refeito pelo motor e o que deriva dele."""

    calculo: Calculo
    resultado: Any  # ResultadoRepactuacao, ResultadoDimensionamento ou ResultadoTributario
    marcadores: dict[str, mk.Marcador]
    normas: dict[str, Norma]

    @property
    def modulo(self) -> servico_calculo.Modulo:
        return servico_calculo.modulo_do_calculo(self.calculo)


def base_do_caso(db: Session, caso: Caso, hoje: date) -> Base:
    calculo = servico_calculo.ultimo_calculo(db, caso)
    if calculo is None:
        raise ErroDeProducao("O caso ainda não tem cálculo.")
    resultado = servico_calculo.refazer(calculo)
    return Base(calculo, resultado, mk.marcadores_do_caso(caso, calculo, resultado), normas_permitidas(db, hoje))


def fatos_do_caso(caso: Caso, calculo: Calculo) -> tuple[str, ...]:
    """Campos validados dos documentos usados no cálculo, com documento e página. É o que o
    redator pode afirmar e o que o auditor confere. Folha de pagamento não entra: nenhum dado
    pessoal vai para a IA nesta etapa."""
    usados = {d["id"] for d in (calculo.entrada_json.get("documentos") or {}).values() if d}
    tipos = servico_calculo.modulo_do_calculo(calculo).tipos_de_anexo
    fatos = []
    for doc in caso.documentos:
        if doc.id not in usados or doc.tipo not in tipos:
            continue
        for campo in doc.campos:
            if campo.pendente or campo.valor is None:
                continue
            pagina = f", p. {campo.pagina}" if campo.pagina else ""
            fatos.append(f"{doc.nome_arquivo}{pagina} — {campo.rotulo}: {valor_para_tela(campo.tipo_dado, campo.valor)}")
    return tuple(fatos)


def problemas_dos_textos(db: Session, caso: Caso, hoje: date) -> dict[TipoTexto, list[str]]:
    """O que a auditoria determinística vai apontar em cada texto, para o analista ver ao editar."""
    try:
        base = base_do_caso(db, caso, hoje)
    except ErroDeCaso:
        return {}
    return {
        tipo: redator.validar_texto(tipo, texto.conteudo_md, base.marcadores, base.normas)
        for tipo, texto in textos_atuais(db, caso).items()
    }


def _nova_versao(db: Session, caso: Caso, tipo: TipoTexto, conteudo: str, **campos: Any) -> Texto:
    anteriores = versoes(db, caso, tipo)
    texto = Texto(caso_id=caso.id, tipo=tipo, conteudo_md=conteudo, versao=(anteriores[0].versao + 1 if anteriores else 1), **campos)
    db.add(texto)
    db.flush()
    return texto


def _modelo(ia: ClienteIA, nome: str) -> str:
    return "simulada" if ia.simulado else nome


# ------------------------------------------------------------------ redação


def iniciar_redacao(
    db: Session, caso: Caso, usuario: Usuario | None, hoje: date, ip: str | None = None, tipos: list[TipoTexto] | None = None
) -> list[TipoTexto]:
    """Marca a redação como em andamento. Quem chama agenda `executar_redacao`.
    `usuario` nulo = redação automática, logo depois de concluído o cálculo."""
    if usuario is not None:
        _exigir_operador(usuario)
    if caso.status is not S.REDIGINDO:
        raise ErroDeProducao("O caso não está na etapa de redação.")
    _exigir_livre(db, caso, hoje)
    _exigir_sem_tarefa(caso)
    base = base_do_caso(db, caso, hoje)
    if not base.normas:
        raise ErroDeProducao(
            "Não há norma conferida e em vigor na base curada. O redator só cita normas da base: "
            "cadastre e confira as normas antes de redigir."
        )
    do_produto = servico_calculo.tipos_de_texto(caso)
    if tipos and any(t not in do_produto for t in tipos):
        raise ErroDeProducao("Este produto não leva esse texto.")
    tipos = list(tipos or do_produto)
    _marcar_tarefa(caso, TAREFA_REDACAO)
    eventos.registrar(
        db, "REDACAO_INICIADA", usuario=usuario, entidade="caso", entidade_id=caso.id,
        detalhes={"textos": [t.value for t in tipos]}, ip=ip,
    )  # fmt: skip
    db.commit()
    return tipos


def _encerrar_tarefa(db: Session, caso_id: int, tarefa: str, erro: str | None, evento: str) -> None:
    db.rollback()
    caso = db.get(Caso, caso_id)
    if caso is None:  # pragma: no cover - o caso não é apagado
        return
    if caso.tarefa == tarefa:
        caso.tarefa, caso.tarefa_iniciada_em = None, None
    if erro:
        caso.tarefa_erro = erro
        eventos.registrar(db, evento, entidade="caso", entidade_id=caso.id, detalhes={"erro": erro})
    db.commit()


def executar_redacao(
    fabrica: sessionmaker[Session], config: Config, caso_id: int, tipos: list[str] | None = None, ia: ClienteIA | None = None
) -> None:
    """Redige os textos pedidos, um a um. Nunca levanta exceção: falha vira `tarefa_erro`."""
    with fabrica() as db:
        caso = db.get(Caso, caso_id)
        if caso is None or caso.tarefa != TAREFA_REDACAO:
            return
        erro = None
        try:
            ia = ia or criar_cliente(config)
            base = base_do_caso(db, caso, config.hoje())
            contexto = redator.Contexto(
                base.marcadores, base.normas, fatos_do_caso(caso, base.calculo), caso.produto.rotulo, base.modulo.sufixo
            )
            for tipo in [TipoTexto(t) for t in tipos] if tipos else list(base.modulo.tipos_de_texto):
                markdown, prompt_hash = redator.redigir(ia, config.ia_modelo_redacao, tipo, contexto)
                texto = _nova_versao(
                    db, caso, tipo, markdown, modelo_ia=_modelo(ia, config.ia_modelo_redacao), prompt_hash=prompt_hash
                )
                eventos.registrar(
                    db, "TEXTO_REDIGIDO", entidade="caso", entidade_id=caso.id,
                    detalhes={"tipo": tipo.value, "versao": texto.versao, "modelo_ia": texto.modelo_ia},
                )  # fmt: skip
                db.commit()
        except (ErroIA, ErroDeCaso, RuntimeError, ValueError) as falha:
            erro = str(falha)
        except Exception:  # noqa: BLE001 - a tarefa de fundo não pode deixar o caso travado
            registro.exception("Falha inesperada na redação do caso %s", caso_id)
            erro = "Erro inesperado na redação. Tente de novo; se repetir, avise o administrador."
        _encerrar_tarefa(db, caso_id, TAREFA_REDACAO, erro, "REDACAO_FALHOU")


def salvar_texto(
    db: Session, caso: Caso, tipo: TipoTexto, conteudo: str, usuario: Usuario, hoje: date, ip: str | None = None
) -> Texto:
    """Edição do analista: grava uma nova versão. O texto pode ser salvo com problemas (é um
    rascunho); quem barra é a auditoria, que roda de novo antes de qualquer aprovação."""
    _exigir_operador(usuario)
    if caso.status is not S.REDIGINDO:
        raise ErroDeProducao("Os textos só são editados na etapa de redação. Devolva o caso para a redação para alterar.")
    _exigir_livre(db, caso, hoje)
    _exigir_sem_tarefa(caso)
    if tipo not in servico_calculo.tipos_de_texto(caso):
        raise ErroDeProducao("Este produto não leva esse texto.")
    conteudo = (conteudo or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not conteudo:
        raise ErroDeProducao("O texto não pode ficar vazio.")
    if len(conteudo) > TAMANHO_MAXIMO_DO_TEXTO:
        raise ErroDeProducao(f"O texto passa de {TAMANHO_MAXIMO_DO_TEXTO} caracteres.")
    atual = textos_atuais(db, caso).get(tipo)
    if atual is not None and atual.conteudo_md == conteudo:
        return atual
    texto = _nova_versao(db, caso, tipo, conteudo, autor_id=usuario.id)
    eventos.registrar(
        db, "TEXTO_EDITADO", usuario=usuario, entidade="caso", entidade_id=caso.id,
        detalhes={"tipo": tipo.value, "versao": texto.versao}, ip=ip,
    )  # fmt: skip
    db.commit()
    return texto


# ------------------------------------------------------------------ auditoria


def auditorias_atuais(db: Session, caso: Caso) -> dict[TipoAuditoria, Auditoria]:
    atuais: dict[TipoAuditoria, Auditoria] = {}
    for auditoria in db.scalars(select(Auditoria).where(Auditoria.caso_id == caso.id).order_by(Auditoria.id)):
        atuais[auditoria.tipo] = auditoria
    return atuais


def _referencia(calculo: Calculo | None, textos: dict[TipoTexto, Texto]) -> dict[str, Any]:
    return {"calculo_id": calculo.id if calculo else None, "textos": {t.value: x.id for t, x in textos.items()}}


def cobre_o_estado(db: Session, caso: Caso, auditoria: Auditoria | None) -> bool:
    """A auditoria foi feita sobre o cálculo e os textos que estão valendo agora?"""
    if auditoria is None or not auditoria.referencia_json:
        return False
    atual = _referencia(servico_calculo.ultimo_calculo(db, caso), textos_atuais(db, caso))
    return all(auditoria.referencia_json.get(k) == v for k, v in atual.items())


def pendencias_da_ia(auditoria: Auditoria | None) -> list[int]:
    """Índices dos achados bloqueantes do auditor de IA que ainda não foram dispensados."""
    if auditoria is None:
        return []
    return [
        i for i, a in enumerate(auditoria.achados_json or []) if a.get("gravidade") == "bloqueante" and not a.get("dispensa")
    ]


def iniciar_auditoria(db: Session, caso: Caso, usuario: Usuario, hoje: date, ip: str | None = None) -> None:
    """REDIGINDO → AUDITANDO (ou nova rodada, se já está em AUDITANDO). Quem chama agenda
    `executar_auditoria`."""
    _exigir_operador(usuario)
    if caso.status not in (S.REDIGINDO, S.AUDITANDO):
        raise ErroDeProducao("A auditoria parte da etapa de redação.")
    _exigir_livre(db, caso, hoje)
    _exigir_sem_tarefa(caso)
    if caso.status is S.REDIGINDO:
        mudar_status(db, caso, S.AUDITANDO, usuario, hoje, ip)
    _marcar_tarefa(caso, TAREFA_AUDITORIA)
    eventos.registrar(db, "AUDITORIA_INICIADA", usuario=usuario, entidade="caso", entidade_id=caso.id, ip=ip)
    db.commit()


def _numeros_para_o_auditor(base: Base) -> list[str]:
    linhas = [f"{linha.codigo} — {linha.descricao}: {formatar_numero(linha)}" for linha in base.resultado.memoria]
    return linhas


def checar_agora(db: Session, caso: Caso, hoje: date) -> list[dict[str, str]]:
    """As checagens determinísticas, sobre o estado atual do caso."""
    calculo = servico_calculo.ultimo_calculo(db, caso)
    normas = normas_permitidas(db, hoje)
    try:
        marcadores = mk.marcadores_do_caso(caso, calculo, servico_calculo.refazer(calculo)) if calculo else None
    except ErroDeCaso:
        marcadores = None
    return checagens.checar(db, caso, calculo, textos_atuais(db, caso), marcadores, normas, hoje)


def _auditar(db: Session, caso: Caso, config: Config, ia: ClienteIA | None, hoje: date) -> None:
    calculo = servico_calculo.ultimo_calculo(db, caso)
    textos = textos_atuais(db, caso)
    referencia = _referencia(calculo, textos)

    # 1. Determinística: se reprova, nem chama a IA.
    achados = checar_agora(db, caso, hoje)
    reprovada = checagens.reprovado(achados)
    db.add(
        Auditoria(
            caso_id=caso.id,
            tipo=TipoAuditoria.DETERMINISTICA,
            resultado=ResultadoAuditoria.REPROVADO if reprovada else ResultadoAuditoria.APROVADO,
            achados_json=achados,
            referencia_json=referencia,
        )
    )
    eventos.registrar(
        db, "AUDITORIA_DETERMINISTICA", entidade="caso", entidade_id=caso.id,
        detalhes={
            "resultado": "reprovado" if reprovada else "aprovado",
            "bloqueantes": sum(a["gravidade"] == checagens.BLOQUEANTE for a in achados),
            "alertas": sum(a["gravidade"] == checagens.ALERTA for a in achados),
        },
    )  # fmt: skip
    db.commit()
    if reprovada:
        mudar_status(db, caso, S.REDIGINDO, None, hoje)
        return

    # 2. Auditor de IA, sobre o texto final (marcadores já trocados).
    ia = ia or criar_cliente(config)
    base = base_do_caso(db, caso, hoje)
    finais = {redator.ROTULOS[tipo]: mk.substituir(texto.conteudo_md, base.marcadores, base.normas) for tipo, texto in textos.items()}
    achados_ia, prompt_hash = auditor_ia.auditar(
        ia,
        config.ia_modelo_auditoria,
        textos=finais,
        dados_extraidos=list(fatos_do_caso(caso, base.calculo)),
        calculos=_numeros_para_o_auditor(base),
        normas=[f"{n.dispositivo} — {n.texto_resumo}" for n in base.normas.values()],
        referencia=redator.referencia_da_ia("auditor", base.modulo.sufixo),
    )
    bloqueantes = sum(a["gravidade"] == "bloqueante" for a in achados_ia)
    db.add(
        Auditoria(
            caso_id=caso.id,
            tipo=TipoAuditoria.IA,
            resultado=ResultadoAuditoria.REPROVADO if bloqueantes else ResultadoAuditoria.APROVADO,
            achados_json=achados_ia,
            referencia_json={**referencia, "modelo_ia": _modelo(ia, config.ia_modelo_auditoria), "prompt_hash": prompt_hash},
        )
    )
    eventos.registrar(
        db, "AUDITORIA_IA", entidade="caso", entidade_id=caso.id,
        detalhes={"achados": len(achados_ia), "bloqueantes": bloqueantes, "modelo_ia": _modelo(ia, config.ia_modelo_auditoria)},
    )  # fmt: skip
    db.commit()
    if not bloqueantes:
        mudar_status(db, caso, S.REVISAO_HUMANA, None, hoje)


def executar_auditoria(fabrica: sessionmaker[Session], config: Config, caso_id: int, ia: ClienteIA | None = None) -> None:
    """Roda as duas auditorias. Nunca levanta exceção: falha vira `tarefa_erro` e o caso fica
    em AUDITANDO, de onde a auditoria pode ser refeita."""
    with fabrica() as db:
        caso = db.get(Caso, caso_id)
        if caso is None or caso.tarefa != TAREFA_AUDITORIA:
            return
        erro = None
        try:
            _auditar(db, caso, config, ia, config.hoje())
        except (ErroIA, ErroDeCaso, mk.ErroDeMarcador, RuntimeError) as falha:
            erro = str(falha)
        except Exception:  # noqa: BLE001 - a tarefa de fundo não pode deixar o caso travado
            registro.exception("Falha inesperada na auditoria do caso %s", caso_id)
            erro = "Erro inesperado na auditoria. Tente de novo; se repetir, avise o administrador."
        _encerrar_tarefa(db, caso_id, TAREFA_AUDITORIA, erro, "AUDITORIA_FALHOU")


def dispensar_achado(
    db: Session, caso: Caso, indice: int, justificativa: str, usuario: Usuario, hoje: date, ip: str | None = None
) -> None:
    """O analista registra por que um achado bloqueante do auditor de IA não procede."""
    _exigir_operador(usuario)
    if caso.status is not S.AUDITANDO:
        raise ErroDeProducao("O caso não está na etapa de auditoria.")
    _exigir_livre(db, caso, hoje)
    auditoria = auditorias_atuais(db, caso).get(TipoAuditoria.IA)
    if auditoria is None or not cobre_o_estado(db, caso, auditoria):
        raise ErroDeProducao("Não há auditoria de IA sobre os textos atuais.")
    if indice not in pendencias_da_ia(auditoria):
        raise ErroDeProducao("Esse achado não é bloqueante ou já foi dispensado.")
    justificativa = " ".join((justificativa or "").split())
    if not 20 <= len(justificativa) <= 1000:
        raise ErroDeProducao("Justifique a dispensa do achado (de 20 a 1000 caracteres).")
    achados = [dict(a) for a in auditoria.achados_json or []]
    achados[indice]["dispensa"] = {
        "usuario_id": usuario.id,
        "nome": usuario.nome,
        "justificativa": justificativa,
        "em": agora_utc().isoformat(timespec="seconds"),
    }
    auditoria.achados_json = achados
    eventos.registrar(
        db, "AUDITORIA_ACHADO_DISPENSADO", usuario=usuario, entidade="caso", entidade_id=caso.id,
        detalhes={"auditoria_id": auditoria.id, "achado": indice, "justificativa": justificativa}, ip=ip,
    )  # fmt: skip
    db.commit()


def pode_seguir_para_revisao(db: Session, caso: Caso) -> bool:
    atuais = auditorias_atuais(db, caso)
    deterministica, da_ia = atuais.get(TipoAuditoria.DETERMINISTICA), atuais.get(TipoAuditoria.IA)
    return (
        caso.status is S.AUDITANDO
        and deterministica is not None
        and deterministica.resultado is ResultadoAuditoria.APROVADO
        and cobre_o_estado(db, caso, deterministica)
        and da_ia is not None
        and cobre_o_estado(db, caso, da_ia)
        and not pendencias_da_ia(da_ia)
    )


def seguir_para_revisao(db: Session, caso: Caso, usuario: Usuario, hoje: date, ip: str | None = None) -> None:
    """AUDITANDO → REVISAO_HUMANA, depois de dispensados todos os bloqueantes do auditor de IA."""
    _exigir_operador(usuario)
    _exigir_sem_tarefa(caso)
    if not pode_seguir_para_revisao(db, caso):
        raise ErroDeProducao("Ainda há achado bloqueante sem tratamento, ou a auditoria não cobre os textos atuais.")
    mudar_status(db, caso, S.REVISAO_HUMANA, usuario, hoje, ip)


def voltar(db: Session, caso: Caso, destino: StatusCaso, usuario: Usuario, hoje: date, ip: str | None = None) -> None:
    """Volta uma etapa antes da revisão humana (da revisão em diante, use `devolver`)."""
    _exigir_operador(usuario)
    _exigir_sem_tarefa(caso)
    if destino not in VOLTAS.get(caso.status, ()):
        raise ErroDeProducao(f"De “{caso.status.rotulo}” não se volta para “{destino.rotulo}”.")
    mudar_status(db, caso, destino, usuario, hoje, ip)


# ------------------------------------------------------------------ revisão humana e entrega


def _exigir_revisor(usuario: Usuario) -> str:
    if usuario.perfil is not Perfil.ANALISTA:
        raise ErroDeProducao("Só um analista aprova ou devolve o dossiê.")
    registro_profissional = (usuario.registro_profissional or "").strip()
    if not registro_profissional:
        raise ErroDeProducao("Seu cadastro não tem registro profissional (CRC/Corecon). Peça ao admin para incluir.")
    return registro_profissional


def impedimentos_da_aprovacao(db: Session, caso: Caso, hoje: date) -> list[str]:
    """O que impede a aprovação agora. As checagens são refeitas: norma que perdeu a conferência,
    prazo que venceu ou documento que mudou depois da auditoria barram a entrega."""
    if caso.status is not S.REVISAO_HUMANA:
        return ["O caso não está em revisão humana."]
    faltas = [a["titulo"] for a in checar_agora(db, caso, hoje) if a["gravidade"] == checagens.BLOQUEANTE]
    atuais = auditorias_atuais(db, caso)
    da_ia = atuais.get(TipoAuditoria.IA)
    if da_ia is None or not cobre_o_estado(db, caso, da_ia):
        faltas.append("A auditoria de IA não cobre os textos e o cálculo atuais.")
    elif pendencias_da_ia(da_ia):
        faltas.append("Há achado bloqueante do auditor de IA sem tratamento.")
    return faltas


def aprovar(
    db: Session,
    caso: Caso,
    usuario: Usuario,
    *,
    senha: str,
    chance: str,
    observacao: str | None,
    cofre: Cofre,
    hoje: date,
    fuso: str = "America/Belem",
    ip: str | None = None,
    dias_vencimento: int = financeiro.DIAS_VENCIMENTO_PADRAO,
) -> Entrega:
    """Aprovação do analista (nome, registro, data e hora), geração dos arquivos finais e
    passagem a ENTREGUE — tudo ou nada. Se o caso tem parte fixa contratada, a cobrança dela
    nasce aqui, na entrega."""
    registro_profissional = _exigir_revisor(usuario)
    if not conferir_senha(senha or "", usuario.senha_hash):
        raise ErroDeProducao("Senha incorreta: a aprovação exige a confirmação da sua senha.")
    if chance not in CHANCES:
        raise ErroDeProducao("Informe a chance estimada do pedido: alta, média ou baixa.")
    _exigir_livre(db, caso, hoje)
    faltas = impedimentos_da_aprovacao(db, caso, hoje)
    if faltas:
        raise ErroDeProducao("O dossiê não pode ser aprovado: " + " ".join(faltas))
    observacao = " ".join((observacao or "").split()) or None
    try:
        aprovacao = Aprovacao(
            caso_id=caso.id,
            analista_id=usuario.id,
            registro_profissional=registro_profissional,
            decisao=DecisaoAprovacao.APROVADO,
            observacao=observacao,
            data_hora=agora_utc(),
        )
        db.add(aprovacao)
        db.flush()
        base = base_do_caso(db, caso, hoje)
        dossie = montar_dossie(
            caso, base.calculo, textos_atuais(db, caso), base.normas, cofre, hoje, minuta=False, aprovacao=aprovacao, chance=chance
        )
        arquivos = pacote.gerar_arquivos(dossie, fuso)
        entrega = Entrega(
            caso_id=caso.id,
            arquivos_json=pacote.inventario(arquivos),
            pacote_cifrado=cofre.cifrar(pacote.montar_zip(dossie, arquivos)),
            aprovacao_id=aprovacao.id,
        )
        db.add(entrega)
        caso.chance_estimada = chance
        db.flush()
        eventos.registrar(
            db, "DOSSIE_APROVADO", usuario=usuario, entidade="caso", entidade_id=caso.id,
            detalhes={
                "aprovacao_id": aprovacao.id, "registro_profissional": registro_profissional, "chance": chance,
                "calculo_id": base.calculo.id, "textos": {t.value: v for t, v in dossie.versoes.items()},
            },
            ip=ip,
        )  # fmt: skip
        eventos.registrar(
            db, "ENTREGA_GERADA", usuario=usuario, entidade="entrega", entidade_id=entrega.id,
            detalhes={"caso_id": caso.id, "arquivos": entrega.arquivos_json}, ip=ip,
        )  # fmt: skip
        financeiro.gerar_cobranca_fixa(db, caso, hoje, usuario=usuario, dias_vencimento=dias_vencimento, ip=ip)
        mudar_status(db, caso, S.ENTREGUE, usuario, hoje, ip)
    except (ErroDeEntregavel, ErroDeCofre) as erro:
        db.rollback()
        raise ErroDeProducao(f"Os arquivos finais não puderam ser gerados: {erro}") from erro
    except Exception:
        db.rollback()
        raise
    return entrega


def devolver(
    db: Session, caso: Caso, destino: StatusCaso, observacao: str, usuario: Usuario, hoje: date, ip: str | None = None
) -> None:
    """Revisão humana que não aprova: registra o motivo e devolve o caso a uma etapa anterior."""
    registro_profissional = _exigir_revisor(usuario)
    if caso.status is not S.REVISAO_HUMANA:
        raise ErroDeProducao("O caso não está em revisão humana.")
    if destino not in DESTINOS_DA_DEVOLUCAO:
        raise ErroDeProducao("Destino inválido para a devolução.")
    observacao = " ".join((observacao or "").split())
    if not 10 <= len(observacao) <= 2000:
        raise ErroDeProducao("Diga o que precisa ser corrigido (de 10 a 2000 caracteres).")
    _exigir_livre(db, caso, hoje)
    db.add(
        Aprovacao(
            caso_id=caso.id,
            analista_id=usuario.id,
            registro_profissional=registro_profissional,
            decisao=DecisaoAprovacao.REPROVADO,
            observacao=observacao,
            data_hora=agora_utc(),
        )
    )
    eventos.registrar(
        db, "DOSSIE_DEVOLVIDO", usuario=usuario, entidade="caso", entidade_id=caso.id,
        detalhes={"para": destino.value, "observacao": observacao}, ip=ip,
    )  # fmt: skip
    mudar_status(db, caso, destino, usuario, hoje, ip)


def entregas_do_caso(db: Session, caso: Caso) -> list[Entrega]:
    return list(db.scalars(select(Entrega).where(Entrega.caso_id == caso.id).order_by(Entrega.id.desc())))


def abrir_pacote(db: Session, entrega: Entrega, cofre: Cofre, usuario: Usuario, ip: str | None = None) -> bytes:
    """Decifra o zip da entrega e registra quem baixou."""
    _exigir_operador(usuario)
    if entrega.pacote_cifrado is None:
        raise ErroDeProducao("Esta entrega não tem pacote guardado.")
    conteudo = cofre.decifrar(entrega.pacote_cifrado)
    eventos.registrar(
        db, "ENTREGA_BAIXADA", usuario=usuario, entidade="entrega", entidade_id=entrega.id,
        detalhes={"caso_id": entrega.caso_id}, ip=ip,
    )  # fmt: skip
    db.commit()
    return conteudo


def registrar_envio(db: Session, entrega: Entrega, canal: str, usuario: Usuario, ip: str | None = None) -> None:
    """Anota por onde o pacote foi mandado ao cliente (o sistema não envia: registra)."""
    _exigir_operador(usuario)
    canal = " ".join((canal or "").split())
    if not 2 <= len(canal) <= 40:
        raise ErroDeProducao("Informe o canal do envio (ex.: e-mail, WhatsApp, em mãos).")
    if entrega.enviado_em is not None:
        raise ErroDeProducao("O envio desta entrega já foi registrado.")
    entrega.enviado_em, entrega.canal = agora_utc(), canal
    eventos.registrar(
        db, "ENTREGA_ENVIADA", usuario=usuario, entidade="entrega", entidade_id=entrega.id,
        detalhes={"caso_id": entrega.caso_id, "canal": canal}, ip=ip,
    )  # fmt: skip
    db.commit()


def gerar_minuta(
    db: Session, caso: Caso, nome: str, cofre: Cofre, usuario: Usuario, hoje: date, fuso: str = "America/Belem", ip: str | None = None
) -> bytes:
    """Um dos arquivos, como MINUTA (marca-d'água), para o analista conferir antes de aprovar."""
    _exigir_operador(usuario)
    if nome not in pacote.nomes_dos_tipos(servico_calculo.tipos_de_texto(caso)):
        raise ErroDeProducao("Arquivo desconhecido.")
    if caso.status not in ETAPAS_COM_MINUTA:
        raise ErroDeProducao("A minuta só existe entre a redação e a revisão humana.")
    try:
        base = base_do_caso(db, caso, hoje)
        dossie = montar_dossie(caso, base.calculo, textos_atuais(db, caso), base.normas, cofre, hoje, minuta=True, chance=caso.chance_estimada)
        conteudo = pacote.gerar_arquivo(dossie, nome, fuso)
    except (ErroDeEntregavel, ErroDeCofre) as erro:
        raise ErroDeProducao(f"A minuta não pôde ser gerada: {erro}") from erro
    eventos.registrar(
        db, "MINUTA_BAIXADA", usuario=usuario, entidade="caso", entidade_id=caso.id, detalhes={"arquivo": nome}, ip=ip
    )
    db.commit()
    return conteudo
