"""M3 — Redator. A IA redige; não calcula e não escolhe norma (regras inegociáveis 1 e 2).

Recebe os marcadores (cada número do motor, com nome), a lista de normas permitidas (as da
base curada, conferidas e em vigor) e os fatos que constam nos documentos validados. Devolve
Markdown em que todo número e toda norma é um marcador. O Python confere a resposta — marcador
inexistente, norma fora da lista, algarismo solto, seção faltando — e, se houver problema,
pede uma única correção, levando a lista dos problemas (roteiro, seção 2: no máximo 2 tentativas).
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, ValidationError

from app.db.models import Norma
from app.dominio.enums import TipoTexto
from app.ia.cliente import ClienteIA, ErroIA
from app.redator import marcadores as mk
from app.redator.marcadores import Marcador

PROMPTS = Path(__file__).parent / "prompts"
SECOES_DA_NOTA = ("Objeto", "Fatos", "Fundamentação", "Metodologia", "Resultado", "Pedido")
ROTULOS = {
    TipoTexto.NOTA_TECNICA: "Nota técnica",
    TipoTexto.REQUERIMENTO: "Requerimento",
    TipoTexto.RESUMO: "Resumo para a diretoria",
    TipoTexto.APOSTILAMENTO: "Minuta do termo de apostilamento",
}
# O resumo tem de caber, com o quadro de números, em uma página
LIMITE_DO_RESUMO = 1500
MAX_TOKENS_REDACAO = 16_000
TENTATIVAS = 2


class TextoRedigido(BaseModel):
    """Resposta do redator."""

    markdown: str


@dataclass(frozen=True)
class Contexto:
    """O que o redator pode usar. Nada fora disto entra no texto."""

    marcadores: dict[str, Marcador]
    normas: dict[str, Norma]  # código → norma permitida (conferida e em vigor)
    fatos: tuple[str, ...]  # "documento, p. N — campo: valor", só de documentos validados
    produto: str
    modulo: str = "repactuacao"  # nome curto do módulo: escolhe as instruções da tarefa


def prompt_sistema() -> str:
    return (PROMPTS / "redator_system.md").read_text("utf-8").strip()


def instrucoes(tipo: TipoTexto, modulo: str = "repactuacao") -> str:
    """As instruções da tarefa. A repactuação usa `<tipo>.md`; os demais módulos, `<tipo>.<módulo>.md`."""
    nome = f"{tipo.value}.md" if modulo == "repactuacao" else f"{tipo.value}.{modulo}.md"
    return (PROMPTS / nome).read_text("utf-8").strip()


def referencia_da_ia(papel: str, modulo: str, tipo: TipoTexto | None = None) -> str:
    """Identifica o pedido para o cliente de IA (a IA simulada escolhe por aí a resposta gravada)."""
    partes = [papel] + ([] if modulo == "repactuacao" else [modulo]) + ([tipo.value] if tipo else [])
    return ":".join(partes)


def _sem_acento(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn").lower()


def secoes(markdown: str) -> list[str]:
    """Títulos do texto (linhas que começam com #), sem acento e em minúsculas."""
    return [_sem_acento(m.group(1).strip(" :.")) for m in re.finditer(r"^#{1,4}\s+(.+?)\s*$", markdown, re.MULTILINE)]


def validar_texto(tipo: TipoTexto, markdown: str, marcadores: dict[str, Marcador], normas: dict[str, Norma]) -> list[str]:
    """Problemas que impedem o texto de ser usado. Lista vazia = pode seguir para a auditoria.

    É a mesma conferência para o texto que a IA devolve e para o que o analista edita."""
    problemas: list[str] = []
    texto = (markdown or "").strip()
    if not texto:
        return ["Texto vazio."]
    for nome in dict.fromkeys(mk.usados(texto)):
        escrito = "{{" + nome + "}}"
        if nome.startswith(mk.PREFIXO_NORMA):
            codigo = nome[len(mk.PREFIXO_NORMA) :]
            if codigo not in normas:
                problemas.append(f"Norma fora da lista permitida: {escrito}.")
        elif nome not in marcadores:
            problemas.append(f"Marcador desconhecido: {escrito}.")
        elif marcadores[nome].valor is None:
            problemas.append(f"Marcador sem valor: {escrito} ({marcadores[nome].descricao}).")
    soltos = mk.algarismos_soltos(texto)
    if soltos:
        problemas.append("Número escrito fora de marcador: " + " | ".join(f"“{t}”" for t in soltos) + ".")
    if re.search(r"<\s*/?\s*[a-zA-Z!]", texto):
        problemas.append("O texto não pode conter HTML.")
    if re.search(r"!\[|\]\(", texto):
        problemas.append("O texto não pode conter imagens nem links.")

    minusculo = _sem_acento(mk.sem_marcadores(texto))
    if tipo is TipoTexto.NOTA_TECNICA:
        titulos = secoes(texto)
        esperadas = [_sem_acento(s) for s in SECOES_DA_NOTA]
        posicoes = [titulos.index(s) if s in titulos else -1 for s in esperadas]
        if -1 in posicoes:
            faltam = [SECOES_DA_NOTA[i] for i, p in enumerate(posicoes) if p == -1]
            problemas.append("Faltam seções na nota técnica: " + ", ".join(faltam) + ".")
        elif posicoes != sorted(posicoes):
            problemas.append("As seções da nota técnica estão fora de ordem: " + "; ".join(SECOES_DA_NOTA) + ".")
        if not mk.normas_citadas(texto):
            problemas.append("A nota técnica não cita nenhuma norma da base curada.")
    if tipo in (TipoTexto.NOTA_TECNICA, TipoTexto.REQUERIMENTO):
        if "acrescimo_mensal" not in mk.usados(texto):
            problemas.append("Pedido genérico: o texto não traz o acréscimo mensal pedido ({{acrescimo_mensal}}).")
        if "vigencia" not in minusculo or "prorrogacao" not in minusculo:
            problemas.append("O texto não diz que o pedido é feito durante a vigência e antes da prorrogação.")
    if tipo is TipoTexto.APOSTILAMENTO:
        for nome, o_que in (("valor_mensal_novo", "o novo valor mensal"), ("inicio_efeitos", "a data de início dos efeitos")):
            if nome not in mk.usados(texto):
                problemas.append(f"A minuta do apostilamento não traz {o_que} ({{{{{nome}}}}}).")
        if not mk.normas_citadas(texto):
            problemas.append("A minuta do apostilamento não cita nenhuma norma da base curada.")
    if tipo is TipoTexto.RESUMO and len(texto) > LIMITE_DO_RESUMO:
        problemas.append(f"O resumo passa de {LIMITE_DO_RESUMO} caracteres e não cabe em uma página.")
    return problemas


def montar_mensagem(tipo: TipoTexto, contexto: Contexto) -> str:
    normas = "\n".join(
        f"- {{{{norma:{n.codigo}}}}} — {n.dispositivo} — {n.texto_resumo}" for n in contexto.normas.values()
    )
    marcadores = "\n".join(
        f"- {m.escrito} — {m.descricao} (hoje vale: {m.valor})" for m in contexto.marcadores.values() if m.valor is not None
    )
    fatos = "\n".join(f"- {fato}" for fato in contexto.fatos) or "- (nenhum)"
    return (
        f"TAREFA\n{instrucoes(tipo, contexto.modulo)}\n\n"
        f"PRODUTO\n{contexto.produto}\n\n"
        f"NORMAS_PERMITIDAS (cite só estas, sempre pelo marcador)\n{normas}\n\n"
        f"MARCADORES (use exatamente como estão; o valor de hoje é só para você entender o caso)\n{marcadores}\n\n"
        f"FATOS_DOCUMENTADOS (constam nos documentos validados do caso)\n{fatos}\n\n"
        'Devolva um JSON com o campo "markdown", contendo o texto em Markdown.'
    )


def redigir(ia: ClienteIA, modelo: str, tipo: TipoTexto, contexto: Contexto) -> tuple[str, str]:
    """Devolve (markdown com marcadores, hash do prompt). Levanta `ErroIA` se, em duas
    tentativas, a IA não entregar um texto que passe na conferência."""
    if not contexto.normas:
        raise ErroIA(
            "Não há norma conferida e em vigor na base curada. O redator só cita normas da base: "
            "cadastre e confira as normas antes de redigir."
        )
    sistema = prompt_sistema()
    mensagem = montar_mensagem(tipo, contexto)
    prompt_hash = hashlib.sha256(f"{sistema}\n\n{mensagem}".encode()).hexdigest()
    problemas: list[str] = []
    for tentativa in range(TENTATIVAS):
        pedido = mensagem
        if tentativa:
            pedido += (
                "\n\nSUA RESPOSTA ANTERIOR FOI RECUSADA pela conferência automática. Corrija e devolva o texto inteiro:\n"
                + "\n".join(f"- {p}" for p in problemas)
            )
        bruto = ia.gerar_json(
            modelo=modelo,
            sistema=sistema,
            mensagem=pedido,
            formato=TextoRedigido,
            referencia=referencia_da_ia("redator", contexto.modulo, tipo),
            esforco="high",
            max_tokens=MAX_TOKENS_REDACAO,
        )
        try:
            texto = TextoRedigido.model_validate_json(bruto).markdown.strip()
        except ValidationError as erro:
            problemas = [f"JSON fora do formato pedido: {erro.errors()[0]['msg']}"]
            continue
        problemas = validar_texto(tipo, texto, contexto.marcadores, contexto.normas)
        if not problemas:
            return texto, prompt_hash
    raise ErroIA(f"{ROTULOS[tipo]}: a IA não entregou um texto válido em {TENTATIVAS} tentativas. " + " ".join(problemas))
