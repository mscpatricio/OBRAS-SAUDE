"""Base de incidência dos percentuais da planilha da proposta.

A planilha do cliente traz, por rubrica, o percentual e o valor em reais — mas não diz sobre
o que o percentual incide (o 13º é 8,33% do módulo 1; os encargos, 36,80% do módulo 1 mais o
submódulo 2.1). Sem a base, a planilha não pode ser recalculada com o piso novo.

Aqui o Python testa as bases usuais da IN 05/2017, na ordem em que os módulos se formam, e
propõe a que reproduz o valor impresso na planilha, ao centavo. É conferência aritmética: se
nenhuma base reproduz o valor (ex.: vale-transporte = custo − 6% do salário), a rubrica fica
sem proposta e o analista informa como ela é calculada. A proposta nunca é usada sem passar
pela tela do analista, e a planilha recalculada tem de fechar com o valor contratado.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from app.motor.base import CEM, ZERO, ErroDeCalculo, Valor, arredondar
from app.motor.planilha_in05 import AGREGADOS, GRUPOS

FIXO = "fixo"
PERCENTUAL = "percentual"
FIXO_MAIS_PERCENTUAL = "fixo_mais_percentual"
FORMAS = (FIXO, PERCENTUAL, FIXO_MAIS_PERCENTUAL)

# Bases acumuladas usuais, da menor para a maior. A primeira que reproduz o valor é a proposta.
_ACUMULADAS: tuple[tuple[str, ...], ...] = (
    ("M1",),
    ("M1", "M2.1"),
    ("M1", "M2.1", "M2.2"),
    ("M1", "M2"),
    ("M1", "M2", "M3"),
    ("M1", "M2", "M3", "M4"),
    ("M1", "M2", "M3", "M4", "M5"),
)


@dataclass(frozen=True)
class RubricaLida:
    """Uma linha da planilha como veio do documento."""

    codigo: str
    grupo: str
    descricao: str
    valor: Valor
    percentual: Valor | None = None

    def __post_init__(self) -> None:
        if self.grupo not in GRUPOS:
            raise ErroDeCalculo(f"Rubrica {self.codigo}: grupo desconhecido ({self.grupo}).")


@dataclass(frozen=True)
class Incidencia:
    codigo: str
    forma: str
    base: tuple[str, ...]
    # Todas as bases candidatas para o grupo da rubrica (o analista escolhe entre elas)
    candidatas: tuple[tuple[str, ...], ...]
    # As que reproduzem o valor impresso na planilha
    conferem: tuple[tuple[str, ...], ...]
    resolvida: bool
    observacao: str = ""


def codigos_das_rubricas(grupos: Sequence[str]) -> tuple[str, ...]:
    """Código de cada rubrica pela posição dentro do grupo: 1.A, 1.B, 2.1.A…"""
    contagem: dict[str, int] = {}
    codigos = []
    for grupo in grupos:
        n = contagem.get(grupo, 0)
        contagem[grupo] = n + 1
        if n >= 26:
            raise ErroDeCalculo(f"Grupo {grupo}: mais de 26 rubricas.")
        codigos.append(f"{grupo}.{chr(ord('A') + n)}")
    return tuple(codigos)


def bases_candidatas(grupo: str, anteriores: Sequence[RubricaLida]) -> tuple[tuple[str, ...], ...]:
    """Bases que um item do `grupo` pode usar: módulos já fechados e itens que vêm antes dele."""
    posicao = GRUPOS.index(grupo)
    fechados = set(GRUPOS[:posicao])
    candidatas = [b for b in _ACUMULADAS if all(fechados.issuperset(AGREGADOS[m]) for m in b)]
    if grupo == "6":
        # Lucro costuma incidir sobre o custo mais os custos indiretos já calculados
        no_grupo = [r.codigo for r in anteriores if r.grupo == "6"]
        if no_grupo and candidatas:
            candidatas.append((*candidatas[-1], *no_grupo))
    # Item isolado do módulo 1 (adicional sobre o salário-base; desconto do vale-transporte).
    # Com um item só no módulo 1, "M1" já é ele — exceto dentro do próprio módulo 1.
    do_modulo_1 = [r.codigo for r in anteriores if r.grupo == "1"]
    if len(do_modulo_1) > 1 or grupo == "1":
        candidatas.extend((codigo,) for codigo in do_modulo_1)
    return tuple(candidatas)


def propor_incidencias(rubricas: Sequence[RubricaLida]) -> tuple[Incidencia, ...]:
    """Para cada rubrica com percentual, a base que reproduz o valor da planilha."""
    codigos = [r.codigo for r in rubricas]
    if len(set(codigos)) != len(codigos):
        raise ErroDeCalculo("Há rubricas com o mesmo código na planilha.")
    valores: dict[str, Decimal] = {}
    propostas: dict[str, Incidencia] = {}
    vistas: list[RubricaLida] = []
    prontos: set[str] = set()

    for grupo in GRUPOS:
        for rubrica in (r for r in rubricas if r.grupo == grupo):
            candidatas = bases_candidatas(grupo, vistas)
            if rubrica.percentual is None:
                valores[rubrica.codigo] = rubrica.valor.valor
                propostas[rubrica.codigo] = Incidencia(rubrica.codigo, FIXO, (), candidatas, (), True)
            else:
                alvo = arredondar(rubrica.valor.valor)
                conferem = []
                for base in candidatas:
                    soma = sum((valores[b] for b in base), ZERO)
                    if arredondar(rubrica.percentual.valor / CEM * soma) == alvo:
                        conferem.append(base)
                if conferem:
                    base = conferem[0]
                    valores[rubrica.codigo] = rubrica.percentual.valor / CEM * sum((valores[b] for b in base), ZERO)
                    observacao = (
                        f"{len(conferem)} bases reproduzem o valor da planilha; proposta: a menor. Confirme."
                        if len(conferem) > 1
                        else ""
                    )
                    propostas[rubrica.codigo] = Incidencia(
                        rubrica.codigo, PERCENTUAL, base, candidatas, tuple(conferem), True, observacao
                    )
                else:
                    valores[rubrica.codigo] = rubrica.valor.valor
                    propostas[rubrica.codigo] = Incidencia(
                        rubrica.codigo,
                        FIXO,
                        (),
                        candidatas,
                        (),
                        False,
                        "Nenhuma base usual reproduz o valor da planilha com este percentual: "
                        "informe como a rubrica é calculada.",
                    )
            vistas.append(rubrica)
        prontos.add(grupo)
        for agregado, grupos in AGREGADOS.items():
            if agregado not in valores and prontos.issuperset(grupos):
                valores[agregado] = sum((valores[r.codigo] for r in vistas if r.grupo in grupos), ZERO)
    return tuple(propostas[r.codigo] for r in rubricas)
