"""Abertura de casos, suspensão por conflito de interesse e máquina de estados."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Aprovacao, Caso, Cliente, Contrato, Impedimento, Usuario, agora_utc
from app.dominio.enums import DecisaoAprovacao, Perfil, Produto, StatusCaso
from app.motor import prazos
from app.servicos import eventos
from app.servicos.conflito import impedimentos_ativos, orgaos_impedidos

S = StatusCaso

# Fluxo da seção 4 do roteiro. As voltas não estão escritas lá; são a leitura mínima para o
# fluxo funcionar: a auditoria reprovada e a revisão humana devolvem o caso; da redação e do
# cálculo o analista pode voltar à etapa anterior (o cálculo depende dos campos validados, e
# os textos dependem do cálculo); a diligência volta a "protocolado".
TRANSICOES: dict[StatusCaso, frozenset[StatusCaso]] = {
    S.RASCUNHO: frozenset({S.AGUARDANDO_DOCUMENTOS}),
    S.AGUARDANDO_DOCUMENTOS: frozenset({S.EXTRAINDO}),
    S.EXTRAINDO: frozenset({S.VALIDACAO_CAMPOS}),
    S.VALIDACAO_CAMPOS: frozenset({S.CALCULANDO}),
    S.CALCULANDO: frozenset({S.REDIGINDO, S.VALIDACAO_CAMPOS}),
    S.REDIGINDO: frozenset({S.AUDITANDO, S.CALCULANDO, S.VALIDACAO_CAMPOS}),
    S.AUDITANDO: frozenset({S.REVISAO_HUMANA, S.REDIGINDO}),
    S.REVISAO_HUMANA: frozenset({S.ENTREGUE, S.REDIGINDO, S.CALCULANDO, S.VALIDACAO_CAMPOS}),
    S.ENTREGUE: frozenset({S.PROTOCOLADO}),
    S.PROTOCOLADO: frozenset({S.EM_DILIGENCIA, S.DEFERIDO, S.DEFERIDO_PARCIAL, S.INDEFERIDO}),
    S.EM_DILIGENCIA: frozenset({S.PROTOCOLADO, S.DEFERIDO, S.DEFERIDO_PARCIAL, S.INDEFERIDO}),
    S.DEFERIDO: frozenset({S.ADITIVO_PUBLICADO}),
    S.DEFERIDO_PARCIAL: frozenset({S.ADITIVO_PUBLICADO}),
    S.INDEFERIDO: frozenset(),
    S.ADITIVO_PUBLICADO: frozenset({S.EXITO_COBRADO}),
    S.EXITO_COBRADO: frozenset(),
    # Não se chega aqui por `mudar_status`: só por `encerrar_caso`, que exige motivo.
    S.ENCERRADO_SEM_PROTOCOLO: frozenset(),
}

_DEPOIS_DO_PROTOCOLO = frozenset(
    {
        S.PROTOCOLADO,
        S.EM_DILIGENCIA,
        S.DEFERIDO,
        S.DEFERIDO_PARCIAL,
        S.INDEFERIDO,
        S.ADITIVO_PUBLICADO,
        S.EXITO_COBRADO,
        S.ENCERRADO_SEM_PROTOCOLO,
    }
)

# Etapas em que o caso pode ser encerrado sem protocolo: todas as anteriores ao protocolo.
ENCERRAVEIS_SEM_PROTOCOLO = frozenset(S) - _DEPOIS_DO_PROTOCOLO

# Etapas em que a LICITME ainda atua perante o órgão — da produção do dossiê até a diligência.
# Um impedimento vigente suspende o caso nessas etapas. Depois da decisão do órgão só resta
# registrar o aditivo e cobrar: isso não é suspenso.
SUSPENSIVEIS = frozenset(S) - {
    S.DEFERIDO,
    S.DEFERIDO_PARCIAL,
    S.INDEFERIDO,
    S.ADITIVO_PUBLICADO,
    S.EXITO_COBRADO,
    S.ENCERRADO_SEM_PROTOCOLO,
}


class ErroDeCaso(Exception):
    """Operação recusada por regra de negócio; a mensagem pode ser mostrada ao usuário."""


class ConflitoDeInteresse(ErroDeCaso):
    def __init__(self, impedimentos: list[Impedimento], mensagem: str = "Impedimento de conflito de interesse ativo"):
        self.impedimentos = impedimentos
        orgaos = sorted({i.orgao.nome for i in impedimentos})
        super().__init__(f"{mensagem}: {', '.join(orgaos)}.")


class CasoSuspenso(ConflitoDeInteresse):
    def __init__(self, impedimentos: list[Impedimento]):
        super().__init__(impedimentos, "Caso suspenso por conflito de interesse")


def contratos_do_caso(cliente: Cliente, contrato: Contrato | None, hoje: date) -> list[Contrato]:
    """Contratos alcançados pelo caso: o próprio, ou a carteira vigente do cliente (P1/P6)."""
    if contrato is not None:
        return [contrato]
    return [c for c in cliente.contratos if c.fim_vigencia >= hoje]


def data_limite_do_caso(contratos: list[Contrato]) -> date | None:
    """Menor data-limite de protocolo entre os contratos do caso (regra 2.7)."""
    limites = [prazos.data_limite_protocolo(c.fim_vigencia, c.data_prevista_prorrogacao)[0] for c in contratos]
    return min(limites, default=None)


def abrir_caso(
    db: Session,
    *,
    cliente: Cliente,
    contrato: Contrato | None,
    produto: Produto,
    analista: Usuario | None,
    usuario: Usuario,
    hoje: date,
    ip: str | None = None,
) -> Caso:
    """Abre um caso em RASCUNHO. Recusa — e registra a recusa — se houver impedimento ativo
    de qualquer membro da equipe com o órgão contratante."""
    if produto is Produto.P6:
        # Fase 6: a Gestão Contínua é um contrato de serviço, cadastrado na página do cliente
        # (Fase 5). Os casos P6 abertos antes continuam no histórico; não se abrem novos.
        raise ErroDeCaso(
            f"A {produto.rotulo} (P6) não é aberta como caso: contrate-a na página do cliente, em “Gestão contínua”."
        )
    if contrato is None and not produto.de_carteira:
        raise ErroDeCaso(f"O produto {produto.value} ({produto.rotulo}) exige um contrato.")
    if contrato is not None and produto.de_carteira:
        raise ErroDeCaso(f"O produto {produto.value} ({produto.rotulo}) é aberto pela carteira do cliente.")
    if contrato is not None and contrato.cliente_id != cliente.id:
        raise ErroDeCaso("O contrato não pertence ao cliente informado.")
    if analista is not None and (analista.perfil != Perfil.ANALISTA or not analista.ativo):
        raise ErroDeCaso("O responsável pelo caso deve ser um analista ativo.")

    alcancados = contratos_do_caso(cliente, contrato, hoje)
    ativos = impedimentos_ativos(db, {c.orgao_id for c in alcancados}, hoje)
    if ativos:
        eventos.registrar(
            db,
            "CASO_BLOQUEADO_IMPEDIMENTO",
            usuario=usuario,
            entidade="cliente",
            entidade_id=cliente.id,
            detalhes={
                "contrato_id": contrato.id if contrato else None,
                "produto": produto.value,
                "impedimentos": [
                    {"id": i.id, "membro": i.membro_equipe, "orgao_id": i.orgao_id, "orgao": i.orgao.nome}
                    for i in ativos
                ],
            },
            ip=ip,
        )
        db.commit()
        raise ConflitoDeInteresse(ativos)

    caso = Caso(
        cliente_id=cliente.id,
        contrato_id=contrato.id if contrato else None,
        produto=produto,
        status=S.RASCUNHO,
        analista_id=analista.id if analista else None,
        data_limite_protocolo=data_limite_do_caso(alcancados),
    )
    db.add(caso)
    db.flush()
    eventos.registrar(
        db,
        "CASO_ABERTO",
        usuario=usuario,
        entidade="caso",
        entidade_id=caso.id,
        detalhes={"produto": produto.value, "contrato_id": caso.contrato_id},
        ip=ip,
    )
    db.commit()
    return caso


def recalcular_prazos(db: Session, cliente: Cliente, hoje: date) -> None:
    """Atualiza a data-limite dos casos ainda não protocolados depois de mudança em contrato."""
    antes_do_protocolo = [s for s in S if s not in _DEPOIS_DO_PROTOCOLO]
    casos = db.scalars(select(Caso).where(Caso.cliente_id == cliente.id, Caso.status.in_(antes_do_protocolo)))
    for caso in casos:
        caso.data_limite_protocolo = data_limite_do_caso(contratos_do_caso(cliente, caso.contrato, hoje))


# ------------------------------------------------------------------ suspensão


def _orgaos_do_caso(caso: Caso, hoje: date) -> set[int]:
    return {c.orgao_id for c in contratos_do_caso(caso.cliente, caso.contrato, hoje)}


def impedimentos_do_caso(db: Session, caso: Caso, hoje: date) -> list[Impedimento]:
    """Impedimentos que suspendem o caso hoje. Lista vazia = caso livre.

    A suspensão não é um status gravado: decorre de haver impedimento vigente com o órgão
    de um contrato do caso. Assim, ela começa e termina junto com o impedimento."""
    if caso.status not in SUSPENSIVEIS:
        return []
    return impedimentos_ativos(db, _orgaos_do_caso(caso, hoje), hoje)


def ids_dos_suspensos(db: Session, casos: Iterable[Caso], hoje: date) -> set[int]:
    """Quais dos casos dados estão suspensos hoje (uma consulta só, para listagens)."""
    impedidos = orgaos_impedidos(db, hoje)
    if not impedidos:
        return set()
    return {c.id for c in casos if c.status in SUSPENSIVEIS and _orgaos_do_caso(c, hoje) & impedidos}


def casos_alcancados_por_orgao(db: Session, orgao_id: int, hoje: date) -> list[Caso]:
    """Casos em etapa suspensível que envolvem o órgão: por contrato ou pela carteira do cliente."""
    candidatos = db.scalars(select(Caso).where(Caso.status.in_(SUSPENSIVEIS)).order_by(Caso.id))
    return [c for c in candidatos if orgao_id in _orgaos_do_caso(c, hoje)]


def mudar_status(
    db: Session, caso: Caso, novo: StatusCaso, usuario: Usuario | None, hoje: date, ip: str | None = None
) -> None:
    """Aplica uma transição válida. `usuario` é nulo nas passagens automáticas do sistema.

    - Regra 5: caso suspenso por conflito de interesse não avança.
    - Regra 3: nenhum caso vai a ENTREGUE sem aprovação registrada de um analista."""
    if novo not in TRANSICOES[caso.status]:
        raise ErroDeCaso(f"Transição inválida: {caso.status.value} → {novo.value}.")
    suspensivos = impedimentos_do_caso(db, caso, hoje)
    if suspensivos:
        raise CasoSuspenso(suspensivos)
    if novo is S.ENTREGUE:
        # Vale a ÚLTIMA decisão: uma aprovação antiga não cobre um dossiê que foi devolvido.
        ultima = db.scalar(
            select(Aprovacao.decisao).where(Aprovacao.caso_id == caso.id).order_by(Aprovacao.id.desc()).limit(1)
        )
        if ultima is not DecisaoAprovacao.APROVADO:
            raise ErroDeCaso("O dossiê só pode ser entregue depois da aprovação registrada de um analista.")
    anterior = caso.status
    caso.status = novo
    if novo.final:
        caso.encerrado_em = agora_utc()  # começa a contar o prazo de exclusão dos documentos brutos
    eventos.registrar(
        db,
        "CASO_STATUS_ALTERADO",
        usuario=usuario,
        entidade="caso",
        entidade_id=caso.id,
        detalhes={"de": anterior.value, "para": novo.value},
        ip=ip,
    )
    db.commit()


def encerrar_caso(
    db: Session, caso: Caso, motivo: str, usuario: Usuario, hoje: date, ip: str | None = None
) -> None:
    """Encerra um caso que não vai ser protocolado (cliente desistiu, prazo perdido, conflito
    de interesse que não vai cessar). O motivo é obrigatório e fica no histórico.

    Vale também para caso suspenso: encerrar não é atuar perante o órgão — é justamente o que
    resta fazer quando o impedimento não vai terminar. A partir daqui correm os 12 meses até a
    exclusão dos documentos brutos (LGPD). Não há volta: um novo pedido é um novo caso."""
    motivo = " ".join((motivo or "").split())
    if caso.status not in ENCERRAVEIS_SEM_PROTOCOLO:
        raise ErroDeCaso(
            f"Um caso em “{caso.status.rotulo}” não pode ser encerrado sem protocolo: "
            "depois do protocolo, o caso termina pela decisão do órgão."
        )
    if len(motivo) < 10:
        raise ErroDeCaso("Informe o motivo do encerramento (ao menos 10 caracteres).")
    if len(motivo) > 500:
        raise ErroDeCaso("O motivo do encerramento deve ter no máximo 500 caracteres.")
    if usuario.perfil not in (Perfil.ADMIN, Perfil.ANALISTA):
        raise ErroDeCaso("Só o admin ou um analista encerra um caso.")
    anterior = caso.status
    caso.status = S.ENCERRADO_SEM_PROTOCOLO
    caso.encerrado_em = agora_utc()
    eventos.registrar(
        db,
        "CASO_ENCERRADO_SEM_PROTOCOLO",
        usuario=usuario,
        entidade="caso",
        entidade_id=caso.id,
        detalhes={"de": anterior.value, "motivo": motivo},
        ip=ip,
    )
    db.commit()
