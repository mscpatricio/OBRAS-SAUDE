"""Módulo de cálculo do P5 — Reajuste Expresso (regra 2.5 do motor).

De onde vem cada número:
- valor mensal vigente: campo validado do contrato (documento + página + campo) ou, quando o
  valor já foi alterado por termo que não está no caso, premissa do analista com a fonte;
- números-índice inicial e final: base curada (tabela `indices`), só os conferidos;
- data-base: data do orçamento estimado lida do contrato, ou premissa do analista com a fonte
  (ex.: data-base do último reajuste);
- índice, competências, início dos efeitos e data provável do apostilamento: escolhas do
  analista, gravadas com o cálculo.

Nenhuma conta é feita aqui. As competências que a tela propõe seguem a convenção já usada
pela Gestão Contínua: o índice do mês anterior à data-base e o do mês anterior ao aniversário.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any, ClassVar

from sqlalchemy import select
from sqlalchemy.orm import object_session

from app.db.models import Calculo, CampoExtraido, Caso, Documento, Indice
from app.dominio.enums import NomeIndice, Produto, TipoDocumento, TipoTexto
from app.motor.base import Data, ErroDeCalculo, Origem, TipoOrigem, Valor, para_json, somar_meses
from app.motor.reajuste import PontoIndice, ResultadoReajuste, calcular_reajuste
from app.motor.serial import reajuste_de_json, reajuste_para_json
from app.servicos import calculo as comum
from app.servicos.calculo import ErroDeCalculoDoCaso, Modulo

MODULO = "reajuste"
DO_CONTRATO, PREMISSA = "contrato", "premissa"
DESCRICAO_MINIMA = 10


@dataclass
class LeituraReajuste:
    MODULO: ClassVar[str] = MODULO

    contrato: Documento
    valor_mensal: CampoExtraido | None  # valor mensal escrito no contrato
    data_orcamento: CampoExtraido | None  # data do orçamento estimado (data-base do primeiro reajuste)
    indice_no_contrato: CampoExtraido | None  # o índice como a cláusula de reajuste o escreve
    indice_do_cadastro: NomeIndice | None
    tabela: list[Indice]  # números-índice conferidos da base curada
    aguardando: list[Indice]  # cadastrados e ainda não conferidos

    @property
    def documentos(self) -> list[Documento]:
        return [self.contrato]

    @property
    def indices(self) -> list[NomeIndice]:
        return [nome for nome in NomeIndice if any(i.nome is nome for i in self.tabela)]

    def competencias(self, nome: NomeIndice) -> list[date]:
        return sorted(i.competencia for i in self.tabela if i.nome is nome)

    def ponto(self, nome: NomeIndice, competencia: date) -> Indice | None:
        return next((i for i in self.tabela if i.nome is nome and i.competencia == competencia), None)

    @property
    def indice_sugerido(self) -> NomeIndice | None:
        return self.indice_do_cadastro or nome_do_indice(self.indice_no_contrato.valor if self.indice_no_contrato else None)


def numero_canonico(numero: Decimal) -> Decimal:
    """O número-índice como foi publicado: sem os zeros que o banco acrescenta à direita
    (o PostgreSQL devolve sempre oito casas), com pelo menos duas casas. O valor não muda."""
    texto = format(numero, "f")
    if "." in texto:
        inteiro, casas = texto.split(".")
        texto = f"{inteiro}.{casas.rstrip('0').ljust(2, '0')}"
    else:
        texto += ".00"
    return Decimal(texto)


def nome_do_indice(texto: str | None) -> NomeIndice | None:
    """Reconhece o índice no texto da cláusula ("IPCA, do IBGE"; "IGP-M/FGV"). Sem palpite:
    se o texto citar mais de um índice, não devolve nenhum."""
    limpo = "".join(c for c in unicodedata.normalize("NFD", texto or "") if unicodedata.category(c) != "Mn").upper()
    palavras = set(re.findall(r"[A-Z]+", limpo.replace("IGP-M", "IGPM").replace("IGP M", "IGPM")))
    achados = [nome for nome in NomeIndice if nome.value.replace("-", "") in palavras]
    return achados[0] if len(achados) == 1 else None


def ler_documentos(caso: Caso) -> LeituraReajuste:
    contrato = comum._um_documento(caso, TipoDocumento.CONTRATO)
    assert contrato is not None
    campos = comum._campos(contrato)
    db = object_session(caso)
    assert db is not None
    todos = db.scalars(select(Indice).order_by(Indice.nome, Indice.competencia)).all()
    return LeituraReajuste(
        contrato=contrato,
        valor_mensal=comum._com_valor(campos.get("valor_mensal")),
        data_orcamento=comum._com_valor(campos.get("data_orcamento_estimado")),
        indice_no_contrato=comum._com_valor(campos.get("reajuste_indice")),
        indice_do_cadastro=caso.contrato.indice_reajuste if caso.contrato else None,
        tabela=[i for i in todos if i.conferido_em is not None],
        aguardando=[i for i in todos if i.conferido_em is None],
    )


def impressao_digital(leitura: LeituraReajuste) -> str:
    """Só os documentos. A série de índices cresce todo mês; o que este cálculo usou dela é
    conferido à parte, em `base_curada_mudou`."""
    return comum.impressao_dos_documentos(leitura.documentos)


def base_curada_mudou(leitura: LeituraReajuste, calculo: Calculo) -> list[str]:
    """Os dois números-índice do cálculo ainda estão na base curada, conferidos, como eram?"""
    motor = calculo.entrada_json.get("motor") or {}
    for chave in ("indice_inicial", "indice_final"):
        try:
            gravado = motor[chave]
            atual = leitura.ponto(NomeIndice(gravado["nome"]), date.fromisoformat(gravado["competencia"]))
            origem = gravado["numero"]["origem"]
            igual = (
                atual is not None
                and atual.valor_numero_indice == Decimal(gravado["numero"]["valor"])
                and atual.fonte == origem.get("fonte")
                and atual.conferido_em is not None
                and atual.conferido_em.isoformat() == origem.get("conferido_em")
            )
        except (KeyError, TypeError, ValueError, ArithmeticError):
            igual = False
        if not igual:
            return ["Os números-índice usados mudaram na base curada depois do cálculo (ou não estão mais conferidos): calcule de novo."]
    return []


# ------------------------------------------------------------------ parâmetros do analista


def _mes(dia: date) -> str:
    return f"{dia:%Y-%m}"


def parametros_propostos(leitura: LeituraReajuste) -> dict[str, Any]:
    sugerido = leitura.indice_sugerido
    proposta: dict[str, Any] = {
        "valor_fonte": DO_CONTRATO if leitura.valor_mensal else PREMISSA,
        "valor_informado": None,
        "valor_descricao": "",
        "indice": sugerido.value if sugerido else "",
        "data_base_fonte": DO_CONTRATO if leitura.data_orcamento else PREMISSA,
        "data_base_data": None,
        "data_base_descricao": "",
        "competencia_inicial": None,
        "competencia_final": None,
        "inicio_dos_efeitos": None,
        "data_provavel_aditivo": None,
    }
    if leitura.data_orcamento:
        try:
            base = date.fromisoformat(leitura.data_orcamento.valor or "")
        except ValueError:
            return proposta
        inicial = somar_meses(base.replace(day=1), -1)
        proposta["competencia_inicial"] = _mes(inicial)
        proposta["competencia_final"] = _mes(somar_meses(inicial, 12))
        proposta["inicio_dos_efeitos"] = somar_meses(base, 12).isoformat()
    return proposta


def _competencia(texto: str, nome: str) -> str | None:
    texto = (texto or "").strip()
    if not texto:
        return None
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", texto):
        raise ErroDeCalculoDoCaso(f"{nome}: informe o mês e o ano.")
    return texto


def parametros_do_formulario(leitura: LeituraReajuste, form: Any) -> dict[str, Any]:
    def texto(campo: str) -> str:
        return " ".join(str(form.get(campo) or "").split())

    return {
        "valor_fonte": PREMISSA if texto("valor_fonte") == PREMISSA else DO_CONTRATO,
        "valor_informado": comum._numero_digitado(texto("valor_informado"), "Valor mensal vigente"),
        "valor_descricao": texto("valor_descricao"),
        "indice": texto("indice"),
        "data_base_fonte": PREMISSA if texto("data_base_fonte") == PREMISSA else DO_CONTRATO,
        "data_base_data": comum._data_digitada(texto("data_base_data"), "Data-base"),
        "data_base_descricao": texto("data_base_descricao"),
        "competencia_inicial": _competencia(texto("competencia_inicial"), "Competência do índice inicial"),
        "competencia_final": _competencia(texto("competencia_final"), "Competência do índice final"),
        "inicio_dos_efeitos": comum._data_digitada(texto("inicio_dos_efeitos"), "Início dos efeitos"),
        "data_provavel_aditivo": comum._data_digitada(texto("data_provavel_aditivo"), "Data provável do apostilamento"),
    }


# ------------------------------------------------------------------ montagem da entrada do motor


def _ponto(leitura: LeituraReajuste, nome: NomeIndice, competencia: str | None, qual: str) -> PontoIndice:
    if not competencia:
        raise ErroDeCalculoDoCaso(f"Informe a competência do índice {qual}.")
    mes = date.fromisoformat(competencia + "-01")
    registro = leitura.ponto(nome, mes)
    if registro is None:
        espera = any(i.nome is nome and i.competencia == mes for i in leitura.aguardando)
        raise ErroDeCalculoDoCaso(
            f"Não há número-índice conferido do {nome.value} de {mes:%m/%Y} na base curada (Base curada → Índices de reajuste)."
            + (" Ele está cadastrado, aguardando conferência." if espera else "")
        )
    origem = Origem.de_base_curada("indices", f"{nome.value} de {mes:%m/%Y}", registro.fonte, registro.conferido_em)
    return PontoIndice(nome, mes, Valor(numero_canonico(registro.valor_numero_indice), origem))


def montar_entrada(leitura: LeituraReajuste, parametros: dict[str, Any], hoje: date) -> dict[str, Any]:
    contrato = leitura.contrato
    try:
        if parametros.get("valor_fonte") == PREMISSA:
            informado, descricao = parametros.get("valor_informado"), parametros.get("valor_descricao") or ""
            if not informado or len(descricao) < DESCRICAO_MINIMA:
                raise ErroDeCalculoDoCaso(
                    f"Informe o valor mensal vigente e de onde ele vem (ao menos {DESCRICAO_MINIMA} caracteres; "
                    "ex.: termo de apostilamento e data)."
                )
            valor = comum._premissa(informado, f"valor mensal vigente, informado pelo analista — fonte: {descricao}")
        else:
            if leitura.valor_mensal is None:
                raise ErroDeCalculoDoCaso(
                    f"O contrato do caso ({contrato.nome_arquivo}) não traz o valor mensal validado: informe o valor vigente e a fonte."
                )
            valor = comum._valor(leitura.valor_mensal, contrato)

        try:
            nome = NomeIndice(parametros.get("indice"))
        except ValueError:
            raise ErroDeCalculoDoCaso("Escolha o índice do reajuste.") from None

        if parametros.get("data_base_fonte") == PREMISSA:
            marco, descricao = parametros.get("data_base_data"), parametros.get("data_base_descricao") or ""
            if not marco or len(descricao) < DESCRICAO_MINIMA:
                raise ErroDeCalculoDoCaso(
                    f"Informe a data-base do reajuste e de onde ela vem (ao menos {DESCRICAO_MINIMA} caracteres; "
                    "ex.: data-base do último reajuste concedido)."
                )
            data_base = Data(date.fromisoformat(marco), Origem.de_premissa(f"data-base do reajuste, informada pelo analista — fonte: {descricao}"))
        else:
            if leitura.data_orcamento is None:
                raise ErroDeCalculoDoCaso(
                    f"O contrato do caso ({contrato.nome_arquivo}) não traz a data do orçamento estimado validada: informe a data-base e a fonte."
                )
            data_base = comum._data(leitura.data_orcamento, contrato)

        efeitos = parametros.get("inicio_dos_efeitos")
        if not efeitos:
            raise ErroDeCalculoDoCaso("Informe a data de início dos efeitos do reajuste.")
        dia_efeitos = date.fromisoformat(efeitos)
        apostila = parametros.get("data_provavel_aditivo")
        if not apostila:
            raise ErroDeCalculoDoCaso("Informe a data provável do apostilamento.")
        dia_apostila = date.fromisoformat(apostila)
        if dia_apostila < hoje:
            raise ErroDeCalculoDoCaso("A data provável do apostilamento não pode estar no passado.")
        return {
            "valor_atual": valor,
            "indice_inicial": _ponto(leitura, nome, parametros.get("competencia_inicial"), "inicial"),
            "indice_final": _ponto(leitura, nome, parametros.get("competencia_final"), "final"),
            "data_base": data_base,
            "inicio_dos_efeitos": Data(
                dia_efeitos, Origem.de_premissa(f"início dos efeitos financeiros do reajuste, informado pelo analista: {dia_efeitos:%d/%m/%Y}")
            ),
            "data_provavel_aditivo": Data(
                dia_apostila, Origem.de_premissa(f"data provável do apostilamento, informada pelo analista: {dia_apostila:%d/%m/%Y}")
            ),
        }
    except ErroDeCalculo as erro:
        raise ErroDeCalculoDoCaso(str(erro)) from erro


# ------------------------------------------------------------------ saída gravada

_CAMPOS_DO_RESUMO = (
    "indice", "competencia_inicial", "competencia_final", "meses_de_variacao", "fator", "variacao_percentual", "valor_atual",
    "valor_novo", "acrescimo_mensal", "acrescimo_anual", "data_base", "data_minima_dos_efeitos", "anualidade_cumprida",
    "inicio_dos_efeitos", "data_provavel_aditivo", "meses_retroativos", "retroativo",
)  # fmt: skip


def saida_para_json(r: ResultadoReajuste, conferencia: list[dict[str, str]]) -> dict[str, Any]:
    numeros = {linha.codigo: linha.valor for linha in r.memoria}
    return {
        "resumo": {campo: para_json(getattr(r, campo)) for campo in _CAMPOS_DO_RESUMO}
        | {"indice_inicial": para_json(numeros["INDICE_INICIAL"]), "indice_final": para_json(numeros["INDICE_FINAL"])},
        "alertas": list(r.alertas),
        "conferencia": conferencia,
        "memoria": comum.memoria_para_json(r.memoria),
    }


def conferir(leitura: LeituraReajuste, r: ResultadoReajuste) -> list[dict[str, str]]:
    """O que o analista precisa olhar de novo: índice diferente do contrato ou do cadastro, e
    valor vigente que não veio de documento do caso."""
    pontos: list[dict[str, str]] = []
    do_contrato = nome_do_indice(leitura.indice_no_contrato.valor if leitura.indice_no_contrato else None)
    if do_contrato is not None and do_contrato is not r.indice:
        pontos.append({"tipo": "indice_do_contrato", "contrato": do_contrato.value, "usado": r.indice.value})
    if leitura.indice_do_cadastro is not None and leitura.indice_do_cadastro is not r.indice:
        pontos.append({"tipo": "indice_do_cadastro", "cadastro": leitura.indice_do_cadastro.value, "usado": r.indice.value})
    valor = next(linha for linha in r.memoria if linha.codigo == "VALOR_ATUAL")
    if valor.origem.tipo is TipoOrigem.PREMISSA:
        pontos.append({"tipo": "valor_sem_documento"})
    return pontos


TEXTOS_DA_CONFERENCIA = {
    "indice_do_contrato": "O contrato validado indica o índice {contrato}, mas o cálculo usou {usado}.",
    "indice_do_cadastro": "O cadastro do contrato indica o índice {cadastro}, mas o cálculo usou {usado}.",
    "valor_sem_documento": "O valor mensal vigente foi informado pelo analista, e não lido de documento do caso: junte o termo (aditivo ou apostilamento) que o comprova.",
}


def texto_da_conferencia(ponto: dict[str, str]) -> str:
    return TEXTOS_DA_CONFERENCIA[ponto["tipo"]].format(**ponto)


def pendencias(saida: dict[str, Any]) -> list[str]:
    resumo = saida["resumo"]
    faltas = []
    if Decimal(resumo["acrescimo_mensal"]) <= 0:
        faltas.append("O índice não subiu no período: não há reajuste a pedir. Registre a conclusão no caso e avise o cliente.")
    if not resumo["anualidade_cumprida"]:
        efeitos, minima = date.fromisoformat(resumo["inicio_dos_efeitos"]), date.fromisoformat(resumo["data_minima_dos_efeitos"])
        faltas.append(
            f"Anualidade não cumprida: o início dos efeitos ({efeitos:%d/%m/%Y}) é anterior a {minima:%d/%m/%Y}, quando se "
            "completam doze meses da data-base. Corrija a data de início dos efeitos ou a data-base."
        )
    return faltas


REAJUSTE = Modulo(
    nome=MODULO,
    sufixo="reajuste",
    produto=Produto.P5,
    titulo="Dossiê de reajuste",
    titulo_requerimento="Requerimento de reajuste",
    secao_demonstrativo="Demonstrativo do reajuste",
    descricao_planilha="Cálculo do reajuste pelo índice, com fórmulas.",
    anexos_obrigatorios=(TipoDocumento.CONTRATO,),
    tipos_de_anexo=(TipoDocumento.CONTRATO, TipoDocumento.ADITIVO),
    ler=ler_documentos,
    impressao=impressao_digital,
    propor=parametros_propostos,
    do_formulario=parametros_do_formulario,
    montar=montar_entrada,
    rodar=calcular_reajuste,
    para_json=reajuste_para_json,
    de_json=reajuste_de_json,
    saida=saida_para_json,
    conferir=conferir,
    pendencias=pendencias,
    pedido=lambda r: (r.acrescimo_mensal, r.acrescimo_anual),
    tipos_de_texto=(TipoTexto.NOTA_TECNICA, TipoTexto.REQUERIMENTO, TipoTexto.RESUMO, TipoTexto.APOSTILAMENTO),
    conferir_base=base_curada_mudou,
)
