"""Financeiro (M7.5): condições de cobrança, parte fixa, êxito, mensalidades e comissões.

Os valores saem do motor (`app.motor.honorarios`). Aqui ficam as regras de quando cobrar:

- parte fixa: gerada na entrega do dossiê, se o caso tiver valor fixo contratado;
- êxito: gerado quando o aditivo publicado é registrado — percentual × acréscimo mensal
  concedido × 12, em até N parcelas mensais, mais o mesmo percentual sobre o retroativo
  concedido (cobrado junto com a primeira parcela);
- mensalidade: uma por mês de Gestão Contínua;
- comissões: percentual do comercial sobre o que ele trouxe e do advogado parceiro sobre o
  êxito, devidas à medida que as parcelas são pagas.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Config
from app.db.models import Caso, Cobranca, GestaoContinua, Honorarios, Usuario, agora_utc
from app.dominio.enums import Perfil, StatusCaso, StatusCobranca, TipoCobranca
from app.motor.base import ZERO, Data, ErroDeCalculo, Origem, Valor, para_json
from app.motor.honorarios import calcular_comissao, calcular_exito
from app.servicos import eventos
from app.servicos.casos import ErroDeCaso

PODE_DEFINIR_CONDICOES = (Perfil.ADMIN, Perfil.COMERCIAL, Perfil.FINANCEIRO)
PODE_OPERAR_FINANCEIRO = (Perfil.ADMIN, Perfil.FINANCEIRO)
DIAS_VENCIMENTO_PADRAO = 10


class ErroFinanceiro(ErroDeCaso):
    pass


# ------------------------------------------------------------------ condições do caso


@dataclass(frozen=True)
class Condicoes:
    """Condições em vigor para um caso: as contratadas ou, na falta, o padrão do roteiro."""

    valor_fixo: Decimal | None
    percentual_exito: Decimal
    parcelas_exito: int
    comercial: Usuario | None
    comissao_comercial_pct: Decimal
    advogado_parceiro: str | None
    comissao_advogado_pct: Decimal
    padrao: bool  # verdadeiro = ninguém registrou condições para o caso


def condicoes_do_caso(caso: Caso, config: Config) -> Condicoes:
    h = caso.honorarios
    if h is None:
        return Condicoes(
            None, config.exito_percentual, config.exito_parcelas_max, None, config.comissao_comercial_pct,
            None, config.comissao_advogado_pct, True,
        )  # fmt: skip
    return Condicoes(
        h.valor_fixo, h.percentual_exito, h.parcelas_exito, h.comercial, h.comissao_comercial_pct,
        h.advogado_parceiro, h.comissao_advogado_pct, False,
    )  # fmt: skip


def _cobranca_ativa(db: Session, caso: Caso, tipo: TipoCobranca) -> Cobranca | None:
    return db.scalar(
        select(Cobranca).where(Cobranca.caso_id == caso.id, Cobranca.tipo == tipo, Cobranca.status != StatusCobranca.CANCELADA)
    )


def salvar_honorarios(
    db: Session,
    caso: Caso,
    *,
    valor_fixo: Decimal | None,
    percentual_exito: Decimal,
    parcelas_exito: int,
    comercial: Usuario | None,
    comissao_comercial_pct: Decimal,
    advogado_parceiro: str | None,
    comissao_advogado_pct: Decimal,
    usuario: Usuario,
    config: Config,
    ip: str | None = None,
) -> Honorarios:
    """Registra o que foi contratado com o cliente para este caso."""
    if usuario.perfil not in PODE_DEFINIR_CONDICOES:
        raise ErroFinanceiro("Só o admin, o comercial ou o financeiro registram as condições de cobrança.")
    if caso.produto.de_carteira:
        raise ErroFinanceiro("Casos de carteira não têm parte fixa nem êxito: a Gestão Contínua é cobrada por mensalidade.")
    if _cobranca_ativa(db, caso, TipoCobranca.EXITO) is not None:
        raise ErroFinanceiro("O êxito deste caso já foi cobrado: as condições não mudam mais.")
    fixa = _cobranca_ativa(db, caso, TipoCobranca.FIXO)
    atual = caso.honorarios
    if fixa is not None and (valor_fixo or ZERO) != fixa.valor:
        raise ErroFinanceiro("A parte fixa já foi cobrada: o valor fixo não pode mais ser alterado (cancele a cobrança antes).")
    if valor_fixo is not None and valor_fixo < ZERO:
        raise ErroFinanceiro("O valor fixo não pode ser negativo.")
    if not (ZERO < percentual_exito <= 100):
        raise ErroFinanceiro("O percentual de êxito deve ficar entre 0 e 100.")
    if not (1 <= parcelas_exito <= config.exito_parcelas_max):
        raise ErroFinanceiro(f"O êxito pode ser parcelado em até {config.exito_parcelas_max} vezes.")
    for nome, pct in (("do comercial", comissao_comercial_pct), ("do advogado parceiro", comissao_advogado_pct)):
        if not (ZERO <= pct <= 100):
            raise ErroFinanceiro(f"A comissão {nome} deve ficar entre 0 e 100%.")
    if comercial is not None and (comercial.perfil is not Perfil.COMERCIAL or not comercial.ativo):
        raise ErroFinanceiro("Quem recebe a comissão comercial deve ser um usuário ativo de perfil comercial.")
    advogado_parceiro = " ".join((advogado_parceiro or "").split())[:120] or None
    if atual is None:
        atual = Honorarios(caso_id=caso.id)
        db.add(atual)
    atual.valor_fixo = valor_fixo if valor_fixo else None
    atual.percentual_exito = percentual_exito
    atual.parcelas_exito = parcelas_exito
    atual.comercial_id = comercial.id if comercial else None
    atual.comissao_comercial_pct = comissao_comercial_pct
    atual.advogado_parceiro = advogado_parceiro
    atual.comissao_advogado_pct = comissao_advogado_pct
    atual.atualizado_por_id = usuario.id
    atual.atualizado_em = agora_utc()
    db.flush()
    eventos.registrar(
        db, "HONORARIOS_DEFINIDOS", usuario=usuario, entidade="caso", entidade_id=caso.id,
        detalhes={
            "valor_fixo": format(valor_fixo, "f") if valor_fixo else None, "percentual_exito": format(percentual_exito, "f"),
            "parcelas_exito": parcelas_exito, "comercial_id": atual.comercial_id, "advogado_parceiro": advogado_parceiro,
        },
        ip=ip,
    )  # fmt: skip
    db.commit()
    db.refresh(caso)
    return atual


# ------------------------------------------------------------------ geração das cobranças


def _parcela(numero: int, vencimento: date, valor: Decimal) -> dict[str, Any]:
    return {"numero": numero, "vencimento": vencimento.isoformat(), "valor": format(valor, "f"), "pago_em": None}


def gerar_cobranca_fixa(
    db: Session, caso: Caso, hoje: date, *, usuario: Usuario | None, dias_vencimento: int = DIAS_VENCIMENTO_PADRAO, ip: str | None = None
) -> Cobranca | None:
    """Chamada na entrega do dossiê, dentro da mesma transação (quem chama faz o commit).
    Sem valor fixo contratado, não há o que cobrar."""
    h = caso.honorarios
    if h is None or not h.valor_fixo or _cobranca_ativa(db, caso, TipoCobranca.FIXO) is not None:
        return None
    cobranca = Cobranca(
        cliente_id=caso.cliente_id,
        caso_id=caso.id,
        tipo=TipoCobranca.FIXO,
        valor=h.valor_fixo,
        parcelas=1,
        vencimentos_json=[_parcela(1, hoje + timedelta(days=dias_vencimento), h.valor_fixo)],
        detalhes_json={"motivo": "Parte fixa, devida na entrega do dossiê.", "entrega_em": hoje.isoformat()},
    )
    db.add(cobranca)
    db.flush()
    eventos.registrar(
        db, "COBRANCA_GERADA", usuario=usuario, entidade="cobranca", entidade_id=cobranca.id,
        detalhes={"caso_id": caso.id, "tipo": "fixo", "valor": format(h.valor_fixo, "f")}, ip=ip,
    )  # fmt: skip
    return cobranca


def gerar_cobranca_exito(
    db: Session, caso: Caso, hoje: date, config: Config, *, usuario: Usuario | None, ip: str | None = None
) -> Cobranca:
    """Chamada quando o aditivo publicado é registrado, dentro da mesma transação."""
    if _cobranca_ativa(db, caso, TipoCobranca.EXITO) is not None:
        raise ErroFinanceiro("O êxito deste caso já foi cobrado.")
    if caso.valor_concedido_mensal is None or caso.data_aditivo is None:
        raise ErroFinanceiro("Registre o valor concedido e a data do aditivo antes de cobrar o êxito.")
    c = condicoes_do_caso(caso, config)
    quem = usuario.nome if usuario else "sistema"
    aditivo = f"termo aditivo ou apostila de {caso.data_aditivo:%d/%m/%Y}"
    origem_condicao = "padrão da LICITME (configuração)" if c.padrao else "condições contratadas, registradas no caso"
    retroativo = caso.retroativo_concedido
    try:
        resultado = calcular_exito(
            acrescimo_mensal_concedido=Valor(caso.valor_concedido_mensal, Origem.de_premissa(f"Acréscimo mensal concedido, registrado por {quem} conforme o {aditivo}")),
            percentual=Valor(c.percentual_exito, Origem.de_premissa(f"Percentual de êxito: {origem_condicao}")),
            numero_parcelas=Valor(Decimal(c.parcelas_exito), Origem.de_premissa(f"Parcelas do êxito: {origem_condicao}")),
            maximo_parcelas=Valor(Decimal(config.exito_parcelas_max), Origem.de_premissa("Limite de parcelas do êxito (configuração)")),
            primeiro_vencimento=Data(
                hoje + timedelta(days=config.cobranca_dias_vencimento),
                Origem.de_premissa(f"{config.cobranca_dias_vencimento} dias depois do registro do aditivo ({hoje:%d/%m/%Y})"),
            ),
            retroativo_concedido=(
                Valor(retroativo, Origem.de_premissa(f"Retroativo concedido, registrado por {quem} conforme o {aditivo}"))
                if retroativo
                else None
            ),
        )  # fmt: skip
    except ErroDeCalculo as erro:
        raise ErroFinanceiro(str(erro)) from erro
    cobranca = Cobranca(
        cliente_id=caso.cliente_id,
        caso_id=caso.id,
        tipo=TipoCobranca.EXITO,
        base_calculo=resultado.base_anual,
        percentual=resultado.percentual,
        valor=resultado.total,
        parcelas=len(resultado.parcelas),
        vencimentos_json=[_parcela(p.numero, p.vencimento, p.valor) for p in resultado.parcelas],
        detalhes_json=para_json(resultado),
    )
    db.add(cobranca)
    db.flush()
    eventos.registrar(
        db, "COBRANCA_GERADA", usuario=usuario, entidade="cobranca", entidade_id=cobranca.id,
        detalhes={"caso_id": caso.id, "tipo": "exito", "valor": format(resultado.total, "f"), "parcelas": len(resultado.parcelas)},
        ip=ip,
    )  # fmt: skip
    return cobranca


def primeiro_dia(dia: date) -> date:
    return dia.replace(day=1)


def ultimo_dia(dia: date) -> date:
    seguinte = (dia.replace(day=28) + timedelta(days=4)).replace(day=1)
    return seguinte - timedelta(days=1)


def gerar_mensalidade(db: Session, gestao: GestaoContinua, competencia: date, *, usuario: Usuario | None = None) -> Cobranca | None:
    """Mensalidade cheia do mês em que a gestão esteve vigente em algum dia. Uma por
    competência. Vence no dia combinado, dentro do próprio mês (quem chama faz o commit)."""
    competencia = primeiro_dia(competencia)
    fim_do_mes = ultimo_dia(competencia)
    if gestao.inicio > fim_do_mes or (gestao.fim is not None and gestao.fim < competencia):
        return None
    if db.scalar(select(Cobranca.id).where(Cobranca.gestao_id == gestao.id, Cobranca.competencia == competencia)):
        return None
    vencimento = competencia.replace(day=min(gestao.dia_vencimento, fim_do_mes.day))
    cobranca = Cobranca(
        cliente_id=gestao.cliente_id,
        gestao_id=gestao.id,
        competencia=competencia,
        tipo=TipoCobranca.MENSALIDADE,
        valor=gestao.valor_mensalidade,
        parcelas=1,
        vencimentos_json=[_parcela(1, vencimento, gestao.valor_mensalidade)],
        detalhes_json={"motivo": f"Mensalidade da Gestão Contínua, competência {competencia:%m/%Y}."},
    )
    db.add(cobranca)
    db.flush()
    eventos.registrar(
        db, "COBRANCA_GERADA", usuario=usuario, entidade="cobranca", entidade_id=cobranca.id,
        detalhes={"gestao_id": gestao.id, "tipo": "mensalidade", "competencia": competencia.isoformat(), "valor": format(gestao.valor_mensalidade, "f")},
    )  # fmt: skip
    return cobranca


# ------------------------------------------------------------------ parcelas e pagamentos


@dataclass(frozen=True)
class ParcelaView:
    numero: int
    vencimento: date
    valor: Decimal
    pago_em: date | None

    def vencida_em(self, hoje: date) -> bool:
        return self.pago_em is None and self.vencimento < hoje


def parcelas_de(cobranca: Cobranca) -> list[ParcelaView]:
    return [
        ParcelaView(
            int(p["numero"]), date.fromisoformat(p["vencimento"]), Decimal(p["valor"]),
            date.fromisoformat(p["pago_em"]) if p.get("pago_em") else None,
        )
        for p in (cobranca.vencimentos_json or [])
    ]  # fmt: skip


def valor_pago(cobranca: Cobranca) -> Decimal:
    return sum((p.valor for p in parcelas_de(cobranca) if p.pago_em), ZERO)


def _exigir_financeiro(usuario: Usuario) -> None:
    if usuario.perfil not in PODE_OPERAR_FINANCEIRO:
        raise ErroFinanceiro("Só o admin ou o financeiro operam as cobranças.")


def _gravar_parcelas(cobranca: Cobranca, parcelas: list[dict[str, Any]]) -> None:
    cobranca.vencimentos_json = parcelas  # lista nova: o SQLAlchemy só percebe a troca do objeto
    if cobranca.status is not StatusCobranca.CANCELADA:
        cobranca.status = StatusCobranca.PAGA if all(p.get("pago_em") for p in parcelas) else StatusCobranca.PENDENTE


def registrar_pagamento(
    db: Session, cobranca: Cobranca, numero: int, pago_em: date, usuario: Usuario, hoje: date, ip: str | None = None
) -> None:
    _exigir_financeiro(usuario)
    if cobranca.status is StatusCobranca.CANCELADA:
        raise ErroFinanceiro("Cobrança cancelada não recebe pagamento.")
    if pago_em > hoje:
        raise ErroFinanceiro("A data do pagamento não pode ser futura.")
    parcelas = [dict(p) for p in (cobranca.vencimentos_json or [])]
    alvo = next((p for p in parcelas if int(p["numero"]) == numero), None)
    if alvo is None:
        raise ErroFinanceiro("Parcela não encontrada.")
    if alvo.get("pago_em"):
        raise ErroFinanceiro("Esta parcela já está paga.")
    alvo["pago_em"] = pago_em.isoformat()
    _gravar_parcelas(cobranca, parcelas)
    eventos.registrar(
        db, "PAGAMENTO_REGISTRADO", usuario=usuario, entidade="cobranca", entidade_id=cobranca.id,
        detalhes={"parcela": numero, "pago_em": pago_em.isoformat(), "valor": alvo["valor"]}, ip=ip,
    )  # fmt: skip
    db.commit()


def desfazer_pagamento(db: Session, cobranca: Cobranca, numero: int, usuario: Usuario, ip: str | None = None) -> None:
    """Corrige um pagamento lançado por engano. O lançamento e a correção ficam no log."""
    _exigir_financeiro(usuario)
    parcelas = [dict(p) for p in (cobranca.vencimentos_json or [])]
    alvo = next((p for p in parcelas if int(p["numero"]) == numero and p.get("pago_em")), None)
    if alvo is None:
        raise ErroFinanceiro("Parcela paga não encontrada.")
    alvo["pago_em"] = None
    _gravar_parcelas(cobranca, parcelas)
    eventos.registrar(
        db, "PAGAMENTO_DESFEITO", usuario=usuario, entidade="cobranca", entidade_id=cobranca.id, detalhes={"parcela": numero}, ip=ip
    )
    db.commit()


def cancelar_cobranca(db: Session, cobranca: Cobranca, motivo: str, usuario: Usuario, ip: str | None = None) -> None:
    _exigir_financeiro(usuario)
    motivo = " ".join((motivo or "").split())
    if cobranca.status is StatusCobranca.CANCELADA:
        raise ErroFinanceiro("A cobrança já está cancelada.")
    if valor_pago(cobranca) > ZERO:
        raise ErroFinanceiro("Há parcela paga: desfaça o pagamento antes de cancelar a cobrança.")
    if len(motivo) < 10:
        raise ErroFinanceiro("Informe o motivo do cancelamento (ao menos 10 caracteres).")
    if cobranca.tipo is TipoCobranca.EXITO and cobranca.caso is not None and cobranca.caso.status is StatusCaso.EXITO_COBRADO:
        raise ErroFinanceiro("O caso já foi encerrado como êxito cobrado: esta cobrança não pode ser cancelada.")
    cobranca.status = StatusCobranca.CANCELADA
    eventos.registrar(
        db, "COBRANCA_CANCELADA", usuario=usuario, entidade="cobranca", entidade_id=cobranca.id, detalhes={"motivo": motivo[:500]}, ip=ip
    )
    db.commit()


# ------------------------------------------------------------------ visão geral e comissões


@dataclass(frozen=True)
class Resumo:
    a_receber: Decimal
    vencido: Decimal
    recebido: Decimal
    cobrancas_abertas: int


def resumo(cobrancas: list[Cobranca], hoje: date) -> Resumo:
    a_receber = vencido = recebido = ZERO
    abertas = 0
    for c in cobrancas:
        if c.status is StatusCobranca.CANCELADA:
            continue
        abertas += c.status is StatusCobranca.PENDENTE
        for p in parcelas_de(c):
            if p.pago_em:
                recebido += p.valor
            else:
                a_receber += p.valor
                if p.vencimento < hoje:
                    vencido += p.valor
    return Resumo(a_receber, vencido, recebido, abertas)


@dataclass(frozen=True)
class Comissao:
    cobranca: Cobranca
    papel: str  # "comercial" ou "advogado"
    beneficiario: str
    percentual: Decimal
    prevista: Decimal  # sobre o valor total da cobrança
    devida: Decimal  # sobre o que o cliente já pagou


def comissoes(cobrancas: list[Cobranca]) -> list[Comissao]:
    """Comissão do comercial sobre tudo o que ele trouxe (fixo, êxito e mensalidade) e do
    advogado parceiro sobre o êxito. Só é devida sobre parcela paga pelo cliente."""
    linhas: list[Comissao] = []
    for c in cobrancas:
        if c.status is StatusCobranca.CANCELADA:
            continue
        pago = valor_pago(c)
        if c.gestao is not None:
            comercial, pct, advogado, pct_adv = c.gestao.comercial, c.gestao.comissao_comercial_pct, None, ZERO
        elif c.caso is not None and c.caso.honorarios is not None:
            h = c.caso.honorarios
            comercial, pct, advogado, pct_adv = h.comercial, h.comissao_comercial_pct, h.advogado_parceiro, h.comissao_advogado_pct
        else:
            continue
        if comercial is not None and pct > ZERO:
            linhas.append(Comissao(c, "comercial", comercial.nome, pct, calcular_comissao(c.valor, pct), calcular_comissao(pago, pct)))
        if advogado and pct_adv > ZERO and c.tipo is TipoCobranca.EXITO:
            linhas.append(Comissao(c, "advogado", advogado, pct_adv, calcular_comissao(c.valor, pct_adv), calcular_comissao(pago, pct_adv)))
    return linhas
