"""Marcadores: o único jeito de um número (ou uma norma) entrar num texto do dossiê.

O redator — a IA ou o analista — escreve `{{acrescimo_mensal}}` e `{{norma:L14133-ART-135}}`.
O sistema troca cada marcador pelo valor que o motor calculou ou pelo dispositivo que está na
base curada. Fora dos marcadores, o texto não pode ter algarismo nenhum: é assim que um número
digitado à mão, ou trocado depois, é apanhado pela auditoria (regras inegociáveis 1 e 2).
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.db.models import Calculo, Caso, Norma
from app.dominio.enums import TipoDocumento
from app.dominio.validadores import formatar_brl, formatar_cnpj
from app.motor.base import arredondar
from app.motor.repactuacao import Classificacao, ResultadoRepactuacao

PADRAO = re.compile(r"\{\{\s*([^{}\n]*?)\s*\}\}")
PREFIXO_NORMA = "norma:"
NOME_VALIDO = re.compile(r"[a-z][a-z0-9_]*")
CODIGO_DE_NORMA = re.compile(r"[A-Z0-9]+(-[A-Z0-9]+)*")


@dataclass(frozen=True)
class Marcador:
    nome: str
    valor: str | None  # como vai ao papel; None = sem valor (o texto que o usar é reprovado)
    descricao: str
    origem: str  # linha da memória de cálculo, campo de documento ou cadastro
    do_motor: bool = False

    @property
    def escrito(self) -> str:
        return "{{" + self.nome + "}}"


class ErroDeMarcador(ValueError):
    pass


def _dinheiro(valor: Decimal) -> str:
    return formatar_brl(arredondar(valor))


def _numero(valor: Decimal) -> str:
    """Até duas casas, sem zeros à direita: 1 · 1,5 · 1,33."""
    texto = f"{arredondar(valor):.2f}".rstrip("0").rstrip(".")
    return texto.replace(".", ",")


def _percentual(valor: Decimal) -> str:
    return f"{arredondar(valor):.2f}".replace(".", ",") + "%"


def _data(valor: date | None) -> str | None:
    return f"{valor:%d/%m/%Y}" if valor else None


def _campo(caso: Caso, calculo: Calculo, tipo: TipoDocumento, caminho: str) -> tuple[str | None, str]:
    """Valor de um campo validado de um documento usado no cálculo, e a descrição da origem."""
    usado = (calculo.entrada_json.get("documentos") or {}).get(tipo.value)
    doc = next((d for d in caso.documentos if usado and d.id == usado["id"]), None)
    if doc is None:
        return None, f"{tipo.rotulo} (não está no caso)"
    campo = next((c for c in doc.campos if c.campo == caminho), None)
    if campo is None or campo.valor is None or campo.pendente:
        return None, f"{doc.nome_arquivo} (campo não consta)"
    pagina = f", p. {campo.pagina}" if campo.pagina else ""
    return campo.valor, f"{doc.nome_arquivo}{pagina}, campo “{campo.rotulo}”"


def _data_iso(texto: str | None) -> str | None:
    try:
        return _data(date.fromisoformat(texto)) if texto else None
    except ValueError:
        return None


def marcadores_do_caso(caso: Caso, calculo: Calculo, r: ResultadoRepactuacao) -> dict[str, Marcador]:
    """Todos os marcadores que os textos do caso podem usar. `r` é o resultado refeito pelo
    motor a partir da entrada gravada — nunca um número lido de outro lugar."""
    m: dict[str, Marcador] = {}

    def motor(nome: str, valor: str, descricao: str, linha: str) -> None:
        m[nome] = Marcador(nome, valor, descricao, f"memória de cálculo: {linha}", do_motor=True)

    def dado(nome: str, valor: str | None, descricao: str, origem: str) -> None:
        m[nome] = Marcador(nome, valor, descricao, origem)

    motor("acrescimo_mensal", _dinheiro(r.acrescimo_mensal), "Acréscimo mensal pedido", "ACRESCIMO_MENSAL")
    motor("acrescimo_anual", _dinheiro(r.acrescimo_anual), "Acréscimo anual pedido", "ACRESCIMO_ANUAL")
    motor("percentual_repactuacao", _percentual(r.percentual), "Percentual sobre o valor mensal vigente", "PERCENTUAL")
    motor("retroativo", _dinheiro(r.retroativo), "Valor retroativo, da data-base da CCT à data provável do aditivo", "RETROATIVO")
    motor("meses_retroativos", _numero(r.meses_retroativos), "Meses retroativos", "RETRO_MESES")
    motor("valor_mensal_atual", _dinheiro(r.planilha_antes.total_mensal), "Valor mensal vigente do contrato", "ANTES:TOTAL_MENSAL")
    motor("valor_mensal_novo", _dinheiro(r.planilha_depois.total_mensal), "Valor mensal repactuado", "DEPOIS:TOTAL_MENSAL")
    motor("valor_anual_atual", _dinheiro(r.planilha_antes.total_anual), "Valor anual vigente do contrato", "ANTES:TOTAL_ANUAL")
    motor("valor_anual_novo", _dinheiro(r.planilha_depois.total_anual), "Valor anual repactuado", "DEPOIS:TOTAL_ANUAL")
    motor("data_base_cct", _data(r.data_base_cct) or "", "Data-base da CCT nova (início dos efeitos)", "RETRO_INICIO")
    motor("data_provavel_aditivo", _data(r.data_provavel_aditivo) or "", "Data provável do aditivo (premissa)", "RETRO_FIM")
    motor("inicio_interregno", _data(next(linha.valor for linha in r.memoria if linha.codigo == "INTERREGNO_INICIO")) or "", "Marco inicial do interregno", "INTERREGNO_INICIO")  # type: ignore[arg-type]
    motor("data_minima_interregno", _data(r.data_minima_interregno) or "", "Data em que o interregno de um ano se completa", "INTERREGNO_DATA_MINIMA")
    motor("quantidade_de_postos", str(len(r.postos)), "Quantidade de tipos de posto na planilha", "postos da planilha")
    motor("quantidade_de_empregados", str(sum(p.quantidade for p in r.postos)), "Total de empregados na planilha", "soma das quantidades dos postos")

    alteracao = 0
    for n, posto in enumerate(r.postos, start=1):
        p = posto.identificador
        dado(f"posto_{n}_funcao", posto.funcao, f"Posto {n}: função", "planilha da proposta")
        motor(f"posto_{n}_quantidade", str(posto.quantidade), f"Posto {n}: quantidade de empregados", f"ANTES:{p}/QTD")
        motor(f"posto_{n}_custo_atual", _dinheiro(posto.custo_por_empregado_antes), f"Posto {n}: custo mensal por empregado vigente", f"ANTES:{p}/UNITARIO")
        motor(f"posto_{n}_custo_novo", _dinheiro(posto.custo_por_empregado_depois), f"Posto {n}: custo mensal por empregado repactuado", f"DEPOIS:{p}/UNITARIO")
        motor(f"posto_{n}_acrescimo_unitario", _dinheiro(posto.acrescimo_por_empregado), f"Posto {n}: acréscimo por empregado", f"{p}/ACRESCIMO_UNITARIO")
        motor(f"posto_{n}_acrescimo_mensal", _dinheiro(posto.acrescimo_mensal), f"Posto {n}: acréscimo mensal do posto", f"{p}/ACRESCIMO_POSTO")
        for item in posto.itens:
            if item.classificacao is not Classificacao.ALTERADO_CCT:
                continue
            alteracao += 1
            nome = f"alteracao_{alteracao}"
            dado(f"{nome}_rubrica", item.descricao, f"Alteração {alteracao}: rubrica alterada pela CCT ({posto.funcao})", "planilha da proposta")
            motor(f"{nome}_valor_anterior", _dinheiro(item.antes), f"Alteração {alteracao}: valor na proposta", f"ANTES:{p}/{item.codigo}")
            motor(f"{nome}_valor_novo", _dinheiro(item.depois), f"Alteração {alteracao}: valor com a CCT nova", f"DEPOIS:{p}/{item.codigo}")

    contrato, cliente = caso.contrato, caso.cliente
    dado("cliente_razao_social", cliente.razao_social, "Razão social da contratada", "cadastro do cliente")
    dado("cliente_cnpj", formatar_cnpj(cliente.cnpj), "CNPJ da contratada", "cadastro do cliente")
    if contrato is not None:
        dado("contrato_numero", contrato.numero, "Número do contrato", "cadastro do contrato")
        dado("orgao_nome", contrato.orgao.nome, "Órgão contratante", "cadastro do contrato")
        dado("contrato_objeto", contrato.objeto, "Objeto do contrato", "cadastro do contrato")
        dado("inicio_vigencia", _data(contrato.inicio_vigencia), "Início da vigência do contrato", "cadastro do contrato")
        dado("fim_vigencia", _data(contrato.fim_vigencia), "Fim da vigência do contrato", "cadastro do contrato")
    dado("data_limite_protocolo", _data(caso.data_limite_protocolo), "Data-limite para protocolar o pedido", "regra de prazos (vigência e prorrogação)")

    for nome, tipo, caminho, descricao, e_data in (
        ("contrato_clausula_repactuacao", TipoDocumento.CONTRATO, "clausula_repactuacao", "Cláusula de repactuação do contrato", False),
        ("cct_registro_mediador", TipoDocumento.CCT, "registro_mediador", "Número de registro da CCT no Mediador (MTE)", False),
        ("cct_sindicato_laboral", TipoDocumento.CCT, "sindicato_laboral", "Sindicato laboral da CCT", False),
        ("cct_sindicato_patronal", TipoDocumento.CCT, "sindicato_patronal", "Sindicato patronal da CCT", False),
        ("cct_inicio_vigencia", TipoDocumento.CCT, "inicio_vigencia", "Início da vigência da CCT", True),
        ("cct_fim_vigencia", TipoDocumento.CCT, "fim_vigencia", "Fim da vigência da CCT", True),
    ):
        valor, origem = _campo(caso, calculo, tipo, caminho)
        dado(nome, _data_iso(valor) if e_data else valor, descricao, origem)
    return m


# ------------------------------------------------------------------ leitura e troca


def usados(texto: str) -> list[str]:
    """Nomes dos marcadores escritos no texto, na ordem; normas vêm como "norma:CODIGO"."""
    return [achado.group(1) for achado in PADRAO.finditer(texto or "")]


def normas_citadas(texto: str) -> list[str]:
    vistos: list[str] = []
    for nome in usados(texto):
        if nome.startswith(PREFIXO_NORMA) and nome[len(PREFIXO_NORMA) :] not in vistos:
            vistos.append(nome[len(PREFIXO_NORMA) :])
    return vistos


def sem_marcadores(texto: str) -> str:
    return PADRAO.sub(" ", texto or "")


def algarismos_soltos(texto: str, limite: int = 3) -> list[str]:
    """Trechos com algarismo fora de marcador (ou chave solta de marcador malformado)."""
    limpo = sem_marcadores(texto)
    trechos = []
    for achado in re.finditer(r"\d[\d.,/%º°ª-]*|\{\{|\}\}", limpo):
        inicio, fim = max(0, achado.start() - 30), min(len(limpo), achado.end() + 30)
        trechos.append(" ".join(limpo[inicio:fim].split()))
        if len(trechos) == limite:
            break
    return trechos


def escapar_markdown(valor: str) -> str:
    """Um valor (razão social, objeto do contrato) não pode virar formatação no texto final."""
    return re.sub(r"([\\`*_\[\]<>#~|])", r"\\\1", valor)


def substituir(
    texto: str, marcadores: dict[str, Marcador], normas: dict[str, Norma], tratar: Callable[[str], str] = str
) -> str:
    """Texto final: cada marcador trocado pelo seu valor. Levanta `ErroDeMarcador` se algum
    não puder ser trocado — texto com marcador solto nunca vai para o papel. `tratar` é
    aplicado a cada valor (os entregáveis passam `escapar_markdown`)."""

    def trocar(achado: re.Match[str]) -> str:
        nome = achado.group(1)
        if nome.startswith(PREFIXO_NORMA):
            norma = normas.get(nome[len(PREFIXO_NORMA) :])
            if norma is None:
                raise ErroDeMarcador(f"Norma fora da lista permitida: {achado.group(0)}.")
            return tratar(norma.dispositivo)
        marcador = marcadores.get(nome)
        if marcador is None:
            raise ErroDeMarcador(f"Marcador desconhecido: {achado.group(0)}.")
        if marcador.valor is None:
            raise ErroDeMarcador(f"Marcador sem valor: {achado.group(0)} ({marcador.descricao}).")
        return tratar(marcador.valor)

    return PADRAO.sub(trocar, texto or "")
