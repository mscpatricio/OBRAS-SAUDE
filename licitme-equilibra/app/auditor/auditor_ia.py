"""M4 — Auditor de IA. Aponta; não corrige e não decide (quem decide é a revisão humana).

Compara os textos finais (marcadores já trocados) com os dados extraídos e os cálculos e
devolve achados com gravidade e trecho. O Python confere se cada trecho citado existe mesmo
no texto — achado sobre trecho que não existe é marcado como não localizado.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ValidationError

from app.ia.cliente import ClienteIA, ErroIA

PROMPT = Path(__file__).parent / "prompts" / "auditor_system.md"
MAX_TOKENS_AUDITORIA = 16_000
TENTATIVAS = 2
GRAVIDADES = ("bloqueante", "importante", "sugestao")


class Achado(BaseModel):
    gravidade: Literal["bloqueante", "importante", "sugestao"]
    trecho: str
    problema: str
    evidencia: str


class Parecer(BaseModel):
    achados: list[Achado]


def prompt_sistema() -> str:
    return PROMPT.read_text("utf-8").strip()


def montar_mensagem(textos: dict[str, str], dados_extraidos: list[str], calculos: list[str], normas: list[str]) -> str:
    texto = "\n\n".join(f"=== {titulo} ===\n{corpo}" for titulo, corpo in textos.items())
    return (
        f"TEXTO\n{texto}\n\n"
        "DADOS_EXTRAIDOS (documento, página — campo: valor)\n" + "\n".join(f"- {d}" for d in dados_extraidos) + "\n\n"
        "CALCULOS (saída do motor de cálculo)\n" + "\n".join(f"- {c}" for c in calculos) + "\n\n"
        "NORMAS_PERMITIDAS\n" + "\n".join(f"- {n}" for n in normas) + "\n\n"
        'Devolva um JSON com o campo "achados". Em "trecho", copie o trecho do TEXTO exatamente como está.'
    )


def _normalizar(texto: str) -> str:
    return " ".join(texto.split()).lower()


def auditar(
    ia: ClienteIA,
    modelo: str,
    *,
    textos: dict[str, str],
    dados_extraidos: list[str],
    calculos: list[str],
    normas: list[str],
    referencia: str = "auditor",
) -> tuple[list[dict], str]:
    """Devolve (achados, hash do prompt). Cada achado ganha `localizado`: o trecho citado
    existe em algum dos textos?"""
    sistema = prompt_sistema()
    mensagem = montar_mensagem(textos, dados_extraidos, calculos, normas)
    prompt_hash = hashlib.sha256(f"{sistema}\n\n{mensagem}".encode()).hexdigest()
    erro_anterior = ""
    for tentativa in range(TENTATIVAS):
        pedido = mensagem
        if tentativa:
            pedido += f"\n\nSUA RESPOSTA ANTERIOR NÃO ERA UM JSON VÁLIDO: {erro_anterior}. Devolva só o JSON pedido."
        bruto = ia.gerar_json(
            modelo=modelo,
            sistema=sistema,
            mensagem=pedido,
            formato=Parecer,
            referencia=referencia,
            esforco="high",
            max_tokens=MAX_TOKENS_AUDITORIA,
        )
        try:
            parecer = Parecer.model_validate_json(bruto)
        except ValidationError as erro:
            erro_anterior = erro.errors()[0]["msg"]
            continue
        corpo = _normalizar(" ".join(textos.values()))
        achados = []
        for achado in parecer.achados:
            trecho = _normalizar(achado.trecho)
            achados.append({**achado.model_dump(), "localizado": bool(trecho) and trecho in corpo})
        return achados, prompt_hash
    raise ErroIA(f"O auditor de IA não devolveu um parecer válido em {TENTATIVAS} tentativas: {erro_anterior}")
