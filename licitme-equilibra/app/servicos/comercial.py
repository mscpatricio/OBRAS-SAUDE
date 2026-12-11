"""Comercial (M6 e M7.4): prospects do radar, funil e estimativa do Raio-X.

A estimativa é calculada pelo motor (regra 2.8). Este módulo só reúne as entradas — o valor
mensal informado, os postos informados e as premissas vigentes — e guarda o resultado.

As premissas não são parâmetro legal nem dado de documento: são o que a LICITME assume antes
de ver os documentos do cliente. Quem as define é o admin ou um analista, com justificativa;
o comercial usa as que estiverem em vigor e não as altera.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Cliente, ContratoPncp, Estimativa, PremissaEstimativa, Prospect, Usuario, agora_utc
from app.dominio.enums import Escala, EtapaFunil, Perfil
from app.dominio.validadores import cnpj_valido, limpar_cnpj
from app.motor import VERSAO_MOTOR, prazos
from app.motor.base import ErroDeCalculo, Origem, Valor, para_json
from app.motor.estimativa_raiox import CenariosDeJornada, Faixa, PostoEstimativa, estimar
from app.servicos import eventos
from app.servicos.casos import ErroDeCaso

E = EtapaFunil
PODE_PROSPECTAR = (Perfil.ADMIN, Perfil.COMERCIAL, Perfil.ANALISTA)
PODE_DEFINIR_PREMISSAS = (Perfil.ADMIN, Perfil.ANALISTA)
MAXIMO_DE_POSTOS = 6


class ErroComercial(ErroDeCaso):
    pass


# ------------------------------------------------------------------ premissas


@dataclass(frozen=True)
class DefinicaoPremissa:
    chave: str
    rotulo: str
    unidade: str
    ajuda: str
    # crescente: mínimo ≤ provável ≤ máximo. decrescente: o cenário de menor impacto tem o
    # maior valor (jornada). unico: um valor só, igual nos três cenários.
    ordem: str
    limite: Decimal


PREMISSAS: tuple[DefinicaoPremissa, ...] = (
    DefinicaoPremissa(
        "mao_de_obra", "Participação da mão de obra no valor mensal", "%",
        "Parcela do valor mensal do contrato que é custo de mão de obra (salários, encargos e benefícios).",
        "crescente", Decimal(100),
    ),
    DefinicaoPremissa(
        "variacao_cct", "Variação esperada da convenção coletiva", "%",
        "Quanto a CCT nova deve elevar o custo da mão de obra. Usada na repactuação.",
        "crescente", Decimal(100),
    ),
    DefinicaoPremissa(
        "jornada_6x1", "Jornada máxima semanal depois do fim da escala 6x1", "horas",
        "No cenário de menor impacto a jornada é a maior; no de maior impacto, a menor.",
        "decrescente", Decimal(60),
    ),
    DefinicaoPremissa(
        "dias_trabalho", "Dias de trabalho por semana depois do fim da escala 6x1", "dias",
        "Um valor só, igual nos três cenários.",
        "unico", Decimal(7),
    ),
    DefinicaoPremissa(
        "variacao_indice", "Variação esperada do índice de reajuste em 12 meses", "%",
        "Usada no reajuste por índice.",
        "crescente", Decimal(100),
    ),
)  # fmt: skip
DEFINICOES = {p.chave: p for p in PREMISSAS}


def premissas_atuais(db: Session) -> dict[str, PremissaEstimativa]:
    return {p.chave: p for p in db.scalars(select(PremissaEstimativa))}


def _enxuto(valor: Decimal) -> str:
    """Texto do número sem zeros à direita: o banco devolve "6.0000" ou "6" conforme o motor."""
    return format(valor.normalize(), "f")


def salvar_premissa(
    db: Session,
    chave: str,
    *,
    minimo: Decimal,
    provavel: Decimal,
    maximo: Decimal,
    justificativa: str,
    usuario: Usuario,
    ip: str | None = None,
) -> PremissaEstimativa:
    if usuario.perfil not in PODE_DEFINIR_PREMISSAS:
        raise ErroComercial("Só o admin ou um analista define as premissas do Raio-X.")
    definicao = DEFINICOES.get(chave)
    if definicao is None:
        raise ErroComercial("Premissa desconhecida.")
    valores = (minimo, provavel, maximo)
    if any(not isinstance(v, Decimal) or not v.is_finite() or v <= 0 or v > definicao.limite for v in valores):
        raise ErroComercial(f"{definicao.rotulo}: valores entre 0 e {definicao.limite} {definicao.unidade}.")
    if definicao.ordem == "crescente" and not (minimo <= provavel <= maximo):
        raise ErroComercial(f"{definicao.rotulo}: exige mínimo ≤ provável ≤ máximo.")
    if definicao.ordem == "decrescente" and not (minimo >= provavel >= maximo):
        raise ErroComercial(f"{definicao.rotulo}: o cenário mínimo tem o maior valor e o máximo, o menor.")
    if definicao.ordem == "unico" and not (minimo == provavel == maximo):
        raise ErroComercial(f"{definicao.rotulo}: é um valor só, igual nos três cenários.")
    justificativa = " ".join((justificativa or "").split())
    if len(justificativa) < 10:
        raise ErroComercial("Justifique a premissa (ao menos 10 caracteres): de onde vem o número.")
    premissa = db.scalar(select(PremissaEstimativa).where(PremissaEstimativa.chave == chave))
    antes = None
    if premissa is None:
        premissa = PremissaEstimativa(chave=chave)
        db.add(premissa)
    else:
        antes = [_enxuto(v) for v in (premissa.minimo, premissa.provavel, premissa.maximo)]
    premissa.minimo, premissa.provavel, premissa.maximo = valores
    premissa.justificativa = justificativa
    premissa.atualizado_por_id = usuario.id
    premissa.atualizado_em = agora_utc()
    db.flush()
    eventos.registrar(
        db, "PREMISSA_RAIO_X_DEFINIDA", usuario=usuario, entidade="premissa_estimativa", entidade_id=premissa.id,
        detalhes={"chave": chave, "antes": antes, "depois": [_enxuto(v) for v in valores], "justificativa": justificativa},
        ip=ip,
    )  # fmt: skip
    db.commit()
    return premissa


# ------------------------------------------------------------------ prospects e funil


def _exigir_comercial(usuario: Usuario) -> None:
    if usuario.perfil not in PODE_PROSPECTAR:
        raise ErroComercial("Seu perfil não opera o funil comercial.")


def criar_prospect(
    db: Session,
    *,
    cnpj: str,
    razao_social: str,
    usuario: Usuario,
    contato: str | None = None,
    whatsapp: str | None = None,
    email: str | None = None,
    observacoes: str | None = None,
    ip: str | None = None,
) -> Prospect:
    _exigir_comercial(usuario)
    if not cnpj_valido(cnpj):
        raise ErroComercial("CNPJ inválido (confira os dígitos verificadores).")
    razao_social = " ".join((razao_social or "").split())
    if not razao_social:
        raise ErroComercial("Informe a razão social.")
    if db.scalar(select(Prospect.id).where(Prospect.cnpj == limpar_cnpj(cnpj))):
        raise ErroComercial("Já existe um prospect com este CNPJ.")
    prospect = Prospect(
        cnpj=cnpj,
        razao_social=razao_social[:200],
        contato=contato,
        whatsapp=whatsapp,
        email=email,
        observacoes=observacoes,
        responsavel_id=usuario.id,
        cliente_id=db.scalar(select(Cliente.id).where(Cliente.cnpj == limpar_cnpj(cnpj))),
    )
    db.add(prospect)
    db.flush()
    eventos.registrar(db, "PROSPECT_CRIADO", usuario=usuario, entidade="prospect", entidade_id=prospect.id, ip=ip)
    db.commit()
    return prospect


def atualizar_prospect(
    db: Session,
    prospect: Prospect,
    *,
    contato: str | None,
    whatsapp: str | None,
    email: str | None,
    observacoes: str | None,
    usuario: Usuario,
    ip: str | None = None,
) -> None:
    """Dados de contato e anotações do prospect (o CNPJ e a razão social não mudam aqui)."""
    _exigir_comercial(usuario)

    def limpar(texto: str | None, limite: int) -> str | None:
        return " ".join((texto or "").split())[:limite] or None

    email = limpar(email, 254)
    if email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise ErroComercial("E-mail inválido.")
    prospect.contato = limpar(contato, 120)
    prospect.whatsapp = limpar(whatsapp, 30)
    prospect.email = email
    prospect.observacoes = (observacoes or "").strip()[:2000] or None
    eventos.registrar(db, "PROSPECT_ALTERADO", usuario=usuario, entidade="prospect", entidade_id=prospect.id, ip=ip)
    db.commit()


def prospectar_do_radar(db: Session, publicado: ContratoPncp, usuario: Usuario, ip: str | None = None) -> Prospect:
    """Abre (ou localiza) o prospect do fornecedor de um contrato visto no radar."""
    _exigir_comercial(usuario)
    existente = db.scalar(select(Prospect).where(Prospect.cnpj == publicado.fornecedor_ni))
    if existente is not None:
        return existente
    if publicado.tipo_pessoa not in (None, "PJ") or not cnpj_valido(publicado.fornecedor_ni):
        raise ErroComercial("O fornecedor deste contrato não é pessoa jurídica com CNPJ válido.")
    return criar_prospect(
        db, cnpj=publicado.fornecedor_ni, razao_social=publicado.fornecedor_nome or "Razão social não publicada",
        usuario=usuario, ip=ip,
    )  # fmt: skip


def mudar_etapa(
    db: Session, prospect: Prospect, nova: EtapaFunil, usuario: Usuario, hoje: date, motivo: str | None = None, ip: str | None = None
) -> None:
    """Move o prospect no funil. O fechamento cadastra o cliente (ou liga ao já cadastrado)."""
    _exigir_comercial(usuario)
    atual = prospect.etapa
    if atual is E.FECHADO:
        raise ErroComercial("Prospect fechado: o relacionamento segue no cadastro do cliente.")
    if nova is atual:
        raise ErroComercial("O prospect já está nesta etapa.")
    if atual is E.PERDIDO and nova is not E.PROSPECTADO:
        raise ErroComercial("Prospect perdido: reabra-o antes de avançar no funil.")
    if nova is E.PROSPECTADO and atual is not E.PERDIDO:
        raise ErroComercial("Só um prospect perdido volta ao início do funil.")
    if nova is E.RAIO_X_ENVIADO:
        if not prospect.estimativas:
            raise ErroComercial("Gere o Raio-X de um contrato antes de registrar o envio.")
        prospect.raio_x_enviado_em = hoje
    elif nova is E.PROPOSTA_ENVIADA:
        prospect.proposta_enviada_em = hoje
    elif nova is E.PERDIDO:
        motivo = " ".join((motivo or "").split())
        if len(motivo) < 5:
            raise ErroComercial("Informe o motivo da perda.")
        prospect.motivo_perda = motivo[:300]
        prospect.encerrado_em = hoje
    elif nova is E.PROSPECTADO:
        prospect.motivo_perda = None
        prospect.encerrado_em = None
    elif nova is E.FECHADO:
        cliente = db.scalar(select(Cliente).where(Cliente.cnpj == prospect.cnpj))
        if cliente is None:
            cliente = Cliente(
                razao_social=prospect.razao_social, cnpj=prospect.cnpj, contato=prospect.contato,
                whatsapp=prospect.whatsapp, email=prospect.email,
            )  # fmt: skip
            db.add(cliente)
            db.flush()
            eventos.registrar(
                db, "CLIENTE_CRIADO", usuario=usuario, entidade="cliente", entidade_id=cliente.id,
                detalhes={"via": "fechamento do prospect", "prospect_id": prospect.id}, ip=ip,
            )  # fmt: skip
        prospect.cliente_id = cliente.id
        prospect.encerrado_em = hoje
    prospect.etapa = nova
    eventos.registrar(
        db, "PROSPECT_ETAPA_ALTERADA", usuario=usuario, entidade="prospect", entidade_id=prospect.id,
        detalhes={"de": atual.value, "para": nova.value, **({"motivo": prospect.motivo_perda} if nova is E.PERDIDO else {})},
        ip=ip,
    )  # fmt: skip
    db.commit()


# ------------------------------------------------------------------ estimativa do Raio-X


@dataclass(frozen=True)
class PostoInformado:
    funcao: str
    escala: Escala
    postos: int
    trabalhadores_por_posto: Decimal
    dias_cobertura: int
    horas_cobertura: Decimal


def _origem_da_premissa(definicao: DefinicaoPremissa, cenario: str, p: PremissaEstimativa) -> Origem:
    quem = p.atualizado_por.nome if p.atualizado_por else "equipe"
    return Origem.de_premissa(
        f"Premissa do Raio-X “{definicao.rotulo}” (cenário {cenario}), definida por {quem} "
        f"em {p.atualizado_em:%d/%m/%Y}: {p.justificativa}"
    )


def _faixa(premissas: dict[str, PremissaEstimativa], chave: str) -> Faixa | None:
    p = premissas.get(chave)
    if p is None:
        return None
    d = DEFINICOES[chave]
    return Faixa(
        Valor(p.minimo, _origem_da_premissa(d, "mínimo", p)),
        Valor(p.provavel, _origem_da_premissa(d, "provável", p)),
        Valor(p.maximo, _origem_da_premissa(d, "máximo", p)),
    )


def _jornada(premissas: dict[str, PremissaEstimativa]) -> CenariosDeJornada | None:
    j, dias = premissas.get("jornada_6x1"), premissas.get("dias_trabalho")
    if j is None or dias is None:
        return None
    dj, dd = DEFINICOES["jornada_6x1"], DEFINICOES["dias_trabalho"]
    return CenariosDeJornada(
        Valor(j.minimo, _origem_da_premissa(dj, "mínimo", j)),
        Valor(j.provavel, _origem_da_premissa(dj, "provável", j)),
        Valor(j.maximo, _origem_da_premissa(dj, "máximo", j)),
        Valor(dias.provavel, _origem_da_premissa(dd, "único", dias)),
    )


def _contrato_para_json(c: ContratoPncp) -> dict[str, Any]:
    return {
        "numero_controle": c.numero_controle,
        "orgao": c.orgao_nome,
        "orgao_cnpj": c.orgao_cnpj,
        "unidade": c.unidade_nome,
        "municipio": c.municipio,
        "uf": c.uf,
        "numero": c.numero,
        "objeto": c.objeto,
        "vigencia_inicio": c.vigencia_inicio.isoformat() if c.vigencia_inicio else None,
        "vigencia_fim": c.vigencia_fim.isoformat() if c.vigencia_fim else None,
        "valor_global": format(c.valor_global, "f") if c.valor_global is not None else None,
    }


def gerar_estimativa(
    db: Session,
    *,
    prospect: Prospect,
    publicado: ContratoPncp,
    valor_mensal: Decimal,
    postos: Sequence[PostoInformado],
    usuario: Usuario,
    hoje: date,
    ip: str | None = None,
) -> Estimativa:
    """Estima o acréscimo de UM contrato (o Raio-X gratuito do roteiro) e guarda o resultado."""
    _exigir_comercial(usuario)
    if publicado.fornecedor_ni != prospect.cnpj:
        raise ErroComercial("O contrato não é deste prospect.")
    if publicado.vigencia_fim is None or publicado.vigencia_fim < hoje:
        raise ErroComercial("O contrato não está vigente: não há pedido a estimar.")
    if len(postos) > MAXIMO_DE_POSTOS:
        raise ErroComercial(f"Informe até {MAXIMO_DE_POSTOS} grupos de postos.")
    premissas = premissas_atuais(db)
    origem_valor = Origem.de_premissa(
        f"Valor mensal informado por {usuario.nome} para o Raio-X, a partir do contrato publicado no PNCP "
        f"({publicado.numero_controle}); não conferido com a planilha do contrato"
    )
    try:
        postos_motor = [
            PostoEstimativa(
                identificador=f"G{i}",
                escala=p.escala,
                quantidade_postos=Valor(Decimal(p.postos), Origem.de_premissa(f"Postos de {p.funcao} informados por {usuario.nome}")),
                trabalhadores_por_posto=Valor(p.trabalhadores_por_posto, Origem.de_premissa(f"Trabalhadores por posto de {p.funcao}, informados por {usuario.nome}")),
                dias_cobertura_semana=Valor(Decimal(p.dias_cobertura), Origem.de_premissa(f"Dias de cobertura de {p.funcao}, informados por {usuario.nome}")),
                horas_cobertura_semana=Valor(p.horas_cobertura, Origem.de_premissa(f"Horas de cobertura de {p.funcao}, informadas por {usuario.nome}")),
            )
            for i, p in enumerate(postos, start=1)
        ]
        resultado = estimar(
            valor_mensal=Valor(valor_mensal, origem_valor),
            participacao_mao_de_obra=_faixa(premissas, "mao_de_obra"),
            variacao_cct=_faixa(premissas, "variacao_cct"),
            postos=postos_motor,
            jornada=_jornada(premissas),
            variacao_indice=_faixa(premissas, "variacao_indice"),
        )
    except ErroDeCalculo as erro:
        raise ErroComercial(str(erro)) from erro
    if not any(i.cabivel for i in resultado.instrumentos):
        motivos = " ".join(f"{i.observacao}" for i in resultado.instrumentos)
        raise ErroComercial(
            "Nada pôde ser estimado. As premissas do Raio-X são definidas pelo admin ou por um analista. " + motivos
        )
    limite, _origem = prazos.data_limite_protocolo(publicado.vigencia_fim)
    entrada = {
        "fornecedor": {"cnpj": prospect.cnpj, "razao_social": prospect.razao_social},
        "contrato": _contrato_para_json(publicado),
        "data_limite_protocolo": limite.isoformat(),
        "valor_mensal": format(valor_mensal, "f"),
        "postos": [
            {
                "funcao": p.funcao, "escala": p.escala.value, "postos": p.postos,
                "trabalhadores_por_posto": format(p.trabalhadores_por_posto, "f"),
                "dias_cobertura": p.dias_cobertura, "horas_cobertura": format(p.horas_cobertura, "f"),
            }
            for p in postos
        ],
        "premissas": {
            chave: {
                "rotulo": DEFINICOES[chave].rotulo, "unidade": DEFINICOES[chave].unidade,
                "minimo": _enxuto(p.minimo), "provavel": _enxuto(p.provavel), "maximo": _enxuto(p.maximo),
                "justificativa": p.justificativa,
            }
            for chave, p in sorted(premissas.items()) if chave in DEFINICOES
        },
        "gerada_em": hoje.isoformat(),
    }  # fmt: skip
    estimativa = Estimativa(
        prospect_id=prospect.id,
        contrato_pncp_id=publicado.id,
        entrada_json=entrada,
        saida_json=para_json(resultado),
        versao_motor=VERSAO_MOTOR,
        autor_id=usuario.id,
    )
    db.add(estimativa)
    db.flush()
    prospect.estimativas  # noqa: B018 — carrega a coleção antes do commit
    eventos.registrar(
        db, "RAIO_X_ESTIMADO", usuario=usuario, entidade="estimativa", entidade_id=estimativa.id,
        detalhes={"prospect_id": prospect.id, "contrato_pncp": publicado.numero_controle}, ip=ip,
    )  # fmt: skip
    db.commit()
    db.refresh(prospect)
    return estimativa
