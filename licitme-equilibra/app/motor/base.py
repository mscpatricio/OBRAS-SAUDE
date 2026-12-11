"""Peças comuns do motor: número com origem, memória de cálculo, arredondamento e períodos.

Regras que este módulo impõe a todos os outros:

- **Só `Decimal`.** `float` é recusado na entrada; nada é arredondado antes da saída.
- **Arredondamento** `ROUND_HALF_UP` com 2 casas, só na saída (`arredondar`).
- **Rastreabilidade.** Todo número que entra no motor é um `Valor`: o número e a sua `Origem`
  (documento + página + campo, parâmetro da base curada, ou premissa do analista). Todo número
  que o motor produz entra na memória de cálculo com a fórmula e os códigos das linhas de que
  depende. A memória é, portanto, uma árvore fechada: `conferir_memoria` prova isso.
"""

from __future__ import annotations

import calendar
from collections.abc import Callable, Iterable
from dataclasses import dataclass, fields, is_dataclass
from datetime import date
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal, InvalidOperation, localcontext
from enum import Enum, StrEnum
from functools import wraps
from typing import Any

CENTAVO = Decimal("0.01")
ZERO = Decimal(0)
CEM = Decimal(100)
DOZE = Decimal(12)
DIAS_DO_MES_COMERCIAL = Decimal(30)
PRECISAO = 28  # algarismos significativos nas contas intermediárias


class ErroDeCalculo(ValueError):
    """Entrada inválida ou incompleta: o cálculo para em vez de produzir número sem base."""


def com_contexto_do_motor[**P, R](funcao: Callable[P, R]) -> Callable[P, R]:
    """Faz o cálculo rodar sempre com a mesma precisão decimal, qualquer que seja a
    configuração do processo que o chamou. Assim o mesmo caso dá o mesmo resultado sempre."""

    @wraps(funcao)
    def embrulho(*args: P.args, **kwargs: P.kwargs) -> R:
        with localcontext() as contexto:
            contexto.prec = PRECISAO
            contexto.rounding = ROUND_HALF_EVEN
            return funcao(*args, **kwargs)

    return embrulho


def para_decimal(valor: Any, nome: str = "valor") -> Decimal:
    """Aceita `Decimal`, `int` e texto numérico. `float` e `bool` são erro."""
    if isinstance(valor, (bool, float)):
        raise ErroDeCalculo(f"{nome}: use Decimal ou texto, nunca float ({valor!r}).")
    if isinstance(valor, Decimal):
        numero = valor
    elif isinstance(valor, int):
        numero = Decimal(valor)
    elif isinstance(valor, str):
        try:
            numero = Decimal(valor)
        except InvalidOperation:
            raise ErroDeCalculo(f"{nome}: {valor!r} não é um número.") from None
    else:
        raise ErroDeCalculo(f"{nome}: tipo não aceito ({type(valor).__name__}).")
    if not numero.is_finite():
        raise ErroDeCalculo(f"{nome}: número inválido ({valor!r}).")
    return numero


def arredondar(valor: Decimal) -> Decimal:
    """Duas casas, ROUND_HALF_UP. Usado só nos números de saída."""
    with localcontext() as contexto:
        contexto.prec = PRECISAO
        return valor.quantize(CENTAVO, rounding=ROUND_HALF_UP)


# ---------------------------------------------------------------- origem


class TipoOrigem(StrEnum):
    DOCUMENTO = "documento"
    BASE_CURADA = "base_curada"
    FORMULA = "formula"
    PREMISSA = "premissa"


@dataclass(frozen=True)
class Origem:
    """De onde vem um número. Use os construtores `de_documento`, `de_base_curada`,
    `de_formula` e `de_premissa`."""

    tipo: TipoOrigem
    documento: str | None = None
    pagina: int | None = None
    campo: str | None = None
    tabela: str | None = None
    chave: str | None = None
    fonte: str | None = None
    conferido_em: date | None = None
    formula: str | None = None
    operandos: tuple[str, ...] = ()
    descricao: str | None = None

    @classmethod
    def de_documento(cls, documento: str, pagina: int, campo: str) -> Origem:
        """Dado extraído de um documento do caso: qual documento, em que página, que campo."""
        if not documento or not campo:
            raise ErroDeCalculo("Origem em documento exige o documento e o campo.")
        if isinstance(pagina, bool) or not isinstance(pagina, int) or pagina < 1:
            raise ErroDeCalculo(f"Origem em documento exige a página (recebido: {pagina!r}).")
        return cls(TipoOrigem.DOCUMENTO, documento=documento, pagina=pagina, campo=campo)

    @classmethod
    def de_base_curada(
        cls, tabela: str, chave: str, fonte: str, conferido_em: date | None
    ) -> Origem:
        """Parâmetro da base curada. Sem data de conferência, o parâmetro não pode ser usado."""
        if not tabela or not chave or not fonte:
            raise ErroDeCalculo("Origem na base curada exige tabela, chave e fonte.")
        if conferido_em is None:
            raise ErroDeCalculo(
                f"Parâmetro {tabela}/{chave} ainda não foi conferido na base curada: "
                "confira a fonte e registre a data antes de usá-lo em cálculo."
            )
        return cls(
            TipoOrigem.BASE_CURADA,
            tabela=tabela,
            chave=chave,
            fonte=fonte,
            conferido_em=conferido_em,
        )

    @classmethod
    def de_formula(cls, formula: str, *operandos: str) -> Origem:
        """Número calculado: a fórmula e os códigos das linhas da memória que ela usa."""
        if not formula:
            raise ErroDeCalculo("Origem por fórmula exige a fórmula.")
        return cls(TipoOrigem.FORMULA, formula=formula, operandos=tuple(operandos))

    @classmethod
    def de_premissa(cls, descricao: str) -> Origem:
        """Dado informado pelo analista que não está em documento nem na base curada
        (ex.: data provável do aditivo). Aparece na memória identificado como premissa."""
        if not descricao:
            raise ErroDeCalculo("Premissa exige a descrição do que foi assumido.")
        return cls(TipoOrigem.PREMISSA, descricao=descricao)

    def descrever(self) -> str:
        if self.tipo is TipoOrigem.DOCUMENTO:
            return f"{self.documento}, p. {self.pagina}, campo “{self.campo}”"
        if self.tipo is TipoOrigem.BASE_CURADA:
            assert self.conferido_em is not None
            return (
                f"base curada: {self.tabela}/{self.chave} — fonte: {self.fonte} "
                f"(conferido em {self.conferido_em:%d/%m/%Y})"
            )
        if self.tipo is TipoOrigem.FORMULA:
            return f"fórmula: {self.formula}"
        return f"premissa do analista: {self.descricao}"


@dataclass(frozen=True)
class Valor:
    """Um número de entrada e a sua origem. É o único jeito de um número entrar no motor."""

    valor: Decimal
    origem: Origem

    def __post_init__(self) -> None:
        if not isinstance(self.origem, Origem):
            raise ErroDeCalculo("Todo valor de entrada precisa de uma Origem.")
        object.__setattr__(self, "valor", para_decimal(self.valor))


@dataclass(frozen=True)
class Data:
    """Uma data de entrada e a sua origem."""

    valor: date
    origem: Origem

    def __post_init__(self) -> None:
        if not isinstance(self.origem, Origem):
            raise ErroDeCalculo("Toda data de entrada precisa de uma Origem.")
        if not isinstance(self.valor, date):
            raise ErroDeCalculo(f"Data inválida: {self.valor!r}.")


def inteiro_positivo(v: Valor, nome: str) -> int:
    """Quantidades (empregados, postos) são inteiros maiores que zero."""
    if v.valor != v.valor.to_integral_value() or v.valor < 1:
        raise ErroDeCalculo(f"{nome}: deve ser um inteiro maior que zero ({v.valor}).")
    return int(v.valor)


# ---------------------------------------------------------------- memória de cálculo


class Unidade(StrEnum):
    REAIS = "R$"
    PERCENTUAL = "%"
    FATOR = "fator"
    QUANTIDADE = "qtd"
    MESES = "meses"
    HORAS = "h"
    DIAS = "dias"
    INDICE = "índice"
    DATA = "data"


@dataclass(frozen=True)
class LinhaMemoria:
    """Uma linha da memória de cálculo. `valor` é exato; `exibido` é o que vai ao papel."""

    codigo: str
    descricao: str
    valor: Decimal | date
    unidade: Unidade
    origem: Origem

    @property
    def exibido(self) -> Decimal | date:
        if self.unidade is Unidade.REAIS and isinstance(self.valor, Decimal):
            return arredondar(self.valor)
        return self.valor


class Memoria:
    """Acumula as linhas na ordem em que são calculadas. Uma fórmula só pode citar linhas
    que já existem — por isso a memória nunca tem referência solta nem circular."""

    def __init__(self) -> None:
        self._linhas: dict[str, LinhaMemoria] = {}

    def __contains__(self, codigo: str) -> bool:
        return codigo in self._linhas

    def _guardar(self, linha: LinhaMemoria) -> str:
        if linha.codigo in self._linhas:
            raise ErroDeCalculo(f"Linha duplicada na memória de cálculo: {linha.codigo}.")
        if linha.origem.tipo is TipoOrigem.FORMULA:
            soltos = [o for o in linha.origem.operandos if o not in self._linhas]
            if soltos:
                raise ErroDeCalculo(
                    f"A linha {linha.codigo} usa valores que não estão na memória: "
                    + ", ".join(soltos)
                )
        self._linhas[linha.codigo] = linha
        return linha.codigo

    def entrada(self, codigo: str, descricao: str, v: Valor, unidade: Unidade) -> str:
        return self._guardar(LinhaMemoria(codigo, descricao, v.valor, unidade, v.origem))

    def data(self, codigo: str, descricao: str, d: Data) -> str:
        return self._guardar(LinhaMemoria(codigo, descricao, d.valor, Unidade.DATA, d.origem))

    def calculo(
        self,
        codigo: str,
        descricao: str,
        valor: Decimal | date,
        unidade: Unidade,
        formula: str,
        *operandos: str,
    ) -> str:
        origem = Origem.de_formula(formula, *operandos)
        return self._guardar(LinhaMemoria(codigo, descricao, valor, unidade, origem))

    def incorporar(self, linhas: Iterable[LinhaMemoria]) -> None:
        """Traz a memória de outro cálculo (ex.: a planilha usada na repactuação)."""
        for linha in linhas:
            self._guardar(linha)

    def valor(self, codigo: str) -> Decimal | date:
        return self._linhas[codigo].valor

    @property
    def linhas(self) -> tuple[LinhaMemoria, ...]:
        return tuple(self._linhas.values())


def conferir_memoria(linhas: Iterable[LinhaMemoria]) -> None:
    """Prova que a memória é uma árvore fechada: códigos únicos e toda fórmula apoiada em
    linhas anteriores. Levanta `ErroDeCalculo` se não for."""
    vistos: set[str] = set()
    for linha in linhas:
        if linha.codigo in vistos:
            raise ErroDeCalculo(f"Linha duplicada na memória de cálculo: {linha.codigo}.")
        if linha.origem.tipo is TipoOrigem.FORMULA:
            for operando in linha.origem.operandos:
                if operando not in vistos:
                    raise ErroDeCalculo(
                        f"A linha {linha.codigo} cita {operando}, que não a antecede na memória."
                    )
        vistos.add(linha.codigo)


def origens_primarias(linhas: Iterable[LinhaMemoria], codigo: str) -> tuple[LinhaMemoria, ...]:
    """As folhas da árvore de um número: os dados de documento, base curada ou premissa de que
    ele depende, direta ou indiretamente."""
    indice = {linha.codigo: linha for linha in linhas}
    if codigo not in indice:
        raise ErroDeCalculo(f"Não há linha {codigo} na memória de cálculo.")
    folhas: dict[str, LinhaMemoria] = {}
    pendentes = [codigo]
    visitados: set[str] = set()
    while pendentes:
        atual = pendentes.pop()
        if atual in visitados:
            continue
        visitados.add(atual)
        linha = indice[atual]
        if linha.origem.tipo is TipoOrigem.FORMULA:
            pendentes.extend(linha.origem.operandos)
        else:
            folhas[atual] = linha
    return tuple(linha for linha in indice.values() if linha.codigo in folhas)


def formatar_numero(linha: LinhaMemoria) -> str:
    """Número de uma linha no padrão brasileiro, para a memória impressa."""
    valor = linha.exibido
    if isinstance(valor, date):
        return f"{valor:%d/%m/%Y}"
    if linha.unidade is Unidade.REAIS:
        texto = f"{valor:,.2f}"
    else:
        texto = f"{valor:,.6f}".rstrip("0").rstrip(".") if valor % 1 else f"{valor:,.0f}"
    texto = texto.replace(",", "§").replace(".", ",").replace("§", ".")
    if linha.unidade is Unidade.REAIS:
        return f"R$ {texto}"
    if linha.unidade is Unidade.PERCENTUAL:
        return f"{texto}%"
    if linha.unidade in (Unidade.FATOR, Unidade.QUANTIDADE, Unidade.INDICE):
        return texto
    return f"{texto} {linha.unidade.value}"


def formatar_memoria(linhas: Iterable[LinhaMemoria]) -> str:
    """Memória de cálculo em texto: código, descrição, valor e origem de cada número."""
    saida = []
    for linha in linhas:
        saida.append(f"[{linha.codigo}] {linha.descricao} = {formatar_numero(linha)}")
        detalhe = linha.origem.descrever()
        if linha.origem.operandos:
            detalhe += "  ← " + ", ".join(linha.origem.operandos)
        saida.append(f"    {detalhe}")
    return "\n".join(saida)


# ---------------------------------------------------------------- períodos


def somar_meses(dia: date, meses: int) -> date:
    """Mesma data `meses` adiante; se o dia não existir no mês de destino, o último dia dele."""
    total = dia.year * 12 + (dia.month - 1) + meses
    ano, mes = divmod(total, 12)
    ultimo = calendar.monthrange(ano, mes + 1)[1]
    return date(ano, mes + 1, min(dia.day, ultimo))


def meses_e_dias(inicio: date, fim: date) -> tuple[int, int]:
    """Meses completos e dias restantes de `inicio` (inclusive) até `fim` (exclusive)."""
    if fim <= inicio:
        return 0, 0
    meses = (fim.year - inicio.year) * 12 + (fim.month - inicio.month)
    if somar_meses(inicio, meses) > fim:
        meses -= 1
    return meses, (fim - somar_meses(inicio, meses)).days


def meses_fracionados(inicio: date, fim: date) -> Decimal:
    """Período em meses: meses completos + dias restantes ÷ 30 (mês comercial)."""
    meses, dias = meses_e_dias(inicio, fim)
    return Decimal(meses) + Decimal(dias) / DIAS_DO_MES_COMERCIAL


def registrar_retroativo(
    memoria: Memoria,
    *,
    acrescimo_mensal: str,
    inicio: Data,
    fim: Data,
    descricao_inicio: str,
) -> tuple[Decimal, Decimal]:
    """Retroativo = acréscimo mensal × meses entre o início dos efeitos e a data provável do
    aditivo. Registra as linhas na memória e devolve (meses, valor arredondado)."""
    cod_inicio = memoria.data("RETRO_INICIO", descricao_inicio, inicio)
    cod_fim = memoria.data("RETRO_FIM", "Data provável do aditivo ou apostilamento", fim)
    meses = meses_fracionados(inicio.valor, fim.valor)
    cod_meses = memoria.calculo(
        "RETRO_MESES",
        "Meses retroativos (meses completos + dias ÷ 30)",
        meses,
        Unidade.MESES,
        f"meses de {cod_inicio} até {cod_fim}",
        cod_inicio,
        cod_fim,
    )
    mensal = memoria.valor(acrescimo_mensal)
    assert isinstance(mensal, Decimal)
    retroativo = arredondar(mensal * meses)
    memoria.calculo(
        "RETROATIVO",
        "Valor retroativo",
        retroativo,
        Unidade.REAIS,
        f"{acrescimo_mensal} × {cod_meses}",
        acrescimo_mensal,
        cod_meses,
    )
    return meses, retroativo


# ---------------------------------------------------------------- saída


def para_json(objeto: Any) -> Any:
    """Converte resultados do motor em dados graváveis em JSON (`calculos.saida_json`).
    `Decimal` vira texto, para não perder exatidão."""
    if isinstance(objeto, Enum):
        return objeto.value
    if objeto is None or isinstance(objeto, (bool, int, str)):
        return objeto
    if isinstance(objeto, Decimal):
        return format(objeto, "f")
    if isinstance(objeto, date):
        return objeto.isoformat()
    if is_dataclass(objeto) and not isinstance(objeto, type):
        return {campo.name: para_json(getattr(objeto, campo.name)) for campo in fields(objeto)}
    if isinstance(objeto, dict):
        return {str(chave): para_json(valor) for chave, valor in objeto.items()}
    if isinstance(objeto, (list, tuple)):
        return [para_json(item) for item in objeto]
    raise ErroDeCalculo(f"Tipo sem representação em JSON: {type(objeto).__name__}.")
