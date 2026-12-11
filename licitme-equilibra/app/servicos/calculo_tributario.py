"""Módulo de cálculo do P4 — Dossiê de Revisão Tributária (regra 2.4 do motor).

De onde vem cada número:
- base (valor mensal do contrato), alíquotas de ISS, PIS e Cofins da proposta, valor de cada
  rubrica e quantidade de empregados: planilha da proposta validada (documento + página + campo);
- alíquotas do ano de referência (ISS, PIS, Cofins, CBS e IBS): base curada, só as conferidas;
- ano de referência, município e a natureza de cada rubrica para fins de crédito (folha,
  insumo tributado ou outro): escolhas do analista, gravadas com o cálculo.

Nenhuma conta é feita aqui: a multiplicação "valor por empregado × quantidade" é do motor.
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

from app.db.models import AliquotaTributaria, CampoExtraido, Caso, Documento
from app.dominio.enums import Produto, TipoDocumento, Tributo
from app.motor.base import ErroDeCalculo, Origem, Valor, para_json
from app.motor.incidencia import codigos_das_rubricas
from app.motor.serial import tributario_de_json, tributario_para_json
from app.motor.tributario import (
    TRIBUTOS_ANTERIORES,
    AliquotaAno,
    AliquotaPlanilha,
    Componente,
    Natureza,
    ResultadoTributario,
    calcular_tributario,
)
from app.servicos import calculo as comum
from app.servicos.calculo import ErroDeCalculoDoCaso, Modulo

MODULO = "tributario"
ROTULOS_NATUREZA = {
    Natureza.FOLHA: "Folha (salários, encargos e benefícios) — sem crédito",
    Natureza.INSUMO_TRIBUTADO: "Insumo tributado (materiais, equipamentos, serviços) — gera crédito",
    Natureza.OUTRO: "Outro custo — sem crédito",
}
# Como a planilha costuma escrever cada tributo da carga anterior
NOMES_DE_TRIBUTO = {"ISS": Tributo.ISS, "ISSQN": Tributo.ISS, "PIS": Tributo.PIS, "PISPASEP": Tributo.PIS, "COFINS": Tributo.COFINS}


@dataclass
class ComponenteDoCaso:
    """Uma rubrica da planilha (valor por empregado) e a quantidade de empregados do posto."""

    posto: int
    indice: int
    identificador: str  # do posto: "P01"
    funcao: str
    codigo: str
    grupo: str
    descricao: str
    valor: CampoExtraido
    quantidade: CampoExtraido

    @property
    def chave(self) -> str:
        return f"{self.posto}_{self.indice}"


@dataclass
class LeituraTributaria:
    MODULO: ClassVar[str] = MODULO

    planilha: Documento
    contrato: Documento | None
    base: CampoExtraido  # valor mensal total da proposta
    aliquotas: dict[Tributo, CampoExtraido]  # ISS, PIS e Cofins da planilha
    ignorados: list[str]  # tributos da planilha que não entram na carga anterior
    componentes: list[ComponenteDoCaso]
    tabela: list[AliquotaTributaria]  # alíquotas conferidas da base curada, de todos os anos
    aguardando: int  # alíquotas cadastradas e ainda não conferidas

    @property
    def documentos(self) -> list[Documento]:
        return [d for d in (self.planilha, self.contrato) if d is not None]

    @property
    def anos(self) -> list[int]:
        return sorted({a.ano for a in self.tabela}, reverse=True)

    @property
    def municipios(self) -> list[str]:
        return sorted({a.municipio for a in self.tabela if a.municipio}, key=str.casefold)


def _tributo(nome: str) -> Tributo | None:
    limpo = "".join(c for c in unicodedata.normalize("NFD", nome or "") if unicodedata.category(c) != "Mn")
    return NOMES_DE_TRIBUTO.get(re.sub(r"[^A-Z]", "", limpo.upper()))


def ler_documentos(caso: Caso) -> LeituraTributaria:
    planilha = comum._um_documento(caso, TipoDocumento.PLANILHA_PROPOSTA)
    contrato = comum._um_documento(caso, TipoDocumento.CONTRATO, obrigatorio=False)
    assert planilha is not None
    campos = comum._campos(planilha)
    estrutura = (planilha.extraido_json or {}).get("postos") or []
    if not estrutura:
        raise ErroDeCalculoDoCaso(f"A planilha da proposta ({planilha.nome_arquivo}) não tem postos extraídos.")

    aliquotas: dict[Tributo, CampoExtraido] = {}
    ignorados: list[str] = []
    componentes: list[ComponenteDoCaso] = []
    for p, bruto in enumerate(estrutura):
        rota = f"postos[{p}]"
        funcao = str(bruto.get("funcao") or f"Posto {p + 1}")
        quantidade = comum._exigir(campos.get(f"{rota}.quantidade"), planilha, f"{funcao} · Quantidade de empregados")
        linhas = bruto.get("rubricas") or []
        if not linhas:
            raise ErroDeCalculoDoCaso(f"Posto {p + 1} ({funcao}): a planilha não tem rubricas extraídas.")
        codigos = codigos_das_rubricas([str(linha.get("grupo")) for linha in linhas])
        for i, linha in enumerate(linhas):
            componentes.append(
                ComponenteDoCaso(
                    posto=p,
                    indice=i,
                    identificador=f"P{p + 1:02d}",
                    funcao=funcao,
                    codigo=codigos[i],
                    grupo=str(linha.get("grupo")),
                    descricao=str(linha.get("descricao") or codigos[i]),
                    valor=comum._exigir(campos.get(f"{rota}.rubricas[{i}].valor"), planilha, f"{funcao} · {linha.get('descricao')} — Valor"),
                    quantidade=quantidade,
                )
            )
        for j, t in enumerate(bruto.get("tributos") or []):
            nome = str(t.get("nome") or f"Tributo {j + 1}")
            tributo = _tributo(nome)
            if tributo is None:
                if nome not in ignorados:
                    ignorados.append(nome)
                continue
            campo = comum._exigir(campos.get(f"{rota}.tributos[{j}].aliquota"), planilha, f"{funcao} · Tributo {nome} — Alíquota")
            anterior = aliquotas.get(tributo)
            if anterior is None:
                aliquotas[tributo] = campo
            elif comum._decimal(anterior, planilha) != comum._decimal(campo, planilha):
                raise ErroDeCalculoDoCaso(
                    f"A planilha traz alíquotas diferentes de {tributo.value} entre os postos. O cálculo tributário usa uma "
                    "alíquota por tributo para o contrato inteiro: separe os postos em casos distintos ou corrija a planilha."
                )
    faltam = [t.value for t in TRIBUTOS_ANTERIORES if t not in aliquotas]
    if faltam:
        raise ErroDeCalculoDoCaso(
            f"A planilha da proposta ({planilha.nome_arquivo}) não traz a alíquota de: {', '.join(faltam)}. "
            "A carga anterior é formada por ISS, PIS e Cofins; valide os tributos da planilha (com zero, se não houver)."
        )

    db = object_session(caso)
    assert db is not None
    todas = db.scalars(select(AliquotaTributaria).order_by(AliquotaTributaria.ano, AliquotaTributaria.tributo, AliquotaTributaria.id)).all()
    return LeituraTributaria(
        planilha=planilha,
        contrato=contrato,
        base=comum._exigir(campos.get("valor_mensal_total"), planilha, "Valor mensal total da proposta"),
        aliquotas=aliquotas,
        ignorados=ignorados,
        componentes=componentes,
        tabela=[a for a in todas if a.conferido_em is not None],
        aguardando=sum(1 for a in todas if a.conferido_em is None),
    )


def impressao_digital(leitura: LeituraTributaria) -> str:
    da_base = [f"aliquota:{a.id}:{a.tributo.value}:{a.ano}:{a.municipio}:{a.aliquota}:{a.fonte}:{a.conferido_em}" for a in leitura.tabela]
    return comum.impressao_dos_documentos(leitura.documentos, *da_base)


# ------------------------------------------------------------------ parâmetros do analista


def natureza_proposta(grupo: str) -> Natureza:
    """Ponto de partida, por módulo da IN 05/2017: 1 a 4 são folha; 5 são insumos; 6 (custos
    indiretos e lucro) não gera crédito. O analista confirma rubrica por rubrica."""
    if grupo == "5":
        return Natureza.INSUMO_TRIBUTADO
    return Natureza.OUTRO if grupo == "6" else Natureza.FOLHA


def parametros_propostos(leitura: LeituraTributaria) -> dict[str, Any]:
    return {
        "ano_referencia": None,
        "municipio": "",
        "naturezas": {c.chave: natureza_proposta(c.grupo).value for c in leitura.componentes},
    }


def parametros_do_formulario(leitura: LeituraTributaria, form: Any) -> dict[str, Any]:
    ano = str(form.get("ano_referencia") or "").strip()
    return {
        "ano_referencia": int(ano) if ano.isdigit() else None,
        "municipio": " ".join(str(form.get("municipio") or "").split()),
        "naturezas": {c.chave: str(form.get(f"natureza_{c.chave}") or "") for c in leitura.componentes},
    }


# ------------------------------------------------------------------ montagem da entrada do motor


def aliquotas_do_ano(leitura: LeituraTributaria, ano: int, municipio: str) -> list[AliquotaTributaria]:
    """Uma linha por tributo: a do município escolhido, se houver; senão, a geral."""
    escolhidas = []
    for tributo in Tributo:
        do_ano = [a for a in leitura.tabela if a.ano == ano and a.tributo is tributo]
        local = [a for a in do_ano if a.municipio and municipio and a.municipio.casefold() == municipio.casefold()]
        geral = [a for a in do_ano if not a.municipio]
        escolhidas += (local or geral)[:1]
    return escolhidas


def montar_entrada(leitura: LeituraTributaria, parametros: dict[str, Any], hoje: date) -> dict[str, Any]:
    planilha = leitura.planilha
    ano = parametros.get("ano_referencia")
    if not isinstance(ano, int):
        raise ErroDeCalculoDoCaso("Escolha o ano de referência das alíquotas.")
    if ano not in leitura.anos:
        espera = " Há alíquota cadastrada aguardando conferência." if leitura.aguardando else ""
        raise ErroDeCalculoDoCaso(
            f"Não há alíquota conferida para {ano} na base curada (Base curada → Alíquotas tributárias).{espera}"
        )
    municipio = parametros.get("municipio") or ""
    if municipio and municipio.casefold() not in {m.casefold() for m in leitura.municipios}:
        raise ErroDeCalculoDoCaso(f"Não há alíquota conferida para o município “{municipio}”. Escolha um dos cadastrados ou deixe em branco.")
    try:
        tabela = [
            AliquotaAno(
                a.tributo,
                a.ano,
                Valor(
                    a.aliquota,
                    Origem.de_base_curada(
                        "aliquotas_tributarias", f"{a.tributo.value} de {a.ano}" + (f" ({a.municipio})" if a.municipio else ""), a.fonte, a.conferido_em
                    ),
                ),
            )
            for a in aliquotas_do_ano(leitura, ano, municipio)
        ]
        componentes = []
        varios_postos = len({c.posto for c in leitura.componentes}) > 1
        for c in leitura.componentes:
            try:
                natureza = Natureza((parametros.get("naturezas") or {}).get(c.chave))
            except ValueError:
                raise ErroDeCalculoDoCaso(f"{c.identificador} {c.codigo} {c.descricao}: escolha a natureza do custo.") from None
            descricao = f"{c.identificador} · {c.descricao}" if varios_postos else c.descricao
            componentes.append(Componente(descricao, comum._valor(c.valor, planilha), natureza, comum._valor(c.quantidade, planilha)))
        return {
            "base": comum._valor(leitura.base, planilha),
            "aliquotas_da_planilha": [AliquotaPlanilha(t, comum._valor(leitura.aliquotas[t], planilha)) for t in TRIBUTOS_ANTERIORES],
            "tabela": tabela,
            "ano_referencia": ano,
            "componentes": componentes,
        }
    except ErroDeCalculo as erro:
        raise ErroDeCalculoDoCaso(str(erro)) from erro


# ------------------------------------------------------------------ saída gravada

_CAMPOS_DO_RESUMO = (
    "ano_referencia", "base", "aliquota_antes", "carga_antes", "aliquota_depois", "debito_depois", "base_de_credito",
    "aliquota_de_credito", "credito", "carga_depois", "carga_efetiva_antes", "carga_efetiva_depois", "ajuste_mensal",
    "ajuste_anual", "base_ajustada", "percentual", "sentido",
)  # fmt: skip


def saida_para_json(r: ResultadoTributario, conferencia: list[dict[str, str]]) -> dict[str, Any]:
    return {
        "resumo": {campo: para_json(getattr(r, campo)) for campo in _CAMPOS_DO_RESUMO},
        "componentes": para_json(r.componentes),
        "alertas": list(r.alertas),
        "conferencia": conferencia,
        "memoria": comum.memoria_para_json(r.memoria),
    }


def conferir(leitura: LeituraTributaria, r: ResultadoTributario) -> list[dict[str, str]]:
    """Tributos que a planilha traz e que não entram na carga anterior: o analista é avisado."""
    return [{"tipo": "tributo_ignorado", "nome": nome} for nome in leitura.ignorados]


def pendencias(saida: dict[str, Any]) -> list[str]:
    ajuste = Decimal(saida["resumo"]["ajuste_mensal"])
    if ajuste < 0:
        return [
            "O resultado é uma redução de preço: a carga tributária cai no ano de referência. Não há acréscimo a pedir; "
            "registre a conclusão no caso e avise o cliente."
        ]
    if ajuste == 0:
        return ["O resultado é neutro: a carga tributária não muda no ano de referência. Não há o que pedir."]
    return []


TRIBUTARIO = Modulo(
    nome=MODULO,
    sufixo="tributario",
    produto=Produto.P4,
    titulo="Dossiê de revisão tributária",
    titulo_requerimento="Requerimento de revisão contratual",
    secao_demonstrativo="Carga tributária — antes × depois",
    descricao_planilha="Carga tributária antes e depois, com fórmulas.",
    anexos_obrigatorios=(TipoDocumento.CONTRATO, TipoDocumento.PLANILHA_PROPOSTA),
    tipos_de_anexo=(TipoDocumento.CONTRATO, TipoDocumento.ADITIVO, TipoDocumento.PLANILHA_PROPOSTA),
    ler=ler_documentos,
    impressao=impressao_digital,
    propor=parametros_propostos,
    do_formulario=parametros_do_formulario,
    montar=montar_entrada,
    rodar=calcular_tributario,
    para_json=tributario_para_json,
    de_json=tributario_de_json,
    saida=saida_para_json,
    conferir=conferir,
    pendencias=pendencias,
    pedido=lambda r: (r.ajuste_mensal, r.ajuste_anual),
)
