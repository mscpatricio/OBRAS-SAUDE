"""Módulo de cálculo do P3 — Dossiê de Revisão 6x1 (regra 2.3 do motor).

De onde vem cada número:
- custo mensal por empregado e quantidade de empregados de cada posto: planilha da proposta
  validada (documento + página + campo);
- jornada máxima, dias de trabalho por semana, promulgação, carência dos terceirizados e
  limite de horas extras: base curada, só o que está conferido;
- escala, postos de trabalho, trabalhadores por posto, horas e dias de cobertura, data de
  referência e os dados do cenário de horas extras: premissas do analista, com a fonte que
  ele indica (termo de referência, escala de trabalho, convenção coletiva).

Nenhuma conta é feita aqui: até a conferência "postos × trabalhadores = empregados da
planilha" é do motor.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any, ClassVar

from sqlalchemy.orm import object_session

from app.base_curada import parametros as base_curada
from app.db import models
from app.db.models import CampoExtraido, Caso, Documento
from app.dominio.enums import Escala, Produto, TipoDocumento
from app.dominio.enums import ParametroLegal as Chave
from app.motor.base import Data, ErroDeCalculo, Origem, Valor, para_json
from app.motor.dimensionamento_6x1 import (
    ESCALAS_DIMENSIONADAS,
    FaixaJornada,
    ParametrosHorasExtras,
    ParametrosJornada,
    PostoDimensionamento,
    ResultadoDimensionamento,
    calcular_dimensionamento,
)
from app.motor.serial import dimensionamento_de_json, dimensionamento_para_json
from app.servicos import calculo as comum
from app.servicos.calculo import ErroDeCalculoDoCaso, Modulo

MODULO = "dimensionamento_6x1"
FONTE_MINIMA = 10  # caracteres: "TR, item 5" já passa; uma letra solta, não


@dataclass
class GrupoDoCaso:
    """Um posto da planilha da proposta: é a unidade do dimensionamento."""

    indice: int
    identificador: str
    funcao: str
    quantidade: CampoExtraido  # empregados na planilha
    valor_por_empregado: CampoExtraido

    @property
    def chave(self) -> str:
        return str(self.indice)


@dataclass
class Leitura6x1:
    MODULO: ClassVar[str] = MODULO

    planilha: Documento
    contrato: Documento | None
    grupos: list[GrupoDoCaso]
    faixas: list[models.FaixaJornada]  # todas conferidas
    promulgacao: models.ParametroLegal | None
    carencia: models.ParametroLegal | None
    limite_horas_extras: models.ParametroLegal | None
    sugestoes: dict[str, dict[str, Any]] = field(default_factory=dict)  # do cadastro do contrato

    @property
    def documentos(self) -> list[Documento]:
        return [d for d in (self.planilha, self.contrato) if d is not None]


def _numero_tela(valor: Decimal | int | None) -> str | None:
    return format(Decimal(valor).normalize(), "f") if valor is not None else None


def ler_documentos(caso: Caso) -> Leitura6x1:
    planilha = comum._um_documento(caso, TipoDocumento.PLANILHA_PROPOSTA)
    contrato = comum._um_documento(caso, TipoDocumento.CONTRATO, obrigatorio=False)
    assert planilha is not None
    campos = comum._campos(planilha)
    estrutura = (planilha.extraido_json or {}).get("postos") or []
    if not estrutura:
        raise ErroDeCalculoDoCaso(f"A planilha da proposta ({planilha.nome_arquivo}) não tem postos extraídos.")
    grupos = []
    for p, bruto in enumerate(estrutura):
        funcao = str(bruto.get("funcao") or f"Posto {p + 1}")
        grupos.append(
            GrupoDoCaso(
                indice=p,
                identificador=f"P{p + 1:02d}",
                funcao=funcao,
                quantidade=comum._exigir(campos.get(f"postos[{p}].quantidade"), planilha, f"{funcao} · Quantidade de empregados"),
                valor_por_empregado=comum._exigir(
                    campos.get(f"postos[{p}].valor_por_empregado"), planilha, f"{funcao} · Valor mensal por empregado"
                ),
            )
        )

    db = object_session(caso)
    assert db is not None
    faixas = base_curada.faixas(db)
    aguardando = [f"jornada vigente desde {f.vigente_desde:%d/%m/%Y}" for f in faixas if f.conferido_em is None]
    salvos = base_curada.parametros(db)
    aguardando += [
        f"“{salvos[c].chave.rotulo}”"
        for c in (Chave.PROMULGACAO_JORNADA, Chave.CARENCIA_TERCEIRIZADOS_MESES, Chave.LIMITE_HORAS_EXTRAS_SEMANA)
        if c in salvos and salvos[c].conferido_em is None
    ]
    if aguardando:
        raise ErroDeCalculoDoCaso(
            "Há parâmetro de jornada cadastrado e ainda não conferido na base curada: "
            + "; ".join(aguardando)
            + ". Confira na fonte (Base curada → Jornada e parâmetros legais) antes de calcular."
        )
    if not faixas:
        raise ErroDeCalculoDoCaso(
            "Não há faixa de jornada conferida na base curada (Base curada → Jornada e parâmetros legais). "
            "O dimensionamento não usa jornada que ninguém conferiu."
        )
    promulgacao, carencia = salvos.get(Chave.PROMULGACAO_JORNADA), salvos.get(Chave.CARENCIA_TERCEIRIZADOS_MESES)
    if (promulgacao is None) != (carencia is None):
        raise ErroDeCalculoDoCaso(
            "A carência dos terceirizados exige os dois parâmetros na base curada: a data de promulgação e o prazo em meses."
        )

    sugestoes: dict[str, dict[str, Any]] = {}
    cadastro = {posto.funcao.casefold().strip(): posto for posto in (caso.contrato.postos if caso.contrato else [])}
    for grupo in grupos:
        posto = cadastro.get(grupo.funcao.casefold().strip())
        if posto is not None:
            sugestoes[grupo.chave] = {
                "escala": posto.escala.value,
                "horas": _numero_tela(posto.horas_cobertura_semana),
                "dias": _numero_tela(posto.dias_cobertura_semana),
            }
    return Leitura6x1(planilha, contrato, grupos, faixas, promulgacao, carencia, salvos.get(Chave.LIMITE_HORAS_EXTRAS_SEMANA), sugestoes)


def impressao_digital(leitura: Leitura6x1) -> str:
    da_base = [
        f"faixa:{f.id}:{f.vigente_desde}:{f.jornada_maxima_semanal}:{f.dias_trabalho_semana}:{f.fonte}:{f.conferido_em}"
        for f in leitura.faixas
    ]
    for p in (leitura.promulgacao, leitura.carencia, leitura.limite_horas_extras):
        if p is not None:
            da_base.append(f"parametro:{p.chave.value}:{p.valor_numero}:{p.valor_data}:{p.fonte}:{p.conferido_em}")
    return comum.impressao_dos_documentos(leitura.documentos, *da_base)


# ------------------------------------------------------------------ parâmetros do analista

CAMPOS_DO_GRUPO = ("escala", "postos", "trabalhadores", "horas", "dias", "hora_normal")


def parametros_propostos(leitura: Leitura6x1) -> dict[str, Any]:
    """Ponto de partida da tela. Escala e cobertura vêm do cadastro do contrato, quando a
    função bate; o resto fica em branco — quem informa é o analista, com a fonte."""
    grupos = {}
    for grupo in leitura.grupos:
        grupos[grupo.chave] = {campo: None for campo in CAMPOS_DO_GRUPO} | leitura.sugestoes.get(grupo.chave, {})
    return {
        "grupos": grupos,
        "fonte_cobertura": "",
        "data_referencia": None,
        "comparar_he": False,
        "he_adicional": None,
        "he_semanas": None,
        "he_fator": None,
        "he_fonte": "",
    }


def parametros_do_formulario(leitura: Leitura6x1, form: Any) -> dict[str, Any]:
    grupos = {}
    for grupo in leitura.grupos:
        k, nome = grupo.chave, f"{grupo.identificador} {grupo.funcao}"
        grupos[k] = {
            "escala": str(form.get(f"escala_{k}") or ""),
            "postos": comum._numero_digitado(str(form.get(f"postos_{k}") or ""), f"{nome} — postos de trabalho"),
            "trabalhadores": comum._numero_digitado(str(form.get(f"trabalhadores_{k}") or ""), f"{nome} — trabalhadores por posto"),
            "horas": comum._numero_digitado(str(form.get(f"horas_{k}") or ""), f"{nome} — horas de cobertura por semana"),
            "dias": comum._numero_digitado(str(form.get(f"dias_{k}") or ""), f"{nome} — dias de cobertura por semana"),
            "hora_normal": comum._numero_digitado(str(form.get(f"hora_normal_{k}") or ""), f"{nome} — valor da hora normal"),
        }
    return {
        "grupos": grupos,
        "fonte_cobertura": " ".join(str(form.get("fonte_cobertura") or "").split()),
        "data_referencia": comum._data_digitada(str(form.get("data_referencia") or ""), "Data de referência"),
        "comparar_he": form.get("comparar_he") is not None,
        "he_adicional": comum._numero_digitado(str(form.get("he_adicional") or ""), "Adicional de hora extra"),
        "he_semanas": comum._numero_digitado(str(form.get("he_semanas") or ""), "Semanas por mês"),
        "he_fator": comum._numero_digitado(str(form.get("he_fator") or ""), "Fator de custo da hora extra"),
        "he_fonte": " ".join(str(form.get("he_fonte") or "").split()),
    }


# ------------------------------------------------------------------ montagem da entrada do motor


def _da_base(parametro: models.ParametroLegal) -> Origem:
    return Origem.de_base_curada("parametros_legais", parametro.chave.rotulo, parametro.fonte, parametro.conferido_em)


def _parametros_jornada(leitura: Leitura6x1) -> ParametrosJornada:
    faixas = tuple(
        FaixaJornada(
            vigente_desde=f.vigente_desde,
            jornada_maxima_semanal=Valor(
                f.jornada_maxima_semanal,
                Origem.de_base_curada("faixas_jornada", f"jornada máxima semanal desde {f.vigente_desde:%d/%m/%Y}", f.fonte, f.conferido_em),
            ),
            dias_trabalho_semana=Valor(
                f.dias_trabalho_semana,
                Origem.de_base_curada("faixas_jornada", f"dias de trabalho por semana desde {f.vigente_desde:%d/%m/%Y}", f.fonte, f.conferido_em),
            ),
        )
        for f in leitura.faixas
    )
    promulgacao = carencia = None
    if leitura.promulgacao is not None and leitura.carencia is not None:
        promulgacao = Data(leitura.promulgacao.valor_data, _da_base(leitura.promulgacao))
        carencia = Valor(leitura.carencia.valor_numero, _da_base(leitura.carencia))
    return ParametrosJornada(faixas, promulgacao, carencia)


def montar_entrada(leitura: Leitura6x1, parametros: dict[str, Any], hoje: date) -> dict[str, Any]:
    planilha = leitura.planilha
    fonte = parametros.get("fonte_cobertura") or ""
    if len(fonte) < FONTE_MINIMA:
        raise ErroDeCalculoDoCaso(
            f"Informe de onde vêm os dados de cobertura dos postos (ao menos {FONTE_MINIMA} caracteres): "
            "termo de referência, contrato, escala de trabalho."
        )
    comparar = bool(parametros.get("comparar_he"))
    he_comum: dict[str, Valor] = {}
    if comparar:
        he_fonte = parametros.get("he_fonte") or ""
        if len(he_fonte) < FONTE_MINIMA:
            raise ErroDeCalculoDoCaso(f"Informe de onde vêm os dados do cenário de horas extras (ao menos {FONTE_MINIMA} caracteres).")
        if leitura.limite_horas_extras is None:
            raise ErroDeCalculoDoCaso(
                "O cenário de horas extras exige o limite semanal de horas extras conferido na base curada "
                "(Base curada → Jornada e parâmetros legais)."
            )
        for campo, nome, descricao in (
            ("he_adicional", "o adicional de hora extra (%)", "adicional de hora extra"),
            ("he_semanas", "as semanas por mês", "semanas por mês"),
            ("he_fator", "o fator de custo da hora extra", "fator de custo da hora extra"),
        ):
            if parametros.get(campo) is None:
                raise ErroDeCalculoDoCaso(f"Cenário de horas extras: informe {nome}.")
            he_comum[campo] = comum._premissa(parametros[campo], f"{descricao}, informado pelo analista — fonte: {he_fonte}")

    try:
        postos = []
        for grupo in leitura.grupos:
            p = (parametros.get("grupos") or {}).get(grupo.chave) or {}
            nome = f"{grupo.identificador} ({grupo.funcao})"
            try:
                escala = Escala(p.get("escala"))
            except ValueError:
                raise ErroDeCalculoDoCaso(f"{nome}: escolha a escala do posto.") from None
            premissas = {}
            for campo, rotulo in (
                ("postos", "postos de trabalho"),
                ("trabalhadores", "trabalhadores por posto"),
                ("horas", "horas de cobertura por semana"),
                ("dias", "dias de cobertura por semana"),
            ):
                if p.get(campo) is None:
                    raise ErroDeCalculoDoCaso(f"{nome}: informe {rotulo}.")
                premissas[campo] = comum._premissa(p[campo], f"{grupo.funcao}: {rotulo}, informado pelo analista — fonte: {fonte}")
            horas_extras = None
            if comparar and escala in ESCALAS_DIMENSIONADAS:
                if p.get("hora_normal") is None:
                    raise ErroDeCalculoDoCaso(f"{nome}: informe o valor da hora normal para o cenário de horas extras.")
                horas_extras = ParametrosHorasExtras(
                    valor_hora_normal=comum._premissa(
                        p["hora_normal"], f"{grupo.funcao}: valor da hora normal, informado pelo analista — fonte: {parametros['he_fonte']}"
                    ),
                    adicional_percentual=he_comum["he_adicional"],
                    semanas_por_mes=he_comum["he_semanas"],
                    fator_de_custo=he_comum["he_fator"],
                    limite_semanal_por_trabalhador=Valor(leitura.limite_horas_extras.valor_numero, _da_base(leitura.limite_horas_extras)),
                )
            postos.append(
                PostoDimensionamento(
                    identificador=grupo.identificador,
                    funcao=grupo.funcao,
                    escala=escala,
                    quantidade_postos=premissas["postos"],
                    trabalhadores_por_posto=premissas["trabalhadores"],
                    horas_cobertura_semana=premissas["horas"],
                    dias_cobertura_semana=premissas["dias"],
                    custo_mensal_por_empregado=comum._valor(grupo.valor_por_empregado, planilha),
                    horas_extras=horas_extras,
                    empregados_na_planilha=comum._valor(grupo.quantidade, planilha),
                )
            )
        referencia = parametros.get("data_referencia")
        if not referencia:
            raise ErroDeCalculoDoCaso("Informe a data de referência do dimensionamento.")
        dia = date.fromisoformat(referencia)
        return {
            "postos": postos,
            "parametros": _parametros_jornada(leitura),
            "data_referencia": Data(dia, Origem.de_premissa(f"data de referência do dimensionamento, informada pelo analista: {dia:%d/%m/%Y}")),
        }
    except ErroDeCalculo as erro:
        raise ErroDeCalculoDoCaso(str(erro)) from erro


# ------------------------------------------------------------------ saída gravada


def saida_para_json(r: ResultadoDimensionamento, conferencia: list[dict[str, str]]) -> dict[str, Any]:
    return {
        "resumo": {
            "acrescimo_mensal": para_json(r.acrescimo_mensal),
            "acrescimo_anual": para_json(r.acrescimo_anual),
            "percentual": para_json(r.percentual),
            "custo_mensal_antes": para_json(r.custo_mensal_antes),
            "custo_mensal_depois": para_json(r.custo_mensal_depois),
            "trabalhadores_antes": para_json(r.trabalhadores_antes),
            "trabalhadores_depois": para_json(r.trabalhadores_depois),
            "acrescimo_trabalhadores": para_json(r.acrescimo_trabalhadores),
            "data_referencia": para_json(r.data_referencia),
            "jornada_maxima_semanal": para_json(r.jornada_maxima_semanal),
            "dias_trabalho_semana": para_json(r.dias_trabalho_semana),
            "exigivel_desde": para_json(r.exigivel_desde),
        },
        "linhas": para_json(r.linhas),
        "alertas": list(r.alertas),
        "conferencia": conferencia,
        "memoria": comum.memoria_para_json(r.memoria),
    }


def pendencias(saida: dict[str, Any]) -> list[str]:
    if Decimal(saida["resumo"]["acrescimo_mensal"]) <= 0:
        return ["O resultado não é um acréscimo: nenhum posto tem impacto na data de referência, e não há o que pedir."]
    return []


DIMENSIONAMENTO = Modulo(
    nome=MODULO,
    sufixo="6x1",
    produto=Produto.P3,
    titulo="Dossiê de revisão 6x1",
    titulo_requerimento="Requerimento de revisão contratual",
    secao_demonstrativo="Dimensionamento dos postos — antes × depois",
    descricao_planilha="Dimensionamento dos postos com fórmulas (antes × depois).",
    anexos_obrigatorios=(TipoDocumento.CONTRATO, TipoDocumento.PLANILHA_PROPOSTA),
    # A escala de trabalho traz nomes de empregados: fica no caso, não vai para o dossiê (LGPD)
    tipos_de_anexo=(TipoDocumento.CONTRATO, TipoDocumento.ADITIVO, TipoDocumento.PLANILHA_PROPOSTA),
    ler=ler_documentos,
    impressao=impressao_digital,
    propor=parametros_propostos,
    do_formulario=parametros_do_formulario,
    montar=montar_entrada,
    rodar=calcular_dimensionamento,
    para_json=dimensionamento_para_json,
    de_json=dimensionamento_de_json,
    saida=saida_para_json,
    conferir=lambda leitura, resultado: [],
    pendencias=pendencias,
    pedido=lambda r: (r.acrescimo_mensal, r.acrescimo_anual),
)
