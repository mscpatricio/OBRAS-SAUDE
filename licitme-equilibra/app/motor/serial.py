"""Ida e volta das entradas da repactuação para JSON (`calculos.entrada_json`).

Guardar a entrada inteira — cada número com a sua origem — permite refazer o cálculo depois,
com o mesmo motor, e conferir que o resultado gravado não foi alterado. Também é dela que os
entregáveis (planilha com fórmulas, memória de cálculo) são montados.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from app.motor.base import Data, ErroDeCalculo, Origem, TipoOrigem, Valor, para_json
from app.motor.planilha_in05 import Item, PostoPlanilha, TributoPlanilha
from app.motor.repactuacao import Alteracao


def _origem(d: dict[str, Any]) -> Origem:
    return Origem(
        tipo=TipoOrigem(d["tipo"]),
        documento=d.get("documento"),
        pagina=d.get("pagina"),
        campo=d.get("campo"),
        tabela=d.get("tabela"),
        chave=d.get("chave"),
        fonte=d.get("fonte"),
        conferido_em=date.fromisoformat(d["conferido_em"]) if d.get("conferido_em") else None,
        formula=d.get("formula"),
        operandos=tuple(d.get("operandos") or ()),
        descricao=d.get("descricao"),
    )


def _valor(d: dict[str, Any] | None) -> Valor | None:
    return None if d is None else Valor(Decimal(d["valor"]), _origem(d["origem"]))


def _data(d: dict[str, Any]) -> Data:
    return Data(date.fromisoformat(d["valor"]), _origem(d["origem"]))


def _obrigatorio(d: dict[str, Any] | None, nome: str) -> Valor:
    valor = _valor(d)
    if valor is None:
        raise ErroDeCalculo(f"Entrada gravada sem {nome}.")
    return valor


def _item(d: dict[str, Any]) -> Item:
    return Item(
        codigo=d["codigo"],
        grupo=d["grupo"],
        descricao=d["descricao"],
        valor=_valor(d.get("valor")),
        percentual=_valor(d.get("percentual")),
        base=tuple(d.get("base") or ()),
        chave=d.get("chave"),
        piso_zero=bool(d.get("piso_zero")),
        multiplicador=_valor(d.get("multiplicador")),
    )


def _posto(d: dict[str, Any]) -> PostoPlanilha:
    return PostoPlanilha(
        identificador=d["identificador"],
        funcao=d["funcao"],
        quantidade=_obrigatorio(d["quantidade"], "a quantidade do posto"),
        itens=tuple(_item(i) for i in d["itens"]),
        tributos=tuple(TributoPlanilha(t["nome"], _obrigatorio(t["aliquota"], "a alíquota")) for t in d["tributos"]),
        valor_contratado_por_empregado=_valor(d.get("valor_contratado_por_empregado")),
    )


def _alteracao(d: dict[str, Any]) -> Alteracao:
    return Alteracao(
        chave=d["chave"],
        valor=_valor(d.get("valor")),
        percentual=_valor(d.get("percentual")),
        funcoes=tuple(d.get("funcoes") or ()),
        quantidade=_valor(d.get("quantidade")),
    )


def repactuacao_para_json(**entrada: Any) -> dict[str, Any]:
    """Os argumentos de `calcular_repactuacao`, prontos para gravar."""
    return para_json(entrada)


def repactuacao_de_json(d: dict[str, Any]) -> dict[str, Any]:
    """O inverso: devolve os argumentos de `calcular_repactuacao`."""
    try:
        return {
            "postos": [_posto(p) for p in d["postos"]],
            "alteracoes": [_alteracao(a) for a in d["alteracoes"]],
            "data_base_cct": _data(d["data_base_cct"]),
            "data_provavel_aditivo": _data(d["data_provavel_aditivo"]),
            "inicio_do_interregno": _data(d["inicio_do_interregno"]),
        }
    except (KeyError, TypeError, ValueError, ArithmeticError) as erro:
        raise ErroDeCalculo(f"Entrada de cálculo gravada em formato inválido: {erro!r}.") from erro
