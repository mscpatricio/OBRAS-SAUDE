"""Minimização de dados pessoais na ingestão (regra inegociável 7 — LGPD).

1. O CPF é retirado do texto *antes* de ele ser guardado ou enviado à IA: nenhum cálculo
   nem texto do dossiê precisa dele.
2. O nome do empregado é extraído só para o analista vinculá-lo ao posto. Concluído o
   vínculo, o nome é trocado pelas iniciais em todos os lugares onde a extração o gravou.
"""

from __future__ import annotations

import re

MARCA_CPF = "[CPF]"

# 000.000.000-00 (os pontos podem faltar), sem estar colado a outros dígitos
_CPF_COM_HIFEN = re.compile(r"(?<![\d.])\d{3}\.?\d{3}\.?\d{3}\s?-\s?\d{2}(?!\d)")
# Onze dígitos corridos: só é tratado como CPF se os dígitos verificadores conferirem
_ONZE_DIGITOS = re.compile(r"(?<![\d.,/-])\d{11}(?![\d.,/-])")


def _digitos_de_cpf_conferem(numero: str) -> bool:
    if len(set(numero)) == 1:
        return False
    for tamanho in (9, 10):
        soma = sum(int(d) * peso for d, peso in zip(numero[:tamanho], range(tamanho + 1, 1, -1)))
        if (soma * 10) % 11 % 10 != int(numero[tamanho]):
            return False
    return True


def ocultar_cpf(texto: str) -> str:
    """Troca todo CPF por uma marca. Um telefone de onze dígitos que por acaso passe na
    conferência também é ocultado — errar para o lado da proteção não prejudica o dossiê."""
    texto = _CPF_COM_HIFEN.sub(MARCA_CPF, texto or "")
    return _ONZE_DIGITOS.sub(lambda m: MARCA_CPF if _digitos_de_cpf_conferem(m.group()) else m.group(), texto)


def mascarar_nome(nome: str) -> str:
    """"Maria Aparecida de Souza" → "M. A. S." — o bastante para distinguir linhas na tela."""
    iniciais = [p[0].upper() for p in re.split(r"\s+", nome.strip()) if p and p.lower() not in ("de", "da", "do", "das", "dos", "e")]
    return " ".join(f"{i}." for i in iniciais) or "—"


def retirar_nomes(texto: str | None, nomes: list[str]) -> str | None:
    """Troca cada nome (inteiro, sem diferenciar maiúsculas) pelas iniciais dentro de um trecho."""
    if not texto:
        return texto
    for nome in sorted((n for n in nomes if n and n.strip()), key=len, reverse=True):
        padrao = r"\s+".join(re.escape(p) for p in nome.split())
        texto = re.sub(padrao, mascarar_nome(nome), texto, flags=re.IGNORECASE)
    return texto
