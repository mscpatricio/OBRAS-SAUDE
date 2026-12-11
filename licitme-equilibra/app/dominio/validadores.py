"""Validadores e normalizadores de dados brasileiros. Python puro."""

from __future__ import annotations

import re
import unicodedata
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

_PESOS_CNPJ = (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)


def limpar_cnpj(cnpj: str) -> str:
    """Remove a máscara e padroniza em maiúsculas (o CNPJ alfanumérico usa letras)."""
    return re.sub(r"[^0-9A-Za-z]", "", cnpj or "").upper()


def _digito_cnpj(base: str) -> int:
    # Cada caractere vale (código ASCII − 48): dígitos valem 0–9 e letras, 17–42.
    # A regra cobre o CNPJ numérico e o alfanumérico (emitido desde julho de 2026).
    pesos = _PESOS_CNPJ[-len(base):]
    soma = sum((ord(c) - 48) * p for c, p in zip(base, pesos))
    resto = soma % 11
    return 0 if resto < 2 else 11 - resto


def digitos_verificadores_cnpj(base: str) -> str:
    """Os dois dígitos verificadores dos 12 primeiros caracteres de um CNPJ."""
    d1 = _digito_cnpj(base)
    return f"{d1}{_digito_cnpj(base + str(d1))}"


def cnpj_valido(cnpj: str) -> bool:
    c = limpar_cnpj(cnpj)
    if not re.fullmatch(r"[0-9A-Z]{12}[0-9]{2}", c):
        return False
    if len(set(c)) == 1:
        return False
    return c[12:] == digitos_verificadores_cnpj(c[:12])


def formatar_cnpj(cnpj: str) -> str:
    c = limpar_cnpj(cnpj)
    if len(c) != 14:
        return cnpj
    return f"{c[:2]}.{c[2:5]}.{c[5:8]}/{c[8:12]}-{c[12:]}"


_PREPOSICOES = {"de", "da", "do", "das", "dos", "e"}


def chave_orgao(nome: str) -> str:
    """Chave de comparação de nomes de órgãos.

    Ignora acentos, caixa, pontuação, espaços repetidos e preposições, de modo que
    "Secretaria de Estado da Saúde" e "SECRETARIA DE ESTADO DE SAUDE" tenham a mesma chave.
    Serve para recusar o cadastro do mesmo órgão duas vezes; a identidade do órgão é o CNPJ.
    """
    sem_acento = unicodedata.normalize("NFKD", nome or "")
    sem_acento = "".join(c for c in sem_acento if not unicodedata.combining(c))
    palavras = re.sub(r"[^0-9a-z]+", " ", sem_acento.casefold()).split()
    return " ".join(p for p in palavras if p not in _PREPOSICOES)


def decimal_br(texto: str) -> Decimal:
    """Converte "12.345,67", "12345,67" ou "12345.67" em Decimal. Nunca passa por float.

    Um único ponto seguido de exatamente três dígitos ("12.345") é ambíguo — milhar no
    padrão brasileiro, decimal no padrão técnico — e é recusado em vez de adivinhado.
    """
    t = (texto or "").strip().replace("R$", "").replace(" ", "")
    if not t:
        raise ValueError("valor vazio")
    if "," in t:
        if t.count(",") > 1:
            raise ValueError(f"número inválido: {texto!r}")
        t = t.replace(".", "").replace(",", ".")
    elif t.count(".") > 1:
        if not re.fullmatch(r"-?\d{1,3}(\.\d{3})+", t):
            raise ValueError(f"número inválido: {texto!r}")
        t = t.replace(".", "")
    elif re.fullmatch(r"-?\d+\.\d{3}", t):
        raise ValueError("valor ambíguo: use vírgula para os decimais (ex.: 12.345,00)")
    try:
        valor = Decimal(t)
    except InvalidOperation as exc:
        raise ValueError(f"número inválido: {texto!r}") from exc
    if not valor.is_finite():
        raise ValueError(f"número inválido: {texto!r}")
    return valor


_CENTAVO = Decimal("0.01")


def formatar_brl(valor: Decimal | None) -> str:
    """Formata para exibição. O arredondamento (ROUND_HALF_UP, 2 casas) só acontece aqui."""
    if valor is None:
        return "—"
    v = valor.quantize(_CENTAVO, rounding=ROUND_HALF_UP)
    inteiro, _, centavos = f"{abs(v):,.2f}".partition(".")
    sinal = "-" if v < 0 else ""
    return f"{sinal}R$ {inteiro.replace(',', '.')},{centavos}"
