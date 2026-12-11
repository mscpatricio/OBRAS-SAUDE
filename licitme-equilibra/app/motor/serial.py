"""Ida e volta das entradas do motor para JSON (`calculos.entrada_json`): repactuação,
dimensionamento 6x1, tributário e reajuste por índice.

Guardar a entrada inteira — cada número com a sua origem — permite refazer o cálculo depois,
com o mesmo motor, e conferir que o resultado gravado não foi alterado. Também é dela que os
entregáveis (planilha com fórmulas, memória de cálculo) são montados.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from app.dominio.enums import Escala, NomeIndice, Tributo
from app.motor.base import Data, ErroDeCalculo, Origem, TipoOrigem, Valor, para_json
from app.motor.dimensionamento_6x1 import FaixaJornada, ParametrosHorasExtras, ParametrosJornada, PostoDimensionamento
from app.motor.planilha_in05 import Item, PostoPlanilha, TributoPlanilha
from app.motor.reajuste import PontoIndice
from app.motor.repactuacao import Alteracao
from app.motor.tributario import AliquotaAno, AliquotaPlanilha, Componente, Natureza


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


# ------------------------------------------------------------------ dimensionamento 6x1


def _horas_extras(d: dict[str, Any] | None) -> ParametrosHorasExtras | None:
    if d is None:
        return None
    return ParametrosHorasExtras(
        valor_hora_normal=_obrigatorio(d["valor_hora_normal"], "o valor da hora normal"),
        adicional_percentual=_obrigatorio(d["adicional_percentual"], "o adicional de hora extra"),
        semanas_por_mes=_obrigatorio(d["semanas_por_mes"], "as semanas por mês"),
        fator_de_custo=_obrigatorio(d["fator_de_custo"], "o fator de custo"),
        limite_semanal_por_trabalhador=_obrigatorio(d["limite_semanal_por_trabalhador"], "o limite de horas extras"),
    )


def _posto_dimensionado(d: dict[str, Any]) -> PostoDimensionamento:
    return PostoDimensionamento(
        identificador=d["identificador"],
        funcao=d["funcao"],
        escala=Escala(d["escala"]),
        quantidade_postos=_obrigatorio(d["quantidade_postos"], "a quantidade de postos"),
        trabalhadores_por_posto=_obrigatorio(d["trabalhadores_por_posto"], "os trabalhadores por posto"),
        horas_cobertura_semana=_obrigatorio(d["horas_cobertura_semana"], "as horas de cobertura"),
        dias_cobertura_semana=_obrigatorio(d["dias_cobertura_semana"], "os dias de cobertura"),
        custo_mensal_por_empregado=_obrigatorio(d["custo_mensal_por_empregado"], "o custo por empregado"),
        horas_extras=_horas_extras(d.get("horas_extras")),
        empregados_na_planilha=_valor(d.get("empregados_na_planilha")),
    )


def _parametros_jornada(d: dict[str, Any]) -> ParametrosJornada:
    return ParametrosJornada(
        faixas=tuple(
            FaixaJornada(
                vigente_desde=date.fromisoformat(f["vigente_desde"]),
                jornada_maxima_semanal=_obrigatorio(f["jornada_maxima_semanal"], "a jornada máxima"),
                dias_trabalho_semana=_obrigatorio(f["dias_trabalho_semana"], "os dias de trabalho"),
            )
            for f in d["faixas"]
        ),
        data_promulgacao=_data(d["data_promulgacao"]) if d.get("data_promulgacao") else None,
        carencia_terceirizados_meses=_valor(d.get("carencia_terceirizados_meses")),
    )


def dimensionamento_para_json(**entrada: Any) -> dict[str, Any]:
    """Os argumentos de `calcular_dimensionamento`, prontos para gravar."""
    return para_json(entrada)


def dimensionamento_de_json(d: dict[str, Any]) -> dict[str, Any]:
    try:
        return {
            "postos": [_posto_dimensionado(p) for p in d["postos"]],
            "parametros": _parametros_jornada(d["parametros"]),
            "data_referencia": _data(d["data_referencia"]),
        }
    except (KeyError, TypeError, ValueError, ArithmeticError) as erro:
        raise ErroDeCalculo(f"Entrada de cálculo gravada em formato inválido: {erro!r}.") from erro


# ------------------------------------------------------------------ tributário


def tributario_para_json(**entrada: Any) -> dict[str, Any]:
    """Os argumentos de `calcular_tributario`, prontos para gravar."""
    return para_json(entrada)


def tributario_de_json(d: dict[str, Any]) -> dict[str, Any]:
    try:
        return {
            "base": _obrigatorio(d["base"], "a base"),
            "aliquotas_da_planilha": [
                AliquotaPlanilha(Tributo(a["tributo"]), _obrigatorio(a["aliquota"], "a alíquota da planilha"))
                for a in d["aliquotas_da_planilha"]
            ],
            "tabela": [
                AliquotaAno(Tributo(a["tributo"]), int(a["ano"]), _obrigatorio(a["aliquota"], "a alíquota do ano")) for a in d["tabela"]
            ],
            "ano_referencia": int(d["ano_referencia"]),
            "componentes": [
                Componente(c["descricao"], _obrigatorio(c["valor"], "o valor do componente"), Natureza(c["natureza"]), _valor(c.get("quantidade")))
                for c in d["componentes"]
            ],
        }
    except (KeyError, TypeError, ValueError, ArithmeticError) as erro:
        raise ErroDeCalculo(f"Entrada de cálculo gravada em formato inválido: {erro!r}.") from erro


def reajuste_para_json(**entrada: Any) -> dict[str, Any]:
    """Os argumentos de `calcular_reajuste`, prontos para gravar."""
    return para_json(entrada)


def _ponto(d: dict[str, Any]) -> PontoIndice:
    return PontoIndice(NomeIndice(d["nome"]), date.fromisoformat(d["competencia"]), _obrigatorio(d["numero"], "o número-índice"))


def reajuste_de_json(d: dict[str, Any]) -> dict[str, Any]:
    try:
        return {
            "valor_atual": _obrigatorio(d["valor_atual"], "o valor atual"),
            "indice_inicial": _ponto(d["indice_inicial"]),
            "indice_final": _ponto(d["indice_final"]),
            "data_base": _data(d["data_base"]),
            "inicio_dos_efeitos": _data(d["inicio_dos_efeitos"]),
            "data_provavel_aditivo": _data(d["data_provavel_aditivo"]),
        }
    except (KeyError, TypeError, ValueError, ArithmeticError) as erro:
        raise ErroDeCalculo(f"Entrada de cálculo gravada em formato inválido: {erro!r}.") from erro
