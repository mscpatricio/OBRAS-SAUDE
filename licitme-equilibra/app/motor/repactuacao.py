"""Regra 2.2 — Repactuação.

Entrada: a planilha vigente e o que a CCT nova mudou. Só variam os itens que a CCT alterou
(pisos e benefícios) e os seus reflexos — que saem sozinhos do recálculo, porque os percentuais
da proposta continuam incidindo sobre as novas bases. Todo o resto fica como na proposta.

    acréscimo por empregado = custo por empregado depois − antes   (ambos com 2 casas)
    acréscimo mensal        = soma, nos postos, de acréscimo por empregado × quantidade
    acréscimo anual         = acréscimo mensal × 12
    retroativo              = acréscimo mensal × meses da data-base da CCT até a data provável
                              do aditivo (meses completos + dias ÷ 30)

Interregno: a data-base da CCT nova deve estar a pelo menos 1 ano do marco anterior (data da
proposta ou da última repactuação). Se não estiver, o cálculo sai com alerta.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from enum import StrEnum

from app.motor.base import (
    CEM,
    DOZE,
    ZERO,
    Data,
    ErroDeCalculo,
    com_contexto_do_motor,
    LinhaMemoria,
    Memoria,
    Unidade,
    Valor,
    registrar_retroativo,
    somar_meses,
)
from app.motor.planilha_in05 import (
    Item,
    PostoPlanilha,
    ResultadoPlanilha,
    calcular_planilha,
)

MESES_DE_INTERREGNO = 12


@dataclass(frozen=True)
class Alteracao:
    """Um item que a CCT nova mudou, identificado pela `chave` do item na planilha.
    A origem do novo valor é a própria CCT (documento, página, cláusula)."""

    chave: str
    valor: Valor | None = None
    percentual: Valor | None = None
    funcoes: tuple[str, ...] = ()  # vazio = todos os postos que tenham o item
    # Quando a CCT fixa o valor por unidade (ex.: por dia): novo valor = valor × quantidade
    quantidade: Valor | None = None

    def __post_init__(self) -> None:
        if not self.chave:
            raise ErroDeCalculo("Alteração sem a chave do item.")
        if self.valor is None and self.percentual is None:
            raise ErroDeCalculo(f"Alteração de {self.chave}: informe o novo valor ou percentual.")
        if self.quantidade is not None and self.valor is None:
            raise ErroDeCalculo(f"Alteração de {self.chave}: quantidade por mês sem o valor unitário.")
        object.__setattr__(self, "funcoes", tuple(self.funcoes))


@dataclass(frozen=True)
class Inclusao:
    """Benefício criado pela CCT nova, que não existia na planilha."""

    item: Item
    funcoes: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "funcoes", tuple(self.funcoes))


class Classificacao(StrEnum):
    ALTERADO_CCT = "alterado_pela_cct"
    INCLUIDO_CCT = "incluido_pela_cct"
    REFLEXO = "reflexo"
    INALTERADO = "inalterado"


@dataclass(frozen=True)
class ItemComparado:
    codigo: str
    descricao: str
    antes: Decimal
    depois: Decimal
    diferenca: Decimal
    classificacao: Classificacao


@dataclass(frozen=True)
class PostoRepactuado:
    identificador: str
    funcao: str
    quantidade: int
    custo_por_empregado_antes: Decimal
    custo_por_empregado_depois: Decimal
    acrescimo_por_empregado: Decimal
    acrescimo_mensal: Decimal
    itens: tuple[ItemComparado, ...]


@dataclass(frozen=True)
class ResultadoRepactuacao:
    planilha_antes: ResultadoPlanilha
    planilha_depois: ResultadoPlanilha
    postos: tuple[PostoRepactuado, ...]
    acrescimo_mensal: Decimal
    acrescimo_anual: Decimal
    percentual: Decimal  # acréscimo mensal ÷ valor mensal antes, em %
    data_base_cct: date
    data_provavel_aditivo: date
    meses_retroativos: Decimal
    retroativo: Decimal
    data_minima_interregno: date
    interregno_cumprido: bool
    alertas: tuple[str, ...]
    memoria: tuple[LinhaMemoria, ...]


def _alcanca(funcoes: tuple[str, ...], posto: PostoPlanilha) -> bool:
    return not funcoes or posto.funcao in funcoes


def aplicar_cct(
    postos: Sequence[PostoPlanilha],
    alteracoes: Sequence[Alteracao],
    inclusoes: Sequence[Inclusao] = (),
) -> tuple[tuple[PostoPlanilha, ...], dict[str, dict[str, Classificacao]]]:
    """Devolve a planilha com os itens da CCT trocados e, por posto, quais itens foram
    alterados ou incluídos diretamente."""
    if not alteracoes and not inclusoes:
        raise ErroDeCalculo("Repactuação sem nenhuma alteração da CCT.")

    tocados: dict[str, dict[str, Classificacao]] = {p.identificador: {} for p in postos}
    usadas: set[int] = set()
    novos: list[PostoPlanilha] = []

    for posto in postos:
        itens = list(posto.itens)
        marcas = tocados[posto.identificador]
        for numero, alteracao in enumerate(alteracoes):
            if not _alcanca(alteracao.funcoes, posto):
                continue
            for indice, item in enumerate(itens):
                if item.chave != alteracao.chave:
                    continue
                if item.grupo == "6":
                    raise ErroDeCalculo(
                        f"Posto {posto.identificador}, item {item.codigo}: custos indiretos e "
                        "lucro são os da proposta e não mudam por CCT."
                    )
                if item.codigo in marcas:
                    raise ErroDeCalculo(
                        f"Posto {posto.identificador}: o item {item.codigo} "
                        f"({alteracao.chave}) recebeu mais de uma alteração."
                    )
                if alteracao.valor is not None and item.valor is None:
                    raise ErroDeCalculo(
                        f"Posto {posto.identificador}, item {item.codigo}: a CCT informa valor "
                        "fixo, mas o item da planilha é só percentual."
                    )
                if alteracao.percentual is not None and item.percentual is None:
                    raise ErroDeCalculo(
                        f"Posto {posto.identificador}, item {item.codigo}: a CCT informa "
                        "percentual, mas o item da planilha é só valor fixo."
                    )
                itens[indice] = replace(
                    item,
                    valor=alteracao.valor if alteracao.valor is not None else item.valor,
                    percentual=(
                        alteracao.percentual if alteracao.percentual is not None else item.percentual
                    ),
                    multiplicador=(
                        alteracao.quantidade if alteracao.valor is not None else item.multiplicador
                    ),
                )
                marcas[item.codigo] = Classificacao.ALTERADO_CCT
                usadas.add(numero)
        for numero, inclusao in enumerate(inclusoes):
            if not _alcanca(inclusao.funcoes, posto):
                continue
            if inclusao.item.grupo == "6":
                raise ErroDeCalculo("A CCT não inclui itens de custos indiretos ou lucro.")
            if any(i.codigo == inclusao.item.codigo for i in itens):
                raise ErroDeCalculo(
                    f"Posto {posto.identificador}: já existe o item {inclusao.item.codigo}; "
                    "para mudar um item existente, use uma alteração."
                )
            itens.append(inclusao.item)
            marcas[inclusao.item.codigo] = Classificacao.INCLUIDO_CCT
            usadas.add(-1 - numero)
        novos.append(replace(posto, itens=tuple(itens), valor_contratado_por_empregado=None))

    for numero, alteracao in enumerate(alteracoes):
        if numero not in usadas:
            raise ErroDeCalculo(
                f"A alteração de “{alteracao.chave}” não atingiu nenhum item da planilha. "
                "Confira a chave e as funções informadas."
            )
    for numero, inclusao in enumerate(inclusoes):
        if -1 - numero not in usadas:
            raise ErroDeCalculo(
                f"A inclusão de “{inclusao.item.descricao}” não atingiu nenhum posto."
            )
    return tuple(novos), tocados


@com_contexto_do_motor
def calcular_repactuacao(
    *,
    postos: Sequence[PostoPlanilha],
    alteracoes: Sequence[Alteracao],
    inclusoes: Sequence[Inclusao] = (),
    data_base_cct: Data,
    data_provavel_aditivo: Data,
    inicio_do_interregno: Data,
) -> ResultadoRepactuacao:
    """`inicio_do_interregno` é a data da proposta (ou do orçamento a que ela se refere) ou a
    data-base da última repactuação concedida — o que for mais recente."""
    postos_depois, tocados = aplicar_cct(postos, alteracoes, inclusoes)
    antes = calcular_planilha(postos, prefixo="ANTES:")
    depois = calcular_planilha(postos_depois, prefixo="DEPOIS:")

    memoria = Memoria()
    memoria.incorporar(antes.memoria)
    memoria.incorporar(depois.memoria)
    alertas = list(antes.alertas)

    comparados: list[PostoRepactuado] = []
    cods_acrescimo: list[str] = []
    for a, d in zip(antes.postos, depois.postos, strict=True):
        por_codigo = {i.codigo: i for i in a.itens}
        itens: list[ItemComparado] = []
        for item in d.itens:
            anterior = por_codigo[item.codigo].valor if item.codigo in por_codigo else ZERO
            marca = tocados[a.identificador].get(item.codigo)
            if marca is None:
                marca = Classificacao.REFLEXO if item.valor != anterior else Classificacao.INALTERADO
            itens.append(
                ItemComparado(
                    item.codigo, item.descricao, anterior, item.valor, item.valor - anterior, marca
                )
            )
        for ta, td in zip(a.tributos, d.tributos, strict=True):
            itens.append(
                ItemComparado(
                    f"T.{ta.nome}",
                    ta.nome,
                    ta.valor,
                    td.valor,
                    td.valor - ta.valor,
                    Classificacao.REFLEXO if td.valor != ta.valor else Classificacao.INALTERADO,
                )
            )
        p = a.identificador
        cod_unit = memoria.calculo(
            f"{p}/ACRESCIMO_UNITARIO",
            f"{a.funcao} — acréscimo por empregado",
            d.custo_por_empregado - a.custo_por_empregado,
            Unidade.REAIS,
            f"DEPOIS:{p}/UNITARIO − ANTES:{p}/UNITARIO",
            f"DEPOIS:{p}/UNITARIO",
            f"ANTES:{p}/UNITARIO",
        )
        acrescimo_posto = (d.custo_por_empregado - a.custo_por_empregado) * a.quantidade
        cods_acrescimo.append(
            memoria.calculo(
                f"{p}/ACRESCIMO_POSTO",
                f"{a.funcao} — acréscimo mensal do posto",
                acrescimo_posto,
                Unidade.REAIS,
                f"{cod_unit} × ANTES:{p}/QTD",
                cod_unit,
                f"ANTES:{p}/QTD",
            )
        )
        comparados.append(
            PostoRepactuado(
                identificador=p,
                funcao=a.funcao,
                quantidade=a.quantidade,
                custo_por_empregado_antes=a.custo_por_empregado,
                custo_por_empregado_depois=d.custo_por_empregado,
                acrescimo_por_empregado=d.custo_por_empregado - a.custo_por_empregado,
                acrescimo_mensal=acrescimo_posto,
                itens=tuple(itens),
            )
        )

    acrescimo_mensal = sum((c.acrescimo_mensal for c in comparados), ZERO)
    cod_mensal = memoria.calculo(
        "ACRESCIMO_MENSAL",
        "Acréscimo mensal da repactuação",
        acrescimo_mensal,
        Unidade.REAIS,
        "soma dos acréscimos dos postos",
        *cods_acrescimo,
    )
    acrescimo_anual = acrescimo_mensal * DOZE
    memoria.calculo(
        "ACRESCIMO_ANUAL",
        "Acréscimo anual da repactuação",
        acrescimo_anual,
        Unidade.REAIS,
        f"{cod_mensal} × 12",
        cod_mensal,
    )
    if antes.total_mensal <= ZERO:
        raise ErroDeCalculo("A planilha vigente tem valor mensal zero: não há o que repactuar.")
    percentual = acrescimo_mensal / antes.total_mensal * CEM
    memoria.calculo(
        "PERCENTUAL",
        "Percentual de repactuação sobre o valor mensal vigente",
        percentual,
        Unidade.PERCENTUAL,
        f"{cod_mensal} ÷ ANTES:TOTAL_MENSAL",
        cod_mensal,
        "ANTES:TOTAL_MENSAL",
    )
    if acrescimo_mensal < ZERO:
        alertas.append(
            "A CCT nova reduz o custo do contrato: o resultado é negativo e não fundamenta "
            "pedido de acréscimo."
        )

    meses, retroativo = registrar_retroativo(
        memoria,
        acrescimo_mensal=cod_mensal,
        inicio=data_base_cct,
        fim=data_provavel_aditivo,
        descricao_inicio="Data-base da CCT nova (início dos efeitos financeiros)",
    )

    cod_marco = memoria.data(
        "INTERREGNO_INICIO",
        "Marco inicial do interregno (proposta ou última repactuação)",
        inicio_do_interregno,
    )
    data_minima = somar_meses(inicio_do_interregno.valor, MESES_DE_INTERREGNO)
    memoria.calculo(
        "INTERREGNO_DATA_MINIMA",
        "Data a partir da qual o interregno de 1 ano está cumprido",
        data_minima,
        Unidade.DATA,
        f"{cod_marco} + 12 meses",
        cod_marco,
    )
    interregno_cumprido = data_base_cct.valor >= data_minima
    if not interregno_cumprido:
        alertas.append(
            f"Interregno mínimo de 1 ano não cumprido: a data-base da CCT "
            f"({data_base_cct.valor:%d/%m/%Y}) é anterior a {data_minima:%d/%m/%Y}."
        )

    return ResultadoRepactuacao(
        planilha_antes=antes,
        planilha_depois=depois,
        postos=tuple(comparados),
        acrescimo_mensal=acrescimo_mensal,
        acrescimo_anual=acrescimo_anual,
        percentual=percentual,
        data_base_cct=data_base_cct.valor,
        data_provavel_aditivo=data_provavel_aditivo.valor,
        meses_retroativos=meses,
        retroativo=retroativo,
        data_minima_interregno=data_minima,
        interregno_cumprido=interregno_cumprido,
        alertas=tuple(alertas),
        memoria=memoria.linhas,
    )
