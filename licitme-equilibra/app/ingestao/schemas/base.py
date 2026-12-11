"""Peças comuns aos schemas de extração.

Cada dado extraído é um `Campo`: valor (sempre texto), página, trecho de origem e confiança.
A IA devolve o JSON; quem valida formato, limites e coerência é o Pydantic — e, se a
validação falhar, o extrator pede uma única correção (roteiro, seção 2: no máximo 2 tentativas).

Os valores ficam como texto porque a IA nunca calcula: datas em AAAA-MM-DD e números como
decimal com ponto. A conversão para `Decimal` acontece no motor, na Fase 4.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import ClassVar

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

from app.dominio.enums import TipoDado
from app.dominio.validadores import decimal_br

TAMANHO_TRECHO = 200


class ValorInvalido(ValueError):
    """O texto não está no formato do tipo do campo; a mensagem pode ir para a tela."""


# ------------------------------------------------------------------ formatos


def _decimal_de_ponto(texto: str) -> Decimal:
    if not re.fullmatch(r"-?\d+(\.\d+)?", texto):
        raise ValorInvalido('use número decimal com ponto, sem separador de milhar nem símbolo (ex.: "12345.67")')
    return Decimal(texto)


def _conferir_formato(tipo: TipoDado, texto: str) -> str:
    """Valida o valor no formato canônico (o que a IA deve devolver e o que fica gravado)."""
    if tipo is TipoDado.TEXTO:
        return texto
    if tipo is TipoDado.DATA:
        try:
            return date.fromisoformat(texto).isoformat()
        except ValueError:
            raise ValorInvalido('data fora do formato AAAA-MM-DD (ex.: "2026-03-01")') from None
    if tipo is TipoDado.INTEIRO:
        if not re.fullmatch(r"\d+", texto):
            raise ValorInvalido('use um número inteiro sem pontuação (ex.: "12")')
        return str(int(texto))
    numero = _decimal_de_ponto(texto)
    if tipo is TipoDado.DINHEIRO and -numero.as_tuple().exponent > 2:
        raise ValorInvalido("valor monetário com mais de duas casas decimais")
    return texto


def normalizar_digitado(tipo: TipoDado, texto: str) -> str:
    """Converte o que o analista digitou (formato brasileiro) para o formato canônico.

    Aceita "01/03/2026" ou "2026-03-01" para datas e "42.715,00" ou "42715.00" para números.
    É só troca de formato: nenhum valor é calculado aqui."""
    texto = " ".join((texto or "").split())
    if not texto:
        raise ValorInvalido("informe um valor ou use “Não consta”")
    if tipo is TipoDado.TEXTO:
        return texto
    if tipo is TipoDado.DATA:
        br = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", texto)
        if br:
            texto = f"{br.group(3)}-{int(br.group(2)):02d}-{int(br.group(1)):02d}"
        return _conferir_formato(tipo, texto)
    if tipo is TipoDado.INTEIRO:
        return _conferir_formato(tipo, texto.replace(".", ""))
    try:
        numero = decimal_br(texto.replace("%", "").replace("R$", "").strip())
    except (InvalidOperation, ValueError) as erro:
        raise ValorInvalido(f"{erro} — exemplo aceito: 42.715,00") from None
    if tipo is TipoDado.DINHEIRO:
        if -numero.as_tuple().exponent > 2:
            raise ValorInvalido("valor monetário com mais de duas casas decimais")
        return f"{numero:.2f}"
    return format(numero, "f")


# ------------------------------------------------------------------ campo


class Campo(BaseModel):
    """Um dado extraído do documento, com a prova de onde saiu."""

    model_config = ConfigDict(extra="forbid")

    TIPO: ClassVar[TipoDado] = TipoDado.TEXTO
    PESSOAL: ClassVar[bool] = False

    valor: str | None
    pagina: int | None
    trecho_origem: str | None
    confianca: float

    @field_validator("valor", "trecho_origem")
    @classmethod
    def _vazio_e_nulo(cls, texto: str | None) -> str | None:
        texto = texto.strip() if texto else None
        return texto or None

    @field_validator("trecho_origem")
    @classmethod
    def _limitar_trecho(cls, texto: str | None) -> str | None:
        return texto[:TAMANHO_TRECHO] if texto else texto

    @field_validator("confianca")
    @classmethod
    def _entre_zero_e_um(cls, confianca: float) -> float:
        if not 0 <= confianca <= 1:
            raise ValueError("confianca deve estar entre 0 e 1")
        return confianca

    @field_validator("pagina")
    @classmethod
    def _pagina_positiva(cls, pagina: int | None) -> int | None:
        if pagina is not None and pagina < 1:
            raise ValueError("pagina começa em 1")
        return pagina

    @model_validator(mode="after")
    def _coerencia(self) -> Campo:
        if self.valor is None:
            # Campo ausente: confiança zero, para a ausência ser confirmada por uma pessoa
            self.confianca = 0.0
            return self
        try:
            self.valor = _conferir_formato(self.TIPO, self.valor)
        except ValorInvalido as erro:
            raise ValueError(f"valor {self.valor!r}: {erro}") from None
        return self

    @classmethod
    def ausente(cls) -> Campo:
        return cls(valor=None, pagina=None, trecho_origem=None, confianca=0.0)


class CampoTexto(Campo):
    """Texto copiado do documento, sem reescrever."""

    TIPO = TipoDado.TEXTO


class CampoPessoal(Campo):
    """Nome da pessoa, como escrito no documento."""

    # Dado pessoal (LGPD): mascarado depois do vínculo empregado → posto
    TIPO = TipoDado.TEXTO
    PESSOAL = True


class CampoData(Campo):
    """Data. O valor vai no formato AAAA-MM-DD (ex.: "2026-03-01")."""

    TIPO = TipoDado.DATA


class CampoDinheiro(Campo):
    """Valor em reais. O valor vai como string decimal com ponto, sem "R$" e sem separador de
    milhar (ex.: "12345.67")."""

    TIPO = TipoDado.DINHEIRO


class CampoPercentual(Campo):
    """Percentual. O valor vai como string decimal com ponto, sem o símbolo "%" (ex.: "8.33"
    para 8,33%)."""

    TIPO = TipoDado.PERCENTUAL


class CampoInteiro(Campo):
    """Número inteiro, só com dígitos (ex.: "12")."""

    TIPO = TipoDado.INTEIRO


class CampoDecimal(Campo):
    """Número. O valor vai como string decimal com ponto (ex.: "44" ou "36.5")."""

    TIPO = TipoDado.DECIMAL


# ------------------------------------------------------------------ estrutura


class Bloco(BaseModel):
    """Base dos schemas e dos itens de lista."""

    model_config = ConfigDict(extra="forbid")

    # Item de lista que abre uma seção própria na tela ("Posto 1"); os demais só prefixam o rótulo
    FORMA_GRUPO: ClassVar[bool] = False
    NOME_DO_ITEM: ClassVar[str] = "Item"

    def titulo(self, posicao: int) -> str:
        return f"{self.NOME_DO_ITEM} {posicao}"

    @classmethod
    def vazio(cls):
        """Instância sem nenhum dado: campos ausentes e listas vazias (preenchimento manual)."""
        dados = {}
        for nome, info in cls.model_fields.items():
            tipo = info.annotation
            if isinstance(tipo, type) and issubclass(tipo, Campo):
                dados[nome] = tipo.ausente()
            elif isinstance(tipo, type) and issubclass(tipo, Bloco):
                dados[nome] = tipo.vazio()
            else:
                dados[nome] = []
        return cls(**dados)


@dataclass(frozen=True)
class CampoPlano:
    """Um `Campo` com o endereço dele dentro do schema."""

    caminho: str  # "postos[0].itens[2].valor"
    grupo: str  # "Posto 1 · Servente de limpeza"
    rotulo: str  # "1 · Salário-base — Valor"
    campo: Campo


def achatar(bloco: Bloco, caminho: str = "", grupo: str = "", prefixo: str = "") -> Iterator[CampoPlano]:
    """Percorre o schema preenchido, na ordem de declaração, e devolve cada `Campo`.

    Valores simples (texto, literais) identificam a linha — a função de um posto, a descrição
    de uma rubrica — e não são campos validáveis."""
    for nome, info in type(bloco).model_fields.items():
        valor = getattr(bloco, nome)
        rota = f"{caminho}.{nome}" if caminho else nome
        titulo = info.title or nome
        if isinstance(valor, Campo):
            yield CampoPlano(rota, grupo, f"{prefixo}{titulo}", valor)
        elif isinstance(valor, Bloco):
            yield from achatar(valor, rota, grupo, f"{prefixo}{titulo} — ")
        elif isinstance(valor, list):
            for i, item in enumerate(valor):
                nome_item = item.titulo(i + 1)
                if item.FORMA_GRUPO:
                    yield from achatar(item, f"{rota}[{i}]", " › ".join(p for p in (grupo, nome_item) if p), "")
                else:
                    yield from achatar(item, f"{rota}[{i}]", grupo, f"{prefixo}{nome_item} — ")
