"""Base curada de índices e de convenções coletivas (M8).

Como nas normas: o sistema não traz nenhum número pronto. Quem cadastra informa a fonte, e o
item só vale depois que uma pessoa da equipe declara que o conferiu na fonte oficial. Toda
alteração desfaz a conferência. A rotina da Gestão Contínua só enxerga o que está conferido.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Cct, Indice, Usuario
from app.dominio.enums import NomeIndice, Perfil
from app.servicos import eventos
from app.servicos.casos import ErroDeCaso

UFS = (
    "AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS", "MG", "PA", "PB", "PR", "PE", "PI", "RJ", "RN",
    "RS", "RO", "RR", "SC", "SP", "SE", "TO",
)  # fmt: skip


class ErroDeBaseCurada(ErroDeCaso):
    pass


def _exigir_curador(usuario: Usuario) -> None:
    if usuario.perfil not in (Perfil.ADMIN, Perfil.ANALISTA):
        raise ErroDeBaseCurada("Só o admin ou um analista mantém a base curada.")


def _texto(valor: str | None, limite: int) -> str:
    return " ".join((valor or "").split())[:limite]


# ------------------------------------------------------------------ índices


def salvar_indice(
    db: Session, indice: Indice | None, *, nome: NomeIndice, competencia: date | None, numero: Decimal | None, fonte: str,
    usuario: Usuario, ip: str | None = None,
) -> Indice:  # fmt: skip
    _exigir_curador(usuario)
    if competencia is None:
        raise ErroDeBaseCurada("Informe o mês de referência do índice.")
    competencia = competencia.replace(day=1)
    if numero is None or not numero.is_finite() or numero <= 0:
        raise ErroDeBaseCurada("Informe o número-índice (maior que zero).")
    fonte = _texto(fonte, 500)
    if len(fonte) < 5:
        raise ErroDeBaseCurada("Informe a fonte do índice (de onde o número foi tirado).")
    repetido = db.scalar(select(Indice).where(Indice.nome == nome, Indice.competencia == competencia))
    if repetido is not None and (indice is None or repetido.id != indice.id):
        raise ErroDeBaseCurada(f"Já existe {nome.value} de {competencia:%m/%Y}.")
    novo = indice is None
    if indice is None:
        indice = Indice()
        db.add(indice)
    indice.nome, indice.competencia, indice.valor_numero_indice, indice.fonte = nome, competencia, numero, fonte
    indice.conferido_em = None
    indice.conferido_por_id = None
    db.flush()
    eventos.registrar(
        db, "INDICE_CADASTRADO" if novo else "INDICE_ALTERADO", usuario=usuario, entidade="indice", entidade_id=indice.id,
        detalhes={"nome": nome.value, "competencia": competencia.isoformat(), "numero": format(numero, "f")}, ip=ip,
    )  # fmt: skip
    db.commit()
    return indice


def conferir_indice(db: Session, indice: Indice, usuario: Usuario, hoje: date, ip: str | None = None) -> None:
    _exigir_curador(usuario)
    indice.conferido_em = hoje
    indice.conferido_por_id = usuario.id
    eventos.registrar(
        db, "INDICE_CONFERIDO", usuario=usuario, entidade="indice", entidade_id=indice.id,
        detalhes={"nome": indice.nome.value, "competencia": indice.competencia.isoformat()}, ip=ip,
    )  # fmt: skip
    db.commit()


# ------------------------------------------------------------------ convenções coletivas

CAMPOS_CCT = (
    "sindicato_laboral", "sindicato_patronal", "uf", "municipio", "categoria", "data_base", "vigencia_inicio", "vigencia_fim",
    "registro_mediador", "fonte",
)  # fmt: skip


def salvar_cct(db: Session, cct: Cct | None, dados: dict, usuario: Usuario, ip: str | None = None) -> Cct:
    _exigir_curador(usuario)
    limpo = {
        "sindicato_laboral": _texto(dados.get("sindicato_laboral"), 200),
        "sindicato_patronal": _texto(dados.get("sindicato_patronal"), 200) or None,
        "uf": _texto(dados.get("uf"), 2).upper(),
        "municipio": _texto(dados.get("municipio"), 120) or None,
        "categoria": _texto(dados.get("categoria"), 120),
        "registro_mediador": _texto(dados.get("registro_mediador"), 60) or None,
        "fonte": _texto(dados.get("fonte"), 500),
    }
    for campo, nome in (("sindicato_laboral", "o sindicato laboral"), ("categoria", "a categoria"), ("fonte", "a fonte")):
        if not limpo[campo]:
            raise ErroDeBaseCurada(f"Informe {nome}.")
    if limpo["uf"] not in UFS:
        raise ErroDeBaseCurada("UF inválida.")
    for campo, nome in (("data_base", "a data-base"), ("vigencia_inicio", "o início da vigência"), ("vigencia_fim", "o fim da vigência")):
        if not isinstance(dados.get(campo), date):
            raise ErroDeBaseCurada(f"Informe {nome}.")
        limpo[campo] = dados[campo]
    if limpo["vigencia_fim"] < limpo["vigencia_inicio"]:
        raise ErroDeBaseCurada("O fim da vigência não pode ser anterior ao início.")
    nova = cct is None
    if cct is None:
        cct = Cct()
        db.add(cct)
    for campo, valor in limpo.items():
        setattr(cct, campo, valor)
    cct.conferido_em = None
    cct.conferido_por_id = None
    db.flush()
    eventos.registrar(
        db, "CCT_CADASTRADA" if nova else "CCT_ALTERADA", usuario=usuario, entidade="cct", entidade_id=cct.id,
        detalhes={"sindicato_laboral": cct.sindicato_laboral, "data_base": cct.data_base.isoformat()}, ip=ip,
    )  # fmt: skip
    db.commit()
    return cct


def conferir_cct(db: Session, cct: Cct, usuario: Usuario, hoje: date, ip: str | None = None) -> None:
    _exigir_curador(usuario)
    cct.conferido_em = hoje
    cct.conferido_por_id = usuario.id
    eventos.registrar(
        db, "CCT_CONFERIDA", usuario=usuario, entidade="cct", entidade_id=cct.id,
        detalhes={"sindicato_laboral": cct.sindicato_laboral, "data_base": cct.data_base.isoformat()}, ip=ip,
    )  # fmt: skip
    db.commit()
