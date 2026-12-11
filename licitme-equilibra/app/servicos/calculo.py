"""Etapa CALCULANDO: dos campos validados ao motor de cálculo.

Nenhuma conta é feita aqui. Para cada produto com dossiê, um "módulo" só:
1. lê os campos já validados dos documentos do caso (e, no 6x1 e no tributário, os parâmetros
   conferidos da base curada);
2. junta a eles os parâmetros que o analista confirma na tela;
3. entrega tudo ao motor, cada número com a sua origem (documento + página + campo, base
   curada ou premissa do analista), e grava a entrada e a saída em `calculos`.

Este arquivo tem a parte comum (calcular, refazer, pendências, concluir) e o módulo da
repactuação (P2). Os módulos do 6x1 (P3) e do tributário (P4) estão em `calculo_6x1.py` e
`calculo_tributario.py`; `modulo_do_produto` escolhe entre eles.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from functools import cache
from typing import Any, ClassVar

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Calculo, CampoExtraido, Caso, Documento, Usuario
from app.dominio.enums import Perfil, Produto, StatusCaso, StatusDocumento, TipoDado, TipoDocumento, TipoTexto
from app.dominio.validadores import decimal_br
from app.motor import VERSAO_MOTOR
from app.motor.base import (
    Data,
    ErroDeCalculo,
    LinhaMemoria,
    Origem,
    Valor,
    arredondar,
    formatar_numero,
    para_json,
)
from app.motor.incidencia import (
    FIXO,
    FIXO_MAIS_PERCENTUAL,
    FORMAS,
    PERCENTUAL,
    Incidencia,
    RubricaLida,
    codigos_das_rubricas,
    propor_incidencias,
)
from app.motor.planilha_in05 import Item, PostoPlanilha, TributoPlanilha
from app.motor.repactuacao import Alteracao, ResultadoRepactuacao, calcular_repactuacao
from app.motor.serial import repactuacao_de_json, repactuacao_para_json
from app.servicos import eventos
from app.servicos.casos import CasoSuspenso, ErroDeCaso, impedimentos_do_caso, mudar_status

MODULO = "repactuacao"
CENTAVO = Decimal("0.01")
ROTULOS_FORMA = {
    FIXO: "Valor fixo",
    PERCENTUAL: "Percentual sobre a base",
    FIXO_MAIS_PERCENTUAL: "Parcela fixa + percentual sobre a base",
}


class ErroDeCalculoDoCaso(ErroDeCaso):
    """O cálculo não pode ser feito; a mensagem diz ao analista o que resolver."""


# ------------------------------------------------------------------ leitura dos documentos


@dataclass
class RubricaDoCaso:
    posto: int
    indice: int
    codigo: str
    grupo: str
    descricao: str
    valor: CampoExtraido
    percentual: CampoExtraido | None

    @property
    def chave(self) -> str:
        """Identifica a rubrica nos parâmetros e nos campos do formulário."""
        return f"{self.posto}_{self.indice}"


@dataclass
class PostoDoCaso:
    indice: int
    identificador: str
    funcao: str
    quantidade: CampoExtraido
    rubricas: list[RubricaDoCaso]
    tributos: list[tuple[str, CampoExtraido]]
    valor_por_empregado: CampoExtraido | None


@dataclass
class Leitura:
    MODULO: ClassVar[str] = MODULO

    planilha: Documento
    cct: Documento
    contrato: Documento | None
    postos: list[PostoDoCaso]
    opcoes_cct: list[CampoExtraido]  # valores e percentuais da CCT que podem alterar rubricas
    data_base_cct: CampoExtraido
    data_orcamento: CampoExtraido | None
    incidencias: dict[str, Incidencia] = field(default_factory=dict)

    @property
    def rubricas(self) -> list[RubricaDoCaso]:
        return [r for p in self.postos for r in p.rubricas]

    @property
    def documentos(self) -> list[Documento]:
        return [d for d in (self.planilha, self.cct, self.contrato) if d is not None]


def _um_documento(caso: Caso, tipo: TipoDocumento, obrigatorio: bool = True) -> Documento | None:
    docs = [d for d in caso.documentos if d.tipo is tipo]
    validados = [d for d in docs if d.status is StatusDocumento.VALIDADO]
    if len(docs) > 1:
        raise ErroDeCalculoDoCaso(
            f"Há {len(docs)} documentos do tipo “{tipo.rotulo}” no caso. O cálculo usa um só: "
            "remova os demais na etapa de documentos."
        )
    if not validados:
        if obrigatorio:
            raise ErroDeCalculoDoCaso(f"Falta no caso, validado, o documento “{tipo.rotulo}”.")
        return None
    return validados[0]


def _campos(doc: Documento) -> dict[str, CampoExtraido]:
    return {c.campo: c for c in doc.campos}


def _exigir(campo: CampoExtraido | None, doc: Documento, nome: str) -> CampoExtraido:
    if campo is None or campo.valor is None:
        raise ErroDeCalculoDoCaso(f"{doc.tipo.rotulo} ({doc.nome_arquivo}): falta o campo “{nome}”.")
    if campo.pendente:
        raise ErroDeCalculoDoCaso(f"{doc.tipo.rotulo} ({doc.nome_arquivo}): o campo “{nome}” ainda não foi validado.")
    return campo


def _com_valor(campo: CampoExtraido | None) -> CampoExtraido | None:
    return campo if campo is not None and campo.valor is not None and not campo.pendente else None


def _ler_repactuacao(caso: Caso) -> Leitura:
    """Reúne o que o cálculo da repactuação usa. Levanta `ErroDeCalculoDoCaso` se faltar algo."""
    planilha = _um_documento(caso, TipoDocumento.PLANILHA_PROPOSTA)
    cct = _um_documento(caso, TipoDocumento.CCT)
    contrato = _um_documento(caso, TipoDocumento.CONTRATO, obrigatorio=False)
    assert planilha is not None and cct is not None

    campos = _campos(planilha)
    estrutura = (planilha.extraido_json or {}).get("postos") or []
    if not estrutura:
        raise ErroDeCalculoDoCaso(f"A planilha da proposta ({planilha.nome_arquivo}) não tem postos extraídos.")
    postos: list[PostoDoCaso] = []
    for p, bruto in enumerate(estrutura):
        rota = f"postos[{p}]"
        funcao = str(bruto.get("funcao") or f"Posto {p + 1}")
        linhas = bruto.get("rubricas") or []
        if not linhas:
            raise ErroDeCalculoDoCaso(f"Posto {p + 1} ({funcao}): a planilha não tem rubricas extraídas.")
        codigos = codigos_das_rubricas([str(linha.get("grupo")) for linha in linhas])
        rubricas = [
            RubricaDoCaso(
                posto=p,
                indice=i,
                codigo=codigos[i],
                grupo=str(linha.get("grupo")),
                descricao=str(linha.get("descricao") or codigos[i]),
                valor=_exigir(campos.get(f"{rota}.rubricas[{i}].valor"), planilha, f"{funcao} · {linha.get('descricao')} — Valor"),
                percentual=_com_valor(campos.get(f"{rota}.rubricas[{i}].percentual")),
            )
            for i, linha in enumerate(linhas)
        ]
        tributos = [
            (
                str(t.get("nome") or f"Tributo {j + 1}"),
                _exigir(campos.get(f"{rota}.tributos[{j}].aliquota"), planilha, f"{funcao} · Tributo {t.get('nome')} — Alíquota"),
            )
            for j, t in enumerate(bruto.get("tributos") or [])
        ]
        postos.append(
            PostoDoCaso(
                indice=p,
                identificador=f"P{p + 1:02d}",
                funcao=funcao,
                quantidade=_exigir(campos.get(f"{rota}.quantidade"), planilha, f"{funcao} · Quantidade de empregados"),
                rubricas=rubricas,
                tributos=tributos,
                valor_por_empregado=_com_valor(campos.get(f"{rota}.valor_por_empregado")),
            )
        )

    da_cct = _campos(cct)
    opcoes = [
        c
        for c in cct.campos
        if c.tipo_dado in (TipoDado.DINHEIRO, TipoDado.PERCENTUAL) and c.valor is not None and not c.pendente
    ]
    data_orcamento = _com_valor(_campos(contrato).get("data_orcamento_estimado")) if contrato else None
    leitura = Leitura(
        planilha=planilha,
        cct=cct,
        contrato=contrato,
        postos=postos,
        opcoes_cct=opcoes,
        data_base_cct=_exigir(da_cct.get("data_base"), cct, "Data-base"),
        data_orcamento=data_orcamento,
    )
    for posto in postos:
        try:
            propostas = propor_incidencias([_rubrica_lida(leitura, r) for r in posto.rubricas])
        except ErroDeCalculo as erro:
            raise ErroDeCalculoDoCaso(f"Posto {posto.indice + 1} ({posto.funcao}): {erro}") from erro
        for rubrica, incidencia in zip(posto.rubricas, propostas, strict=True):
            leitura.incidencias[rubrica.chave] = incidencia
    return leitura


def impressao_dos_documentos(documentos: list[Documento], *da_base_curada: str) -> str:
    """Muda se qualquer campo usado no cálculo mudar: é como se sabe que um cálculo ficou velho.
    `da_base_curada` são os parâmetros da base usados pelo módulo, já em texto."""
    h = hashlib.sha256()
    for doc in documentos:
        h.update(f"{doc.id}:{doc.hash_sha256}\n".encode())
        for campo in doc.campos:
            h.update(f"{campo.campo}={campo.valor}|{campo.pagina}\n".encode())
    for linha in da_base_curada:
        h.update(f"base:{linha}\n".encode())
    return h.hexdigest()


def _impressao_repactuacao(leitura: Leitura) -> str:
    return impressao_dos_documentos(leitura.documentos)


# ------------------------------------------------------------------ número com origem


def _origem(campo: CampoExtraido, doc: Documento) -> Origem:
    rotulo = f"{campo.grupo}: {campo.rotulo}" if campo.grupo else campo.rotulo
    if campo.pagina:
        return Origem.de_documento(doc.nome_arquivo, campo.pagina, rotulo)
    # Valor digitado pelo analista na validação, sem página: aparece como premissa, não como
    # dado de documento — a memória não afirma uma página que ninguém indicou.
    return Origem.de_premissa(f"{rotulo} — informado pelo analista na validação de {doc.nome_arquivo}, sem página indicada")


def _decimal(campo: CampoExtraido, doc: Documento) -> Decimal:
    try:
        return Decimal(campo.valor or "")
    except InvalidOperation:
        raise ErroDeCalculoDoCaso(f"{doc.nome_arquivo}: o campo “{campo.rotulo}” não é um número ({campo.valor!r}).") from None


def _valor(campo: CampoExtraido, doc: Documento) -> Valor:
    return Valor(_decimal(campo, doc), _origem(campo, doc))


def _data(campo: CampoExtraido, doc: Documento) -> Data:
    try:
        dia = date.fromisoformat(campo.valor or "")
    except ValueError:
        raise ErroDeCalculoDoCaso(f"{doc.nome_arquivo}: o campo “{campo.rotulo}” não é uma data ({campo.valor!r}).") from None
    return Data(dia, _origem(campo, doc))


def _rubrica_lida(leitura: Leitura, r: RubricaDoCaso) -> RubricaLida:
    doc = leitura.planilha
    return RubricaLida(r.codigo, r.grupo, r.descricao, _valor(r.valor, doc), _valor(r.percentual, doc) if r.percentual else None)


# ------------------------------------------------------------------ parâmetros do analista


def _propor_repactuacao(leitura: Leitura) -> dict[str, Any]:
    """Ponto de partida da tela: a forma de cálculo de cada rubrica proposta pelo motor.
    O que a CCT altera e as datas ficam em branco — quem diz é o analista."""
    itens = {
        r.chave: {
            "forma": leitura.incidencias[r.chave].forma,
            "base": list(leitura.incidencias[r.chave].base),
            "parcela_fixa": None,
            "piso_zero": False,
            "cct_campo": None,
            "cct_quantidade": None,
        }
        for r in leitura.rubricas
    }
    return {
        "itens": itens,
        "data_provavel_aditivo": None,
        "interregno_fonte": "contrato" if leitura.data_orcamento else "premissa",
        "interregno_data": None,
        "interregno_descricao": "",
    }


def _numero_digitado(texto: str, nome: str) -> str | None:
    texto = " ".join((texto or "").split())
    if not texto:
        return None
    try:
        return format(decimal_br(texto.replace("R$", "").strip()), "f")
    except (InvalidOperation, ValueError):
        raise ErroDeCalculoDoCaso(f"{nome}: “{texto}” não é um número. Exemplo aceito: 220,00.") from None


def _data_digitada(texto: str, nome: str) -> str | None:
    texto = (texto or "").strip()
    if not texto:
        return None
    try:
        return date.fromisoformat(texto).isoformat()
    except ValueError:
        raise ErroDeCalculoDoCaso(f"{nome}: data inválida.") from None


def _formulario_repactuacao(leitura: Leitura, form: Any) -> dict[str, Any]:
    """Lê o formulário da tela de cálculo. Só troca de formato; a validação de regra é do `calcular`."""
    itens: dict[str, Any] = {}
    for r in leitura.rubricas:
        k = r.chave
        nome = f"{r.codigo} {r.descricao}"
        cct_campo = str(form.get(f"cct_{k}") or "")
        itens[k] = {
            "forma": str(form.get(f"forma_{k}") or FIXO),
            "base": [b for b in str(form.get(f"base_{k}") or "").split("+") if b],
            "parcela_fixa": _numero_digitado(str(form.get(f"fixa_{k}") or ""), f"{nome} — parcela fixa"),
            "piso_zero": form.get(f"piso_{k}") is not None,
            "cct_campo": int(cct_campo) if cct_campo.isdigit() else None,
            "cct_quantidade": _numero_digitado(str(form.get(f"qtd_{k}") or ""), f"{nome} — quantidade por mês"),
        }
    return {
        "itens": itens,
        "data_provavel_aditivo": _data_digitada(str(form.get("data_provavel_aditivo") or ""), "Data provável do aditivo"),
        "interregno_fonte": str(form.get("interregno_fonte") or "premissa"),
        "interregno_data": _data_digitada(str(form.get("interregno_data") or ""), "Marco inicial do interregno"),
        "interregno_descricao": " ".join(str(form.get("interregno_descricao") or "").split()),
    }


# ------------------------------------------------------------------ montagem da entrada do motor


def _premissa(valor: str, descricao: str) -> Valor:
    return Valor(Decimal(valor), Origem.de_premissa(descricao))


def _montar_repactuacao(leitura: Leitura, parametros: dict[str, Any], hoje: date) -> dict[str, Any]:
    """Transforma campos validados + parâmetros do analista nos argumentos do motor."""
    planilha, cct = leitura.planilha, leitura.cct
    opcoes = {c.id: c for c in leitura.opcoes_cct}
    postos: list[PostoPlanilha] = []
    alteracoes: list[Alteracao] = []
    try:
        for posto in leitura.postos:
            itens: list[Item] = []
            for r in posto.rubricas:
                p = parametros["itens"].get(r.chave) or {}
                nome = f"Posto {posto.indice + 1}, {r.codigo} {r.descricao}"
                forma = p.get("forma")
                if forma not in FORMAS:
                    raise ErroDeCalculoDoCaso(f"{nome}: escolha a forma de cálculo.")
                incidencia = leitura.incidencias[r.chave]
                base = tuple(p.get("base") or ())
                chave = f"{posto.identificador}.{r.codigo}"
                valor = percentual = None
                if forma == FIXO:
                    valor = _valor(r.valor, planilha)
                    base = ()
                else:
                    if r.percentual is None:
                        raise ErroDeCalculoDoCaso(f"{nome}: a planilha não traz percentual para esta rubrica.")
                    if base not in incidencia.candidatas:
                        raise ErroDeCalculoDoCaso(f"{nome}: escolha a base de incidência do percentual.")
                    percentual = _valor(r.percentual, planilha)
                    if forma == FIXO_MAIS_PERCENTUAL:
                        if p.get("parcela_fixa") is None:
                            raise ErroDeCalculoDoCaso(f"{nome}: informe a parcela fixa.")
                        valor = _premissa(
                            p["parcela_fixa"],
                            f"parcela fixa de “{r.descricao}”, informada pelo analista a partir de {planilha.nome_arquivo}",
                        )
                itens.append(
                    Item(
                        codigo=r.codigo,
                        grupo=r.grupo,
                        descricao=r.descricao,
                        valor=valor,
                        percentual=percentual,
                        base=base,
                        chave=chave,
                        piso_zero=bool(p.get("piso_zero")) and forma == FIXO_MAIS_PERCENTUAL,
                    )
                )
                if p.get("cct_campo") is not None:
                    campo = opcoes.get(p["cct_campo"])
                    if campo is None:
                        raise ErroDeCalculoDoCaso(f"{nome}: o campo da CCT escolhido não existe mais. Escolha de novo.")
                    quantidade = None
                    if campo.tipo_dado is TipoDado.DINHEIRO:
                        if forma == PERCENTUAL:
                            raise ErroDeCalculoDoCaso(f"{nome}: a rubrica é só percentual; a CCT não pode trocá-la por um valor em reais.")
                        if p.get("cct_quantidade") is not None:
                            quantidade = _premissa(
                                p["cct_quantidade"],
                                f"quantidade por mês de “{r.descricao}”, informada pelo analista",
                            )
                        alteracoes.append(Alteracao(chave, valor=_valor(campo, cct), quantidade=quantidade))
                    else:
                        if forma == FIXO:
                            raise ErroDeCalculoDoCaso(f"{nome}: a rubrica é de valor fixo; a CCT não pode trocá-la por um percentual.")
                        if p.get("cct_quantidade") is not None:
                            raise ErroDeCalculoDoCaso(f"{nome}: quantidade por mês só se aplica a valor em reais.")
                        alteracoes.append(Alteracao(chave, percentual=_valor(campo, cct)))
                elif p.get("cct_quantidade") is not None:
                    raise ErroDeCalculoDoCaso(f"{nome}: quantidade por mês informada sem o campo da CCT.")
            postos.append(
                PostoPlanilha(
                    identificador=posto.identificador,
                    funcao=posto.funcao,
                    quantidade=_valor(posto.quantidade, planilha),
                    itens=tuple(itens),
                    tributos=tuple(TributoPlanilha(nome, _valor(aliquota, planilha)) for nome, aliquota in posto.tributos),
                    valor_contratado_por_empregado=(
                        _valor(posto.valor_por_empregado, planilha) if posto.valor_por_empregado else None
                    ),
                )
            )
        if not alteracoes:
            raise ErroDeCalculoDoCaso("Indique ao menos uma rubrica alterada pela CCT nova.")

        aditivo = parametros.get("data_provavel_aditivo")
        if not aditivo:
            raise ErroDeCalculoDoCaso("Informe a data provável do aditivo.")
        dia_aditivo = date.fromisoformat(aditivo)
        if dia_aditivo < hoje:
            raise ErroDeCalculoDoCaso("A data provável do aditivo não pode estar no passado.")
        data_aditivo = Data(dia_aditivo, Origem.de_premissa(f"data provável do aditivo, informada pelo analista: {dia_aditivo:%d/%m/%Y}"))

        if parametros.get("interregno_fonte") == "contrato":
            if leitura.data_orcamento is None or leitura.contrato is None:
                raise ErroDeCalculoDoCaso("O contrato do caso não traz a data do orçamento estimado: informe o marco do interregno.")
            interregno = _data(leitura.data_orcamento, leitura.contrato)
        else:
            marco, descricao = parametros.get("interregno_data"), parametros.get("interregno_descricao") or ""
            if not marco or len(descricao) < 10:
                raise ErroDeCalculoDoCaso("Informe a data do marco inicial do interregno e de onde ela vem (ao menos 10 caracteres).")
            interregno = Data(date.fromisoformat(marco), Origem.de_premissa(f"marco inicial do interregno, informado pelo analista: {descricao}"))

        return {
            "postos": postos,
            "alteracoes": alteracoes,
            "data_base_cct": _data(leitura.data_base_cct, cct),
            "data_provavel_aditivo": data_aditivo,
            "inicio_do_interregno": interregno,
        }
    except ErroDeCalculo as erro:
        raise ErroDeCalculoDoCaso(str(erro)) from erro


# ------------------------------------------------------------------ saída gravada


def memoria_para_json(linhas: tuple[LinhaMemoria, ...]) -> list[dict[str, Any]]:
    return [
        {
            "codigo": linha.codigo,
            "descricao": linha.descricao,
            "valor": para_json(linha.valor),
            "exibido": formatar_numero(linha),
            "unidade": linha.unidade.value,
            "origem": {**para_json(linha.origem), "texto": linha.origem.descrever()},
        }
        for linha in linhas
    ]


def saida_para_json(r: ResultadoRepactuacao, conferencia: list[dict[str, str]]) -> dict[str, Any]:
    postos = []
    for comparado, antes, depois in zip(r.postos, r.planilha_antes.postos, r.planilha_depois.postos, strict=True):
        postos.append(
            {
                **para_json(comparado),
                "custo_mensal_antes": para_json(antes.custo_mensal),
                "custo_mensal_depois": para_json(depois.custo_mensal),
                "diferenca_para_contratado": para_json(antes.diferenca_para_contratado),
            }
        )
    return {
        "resumo": {
            "acrescimo_mensal": para_json(r.acrescimo_mensal),
            "acrescimo_anual": para_json(r.acrescimo_anual),
            "percentual": para_json(r.percentual),
            "retroativo": para_json(r.retroativo),
            "meses_retroativos": para_json(r.meses_retroativos),
            "data_base_cct": para_json(r.data_base_cct),
            "data_provavel_aditivo": para_json(r.data_provavel_aditivo),
            "data_minima_interregno": para_json(r.data_minima_interregno),
            "interregno_cumprido": r.interregno_cumprido,
            "total_mensal_antes": para_json(r.planilha_antes.total_mensal),
            "total_mensal_depois": para_json(r.planilha_depois.total_mensal),
            "total_anual_antes": para_json(r.planilha_antes.total_anual),
            "total_anual_depois": para_json(r.planilha_depois.total_anual),
        },
        "postos": postos,
        "alertas": list(r.alertas),
        "conferencia": conferencia,
        "memoria": memoria_para_json(r.memoria),
    }


def _conferir_com_a_planilha(leitura: Leitura, r: ResultadoRepactuacao) -> list[dict[str, str]]:
    """Rubricas em que o recálculo (antes da CCT) não reproduz o valor impresso na planilha."""
    divergencias = []
    for posto, calculado in zip(leitura.postos, r.planilha_antes.postos, strict=True):
        por_codigo = {i.codigo: i for i in calculado.itens}
        for rubrica in posto.rubricas:
            impresso = arredondar(_decimal(rubrica.valor, leitura.planilha))
            recalculado = por_codigo[rubrica.codigo].exibido
            if impresso != recalculado:
                divergencias.append(
                    {
                        "posto": posto.identificador,
                        "codigo": rubrica.codigo,
                        "descricao": rubrica.descricao,
                        "planilha": para_json(impresso),
                        "recalculado": para_json(recalculado),
                    }
                )
    return divergencias


def _pendencias_repactuacao(saida: dict[str, Any]) -> list[str]:
    faltas = []
    for posto in saida["postos"]:
        diferenca = posto.get("diferenca_para_contratado")
        if diferenca is not None and abs(Decimal(diferenca)) > CENTAVO:
            faltas.append(
                f"Posto {posto['identificador']} ({posto['funcao']}): o recálculo da planilha difere do valor "
                f"contratado em R$ {diferenca.replace('.', ',')} por empregado. Revise a forma de cálculo das rubricas."
            )
    if not saida["resumo"]["interregno_cumprido"]:
        faltas.append("Interregno mínimo de 1 ano não cumprido: a repactuação ainda não pode ser pedida.")
    if Decimal(saida["resumo"]["acrescimo_mensal"]) <= 0:
        faltas.append("O resultado não é um acréscimo: não há o que pedir.")
    return faltas


# ------------------------------------------------------------------ módulos por produto

TEXTOS_PADRAO = (TipoTexto.NOTA_TECNICA, TipoTexto.REQUERIMENTO, TipoTexto.RESUMO)


@dataclass(frozen=True)
class Modulo:
    """O que muda de um produto para outro na produção do dossiê. A parte de cálculo são as
    funções; o resto são os nomes que os entregáveis e as telas usam."""

    nome: str  # gravado em `calculos.modulo`
    sufixo: str  # nome curto: tela de cálculo, modelos de texto, modelos do PDF, IA simulada
    produto: Produto
    titulo: str  # "Dossiê de repactuação"
    titulo_requerimento: str  # "Requerimento de repactuação"
    secao_demonstrativo: str  # título da seção do PDF com o demonstrativo do cálculo
    descricao_planilha: str  # linha do LEIA-ME sobre o 02_Planilha_Custos.xlsx
    anexos_obrigatorios: tuple[TipoDocumento, ...]
    tipos_de_anexo: tuple[TipoDocumento, ...]  # o que vai para o PDF, nesta ordem
    ler: Callable[[Caso], Any]
    impressao: Callable[[Any], str]
    propor: Callable[[Any], dict[str, Any]]
    do_formulario: Callable[[Any, Any], dict[str, Any]]
    montar: Callable[[Any, dict[str, Any], date], dict[str, Any]]
    rodar: Callable[..., Any]  # os argumentos do motor → resultado
    para_json: Callable[..., dict[str, Any]]
    de_json: Callable[[dict[str, Any]], dict[str, Any]]
    saida: Callable[[Any, list[dict[str, str]]], dict[str, Any]]
    conferir: Callable[[Any, Any], list[dict[str, str]]]
    pendencias: Callable[[dict[str, Any]], list[str]]
    pedido: Callable[[Any], tuple[Decimal, Decimal]]  # (mensal, anual) pedidos
    tipos_de_texto: tuple[TipoTexto, ...] = TEXTOS_PADRAO  # os textos que o dossiê do produto leva
    # Para módulos em que a impressão digital não cobre a base curada (a série de índices cresce
    # todo mês): diz se os parâmetros usados neste cálculo mudaram desde então.
    conferir_base: Callable[[Any, Calculo], list[str]] | None = None


REPACTUACAO = Modulo(
    nome=MODULO,
    sufixo="repactuacao",
    produto=Produto.P2,
    titulo="Dossiê de repactuação",
    titulo_requerimento="Requerimento de repactuação",
    secao_demonstrativo="Planilha de custos — proposta × repactuada",
    descricao_planilha="Planilha de custos com fórmulas (proposta × repactuada).",
    anexos_obrigatorios=(TipoDocumento.CONTRATO, TipoDocumento.CCT, TipoDocumento.PLANILHA_PROPOSTA),
    tipos_de_anexo=(TipoDocumento.CONTRATO, TipoDocumento.ADITIVO, TipoDocumento.PLANILHA_PROPOSTA, TipoDocumento.CCT),
    ler=_ler_repactuacao,
    impressao=_impressao_repactuacao,
    propor=_propor_repactuacao,
    do_formulario=_formulario_repactuacao,
    montar=_montar_repactuacao,
    rodar=calcular_repactuacao,
    para_json=repactuacao_para_json,
    de_json=repactuacao_de_json,
    saida=saida_para_json,
    conferir=_conferir_com_a_planilha,
    pendencias=_pendencias_repactuacao,
    pedido=lambda r: (r.acrescimo_mensal, r.acrescimo_anual),
)


@cache
def _modulos() -> dict[str, Modulo]:
    from app.servicos import calculo_6x1, calculo_reajuste, calculo_tributario

    return {
        m.nome: m
        for m in (REPACTUACAO, calculo_6x1.DIMENSIONAMENTO, calculo_tributario.TRIBUTARIO, calculo_reajuste.REAJUSTE)
    }


def modulo_do_produto(produto: Produto) -> Modulo:
    for modulo in _modulos().values():
        if modulo.produto is produto:
            return modulo
    cobertos = ", ".join(m.produto.value for m in _modulos().values())
    raise ErroDeCalculoDoCaso(
        f"A produção do dossiê pelo painel cobre os produtos {cobertos}. Este caso é {produto.value} · {produto.rotulo}."
    )


def modulo_do_calculo(calculo: Calculo) -> Modulo:
    try:
        return _modulos()[calculo.modulo]
    except KeyError:
        raise ErroDeCalculoDoCaso(f"Cálculo de um módulo desconhecido: {calculo.modulo}.") from None


def _modulo_da_leitura(leitura: Any) -> Modulo:
    return _modulos()[leitura.MODULO]


def ler_documentos(caso: Caso) -> Any:
    """Reúne o que o cálculo do produto do caso usa. Levanta `ErroDeCalculoDoCaso` se faltar algo."""
    return modulo_do_produto(caso.produto).ler(caso)


def impressao_digital(leitura: Any) -> str:
    return _modulo_da_leitura(leitura).impressao(leitura)


def parametros_propostos(leitura: Any) -> dict[str, Any]:
    return _modulo_da_leitura(leitura).propor(leitura)


def parametros_do_formulario(leitura: Any, form: Any) -> dict[str, Any]:
    return _modulo_da_leitura(leitura).do_formulario(leitura, form)


def montar_entrada(leitura: Any, parametros: dict[str, Any], hoje: date) -> dict[str, Any]:
    return _modulo_da_leitura(leitura).montar(leitura, parametros, hoje)


# ------------------------------------------------------------------ operações do caso


def _exigir_operador(usuario: Usuario) -> None:
    if usuario.perfil not in (Perfil.ADMIN, Perfil.ANALISTA):
        raise ErroDeCaso("Só o admin ou um analista opera a produção do dossiê.")


def calcular(
    db: Session, caso: Caso, parametros: dict[str, Any], usuario: Usuario, hoje: date, ip: str | None = None
) -> Calculo:
    """Roda o motor e grava entrada, saída e versão. Cada execução é uma linha nova em `calculos`."""
    _exigir_operador(usuario)
    if caso.status is not StatusCaso.CALCULANDO:
        raise ErroDeCalculoDoCaso("O caso não está na etapa de cálculo.")
    suspensivos = impedimentos_do_caso(db, caso, hoje)
    if suspensivos:
        raise CasoSuspenso(suspensivos)
    modulo = modulo_do_produto(caso.produto)
    leitura = modulo.ler(caso)
    entrada = modulo.montar(leitura, parametros, hoje)
    try:
        resultado = modulo.rodar(**entrada)
    except ErroDeCalculo as erro:
        raise ErroDeCalculoDoCaso(str(erro)) from erro
    calculo = Calculo(
        caso_id=caso.id,
        modulo=modulo.nome,
        entrada_json={
            "parametros": parametros,
            "impressao": modulo.impressao(leitura),
            "documentos": {
                d.tipo.value: {"id": d.id, "nome": d.nome_arquivo, "sha256": d.hash_sha256} for d in leitura.documentos
            },
            "motor": modulo.para_json(**entrada),
        },
        saida_json=modulo.saida(resultado, modulo.conferir(leitura, resultado)),
        versao_motor=VERSAO_MOTOR,
        autor_id=usuario.id,
    )
    db.add(calculo)
    mensal, anual = modulo.pedido(resultado)
    caso.valor_pedido_mensal = arredondar(mensal)
    caso.valor_pedido_anual = arredondar(anual)
    db.flush()
    eventos.registrar(
        db,
        "CALCULO_REALIZADO",
        usuario=usuario,
        entidade="caso",
        entidade_id=caso.id,
        detalhes={"calculo_id": calculo.id, "modulo": modulo.nome, "versao_motor": VERSAO_MOTOR},
        ip=ip,
    )
    db.commit()
    return calculo


def ultimo_calculo(db: Session, caso: Caso) -> Calculo | None:
    """O cálculo mais recente do módulo do produto do caso (None se o produto não tem dossiê)."""
    try:
        modulo = modulo_do_produto(caso.produto)
    except ErroDeCalculoDoCaso:
        return None
    return db.scalar(
        select(Calculo).where(Calculo.caso_id == caso.id, Calculo.modulo == modulo.nome).order_by(Calculo.id.desc()).limit(1)
    )


def refazer(calculo: Calculo) -> Any:
    """Roda o motor de novo sobre a entrada gravada. É a fonte dos entregáveis e da auditoria:
    nenhum número do dossiê é lido de `saida_json` sem passar por aqui."""
    modulo = modulo_do_calculo(calculo)
    try:
        return modulo.rodar(**modulo.de_json(calculo.entrada_json["motor"]))
    except (ErroDeCalculo, KeyError, TypeError) as erro:
        raise ErroDeCalculoDoCaso(f"O cálculo gravado não pôde ser refeito: {erro}") from erro


def pendencias_do_calculo(calculo: Calculo | None, leitura: Any | None = None) -> list[str]:
    """O que impede o caso de seguir para a redação."""
    if calculo is None:
        return ["O cálculo ainda não foi feito."]
    faltas = []
    modulo = modulo_do_calculo(calculo)
    if leitura is not None and calculo.entrada_json.get("impressao") != modulo.impressao(leitura):
        faltas.append(
            "Os documentos mudaram depois do cálculo: calcule de novo."
            if modulo is REPACTUACAO
            else "Os documentos ou os parâmetros da base curada mudaram depois do cálculo: calcule de novo."
        )
    if leitura is not None and modulo.conferir_base is not None:
        faltas += modulo.conferir_base(leitura, calculo)
    return faltas + modulo.pendencias(calculo.saida_json)


def concluir_calculo(db: Session, caso: Caso, usuario: Usuario, hoje: date, ip: str | None = None) -> Calculo:
    """CALCULANDO → REDIGINDO, só com cálculo atual e sem pendência."""
    _exigir_operador(usuario)
    if caso.status is not StatusCaso.CALCULANDO:
        raise ErroDeCalculoDoCaso("O caso não está na etapa de cálculo.")
    calculo = ultimo_calculo(db, caso)
    faltas = pendencias_do_calculo(calculo, ler_documentos(caso))
    if faltas:
        raise ErroDeCalculoDoCaso("O cálculo não pode ser concluído: " + " ".join(faltas))
    assert calculo is not None
    mudar_status(db, caso, StatusCaso.REDIGINDO, usuario, hoje, ip)
    return calculo


def tipos_de_texto(caso: Caso) -> tuple[TipoTexto, ...]:
    """Os textos que o dossiê do produto do caso leva (os três de sempre, se o produto não tem módulo)."""
    try:
        return modulo_do_produto(caso.produto).tipos_de_texto
    except ErroDeCalculoDoCaso:
        return TEXTOS_PADRAO
