"""Texto do documento como a IA o recebe e como o Python o confere."""

from __future__ import annotations

import re
import unicodedata


def montar_documento(paginas: list[str]) -> str:
    """Texto com a marca de cada página — é por ela que a IA informa a `pagina` de cada campo."""
    partes = [f"=== PÁGINA {n} ===\n{texto}" for n, texto in enumerate(paginas, 1)]
    return "<documento>\n" + "\n\n".join(partes) + "\n</documento>"


def _normalizar(texto: str) -> str:
    """Sem diferença de caixa, de espaços e de composição de acentos."""
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", texto)).strip().casefold()


def trecho_esta_na_pagina(trecho: str | None, pagina: int | None, paginas: list[str]) -> bool:
    """O trecho de origem citado existe, de fato, na página citada?

    É a conferência determinística contra invenção: campo cujo trecho não é encontrado
    nunca é aceito automaticamente — vai para a validação humana."""
    if not trecho or pagina is None or not 1 <= pagina <= len(paginas):
        return False
    return _normalizar(trecho) in _normalizar(paginas[pagina - 1])
