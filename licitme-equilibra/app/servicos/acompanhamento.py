"""Depois da entrega: protocolo, diligência, decisão do órgão e aditivo publicado.

Cada registro é um fato informado pelo analista (com data), que move o caso na máquina de
estados. O registro do aditivo gera, na mesma transação, a cobrança do êxito.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session, object_session

from app.base_curada import parametros as base_curada
from app.config import Config
from app.db.models import Caso, Cobranca, Usuario
from app.dominio.enums import ParametroLegal, Perfil, Produto, StatusCaso
from app.motor.base import ZERO
from app.motor.prazos import prazo_decisao_tributaria
from app.servicos import eventos, financeiro
from app.servicos.casos import ErroDeCaso, mudar_status

S = StatusCaso
PODE_ACOMPANHAR = (Perfil.ADMIN, Perfil.ANALISTA)
DECISOES = (S.DEFERIDO, S.DEFERIDO_PARCIAL, S.INDEFERIDO)


class ErroDeAcompanhamento(ErroDeCaso):
    pass


def prazo_de_decisao(caso: Caso) -> dict | None:
    """Revisão tributária (P4), protocolada e ainda sem decisão: até quando o órgão decide.
    A conta é do motor; os dias vêm da base curada conferida — sem ela, não há data."""
    if caso.produto is not Produto.P4 or caso.protocolado_em is None or caso.decidido_em is not None:
        return None
    db = object_session(caso)
    parametro = base_curada.parametro_conferido(db, ParametroLegal.PRAZO_DECISAO_TRIBUTARIA_DIAS) if db is not None else None
    if parametro is None or parametro.valor_numero is None:
        return {"data": None}
    dias = int(parametro.valor_numero)
    return {"data": prazo_decisao_tributaria(caso.protocolado_em, dias), "dias": dias, "fonte": parametro.fonte}


def _exigir(usuario: Usuario, caso: Caso, *esperados: StatusCaso) -> None:
    if usuario.perfil not in PODE_ACOMPANHAR:
        raise ErroDeAcompanhamento("Só o admin ou um analista registra o andamento do pedido.")
    if caso.status not in esperados:
        raise ErroDeAcompanhamento(f"O caso está em “{caso.status.rotulo}”: este registro não cabe nesta etapa.")


def _data_valida(dia: date | None, hoje: date, nome: str, minimo: date | None = None) -> date:
    if dia is None:
        raise ErroDeAcompanhamento(f"Informe a data {nome}.")
    if dia > hoje:
        raise ErroDeAcompanhamento(f"A data {nome} não pode ser futura.")
    if minimo is not None and dia < minimo:
        raise ErroDeAcompanhamento(f"A data {nome} não pode ser anterior a {minimo:%d/%m/%Y}.")
    return dia


def _avancar(db: Session, caso: Caso, novo: StatusCaso, usuario: Usuario, hoje: date, ip: str | None) -> None:
    try:
        mudar_status(db, caso, novo, usuario, hoje, ip)
    except Exception:
        db.rollback()
        raise


def registrar_protocolo(
    db: Session, caso: Caso, *, data: date | None, numero: str, usuario: Usuario, hoje: date, ip: str | None = None
) -> str | None:
    """ENTREGUE → PROTOCOLADO. Devolve um alerta quando o protocolo foi feito depois da
    data-limite (o fato é registrado como aconteceu; o risco fica visível)."""
    _exigir(usuario, caso, S.ENTREGUE)
    data = _data_valida(data, hoje, "do protocolo")
    numero = " ".join((numero or "").split())
    if not numero:
        raise ErroDeAcompanhamento("Informe o número do protocolo no órgão.")
    caso.protocolado_em = data
    caso.protocolo_numero = numero[:80]
    fora_do_prazo = caso.data_limite_protocolo is not None and data > caso.data_limite_protocolo
    eventos.registrar(
        db, "PROTOCOLO_REGISTRADO", usuario=usuario, entidade="caso", entidade_id=caso.id,
        detalhes={"data": data.isoformat(), "numero": caso.protocolo_numero, "fora_do_prazo": fora_do_prazo}, ip=ip,
    )  # fmt: skip
    _avancar(db, caso, S.PROTOCOLADO, usuario, hoje, ip)
    if fora_do_prazo:
        return f"Atenção: o protocolo é posterior à data-limite ({caso.data_limite_protocolo:%d/%m/%Y})."
    return None


def registrar_diligencia(db: Session, caso: Caso, usuario: Usuario, hoje: date, ip: str | None = None) -> None:
    _exigir(usuario, caso, S.PROTOCOLADO)
    _avancar(db, caso, S.EM_DILIGENCIA, usuario, hoje, ip)


def responder_diligencia(db: Session, caso: Caso, usuario: Usuario, hoje: date, ip: str | None = None) -> None:
    _exigir(usuario, caso, S.EM_DILIGENCIA)
    _avancar(db, caso, S.PROTOCOLADO, usuario, hoje, ip)


def _valores_concedidos(
    caso: Caso, resultado: StatusCaso, mensal: Decimal | None, retroativo: Decimal | None
) -> tuple[Decimal | None, Decimal | None]:
    if resultado is S.INDEFERIDO:
        if mensal or retroativo:
            raise ErroDeAcompanhamento("Pedido indeferido não tem valor concedido.")
        return None, None
    pedido = caso.valor_pedido_mensal
    if resultado is S.DEFERIDO and mensal is None:
        mensal = pedido
    if mensal is None or mensal <= ZERO:
        raise ErroDeAcompanhamento("Informe o acréscimo mensal concedido (maior que zero).")
    if retroativo is not None and retroativo < ZERO:
        raise ErroDeAcompanhamento("O retroativo concedido não pode ser negativo.")
    if pedido is not None:
        if resultado is S.DEFERIDO and mensal != pedido:
            raise ErroDeAcompanhamento(
                "Deferimento integral concede o valor pedido. Se o órgão concedeu outro valor, registre como deferido em parte."
            )
        if resultado is S.DEFERIDO_PARCIAL and mensal >= pedido:
            raise ErroDeAcompanhamento("No deferimento em parte, o valor concedido é menor que o pedido.")
    return mensal, retroativo


def registrar_decisao(
    db: Session,
    caso: Caso,
    *,
    resultado: StatusCaso,
    data: date | None,
    valor_concedido_mensal: Decimal | None,
    retroativo_concedido: Decimal | None,
    usuario: Usuario,
    hoje: date,
    ip: str | None = None,
) -> None:
    """PROTOCOLADO ou EM_DILIGENCIA → DEFERIDO, DEFERIDO_PARCIAL ou INDEFERIDO."""
    _exigir(usuario, caso, S.PROTOCOLADO, S.EM_DILIGENCIA)
    if resultado not in DECISOES:
        raise ErroDeAcompanhamento("Decisão inválida.")
    data = _data_valida(data, hoje, "da decisão", caso.protocolado_em)
    mensal, retroativo = _valores_concedidos(caso, resultado, valor_concedido_mensal, retroativo_concedido)
    caso.decidido_em = data
    caso.valor_concedido_mensal = mensal
    caso.retroativo_concedido = retroativo
    eventos.registrar(
        db, "DECISAO_REGISTRADA", usuario=usuario, entidade="caso", entidade_id=caso.id,
        detalhes={
            "resultado": resultado.value, "data": data.isoformat(),
            "valor_concedido_mensal": format(mensal, "f") if mensal is not None else None,
            "retroativo_concedido": format(retroativo, "f") if retroativo is not None else None,
        },
        ip=ip,
    )  # fmt: skip
    _avancar(db, caso, resultado, usuario, hoje, ip)


def registrar_aditivo(
    db: Session,
    caso: Caso,
    *,
    data_aditivo: date | None,
    valor_concedido_mensal: Decimal | None,
    retroativo_concedido: Decimal | None,
    usuario: Usuario,
    hoje: date,
    config: Config,
    ip: str | None = None,
) -> Cobranca:
    """DEFERIDO ou DEFERIDO_PARCIAL → ADITIVO_PUBLICADO, com a cobrança do êxito. Os valores
    são os do termo publicado: podem corrigir o que foi registrado na decisão."""
    _exigir(usuario, caso, S.DEFERIDO, S.DEFERIDO_PARCIAL)
    data_aditivo = _data_valida(data_aditivo, hoje, "do aditivo", caso.decidido_em)
    mensal = valor_concedido_mensal if valor_concedido_mensal is not None else caso.valor_concedido_mensal
    if mensal is None or mensal <= ZERO:
        raise ErroDeAcompanhamento("Informe o acréscimo mensal que consta do aditivo (maior que zero).")
    retroativo = retroativo_concedido if retroativo_concedido is not None else caso.retroativo_concedido
    if retroativo is not None and retroativo < ZERO:
        raise ErroDeAcompanhamento("O retroativo concedido não pode ser negativo.")
    try:
        caso.data_aditivo = data_aditivo
        caso.valor_concedido_mensal = mensal
        caso.retroativo_concedido = retroativo
        eventos.registrar(
            db, "ADITIVO_REGISTRADO", usuario=usuario, entidade="caso", entidade_id=caso.id,
            detalhes={
                "data_aditivo": data_aditivo.isoformat(), "valor_concedido_mensal": format(mensal, "f"),
                "retroativo_concedido": format(retroativo, "f") if retroativo is not None else None,
            },
            ip=ip,
        )  # fmt: skip
        cobranca = financeiro.gerar_cobranca_exito(db, caso, hoje, config, usuario=usuario, ip=ip)
        mudar_status(db, caso, S.ADITIVO_PUBLICADO, usuario, hoje, ip)
    except Exception:
        db.rollback()
        raise
    return cobranca


def confirmar_cobranca_do_exito(db: Session, caso: Caso, usuario: Usuario, hoje: date, ip: str | None = None) -> None:
    """ADITIVO_PUBLICADO → EXITO_COBRADO: o financeiro confirma que a cobrança foi enviada ao
    cliente. É o fim do caso (os pagamentos seguem na tela do financeiro)."""
    if usuario.perfil not in financeiro.PODE_OPERAR_FINANCEIRO:
        raise ErroDeAcompanhamento("Só o admin ou o financeiro confirmam a cobrança do êxito.")
    if caso.status is not S.ADITIVO_PUBLICADO:
        raise ErroDeAcompanhamento(f"O caso está em “{caso.status.rotulo}”: não há êxito a confirmar.")
    _avancar(db, caso, S.EXITO_COBRADO, usuario, hoje, ip)
