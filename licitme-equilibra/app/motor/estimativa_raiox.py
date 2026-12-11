"""Regra 2.8 — Estimativa do Raio-X.

Com dados mínimos de um contrato (valor mensal, postos e escala, índice), estima a faixa do
acréscimo por instrumento em três cenários: mínimo, provável e máximo. **É estimativa**: serve
para a conversa comercial e para priorizar a carteira; o valor de um pedido só sai do cálculo
feito com os documentos (regras 2.1 a 2.6).

Nenhuma premissa está no código. Chegam como dados, cada uma com a sua origem:

- participação da mão de obra no valor mensal (%);
- variação esperada da CCT (%);
- jornada máxima semanal em cada cenário e dias de trabalho por semana (revisão 6x1);
- variação esperada do índice de reajuste (%).

Fórmulas, por cenário:

    repactuação  = valor mensal × participação da mão de obra × variação da CCT
    revisão 6x1  = Σ postos em 6x1 [ postos × max(necessários − atuais, 0) ] × custo por trabalhador
                   necessários por posto = max(horas de cobertura ÷ jornada máxima,
                                               dias de cobertura ÷ dias de trabalho)   (regra 2.3)
                   custo por trabalhador = valor mensal × participação ÷ total de trabalhadores
    reajuste     = valor mensal × variação do índice

O cenário mínimo combina as premissas mínimas; o máximo, as máximas. O total soma os
instrumentos cabíveis. Anual = 12 × mensal (já arredondado).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum

from app.dominio.enums import Escala
from app.motor.base import (
    CEM,
    DOZE,
    ZERO,
    ErroDeCalculo,
    LinhaMemoria,
    Memoria,
    Unidade,
    Valor,
    arredondar,
    com_contexto_do_motor,
    inteiro_positivo,
)

ROTULO = "ESTIMATIVA"
CENARIOS = ("minimo", "provavel", "maximo")
_SUFIXO = {"minimo": "MIN", "provavel": "PROV", "maximo": "MAX"}
_NOME = {"minimo": "mínimo", "provavel": "provável", "maximo": "máximo"}


class Instrumento(StrEnum):
    REPACTUACAO = "repactuacao"
    REVISAO_6X1 = "revisao_6x1"
    REAJUSTE = "reajuste"


@dataclass(frozen=True)
class Faixa:
    """Uma premissa nos três cenários. Exige mínimo ≤ provável ≤ máximo."""

    minimo: Valor
    provavel: Valor
    maximo: Valor

    def __post_init__(self) -> None:
        if not (ZERO <= self.minimo.valor <= self.provavel.valor <= self.maximo.valor):
            raise ErroDeCalculo("Premissa em faixa: exige 0 ≤ mínimo ≤ provável ≤ máximo.")

    def de(self, cenario: str) -> Valor:
        return getattr(self, cenario)


@dataclass(frozen=True)
class CenariosDeJornada:
    """Jornada máxima semanal em cada cenário de impacto. Quanto menor a jornada, maior o
    impacto: por isso mínimo ≥ provável ≥ máximo (em horas)."""

    minimo: Valor
    provavel: Valor
    maximo: Valor
    dias_trabalho_semana: Valor

    def __post_init__(self) -> None:
        if not (self.minimo.valor >= self.provavel.valor >= self.maximo.valor > ZERO):
            raise ErroDeCalculo(
                "Jornada por cenário: a do cenário mínimo é a maior e a do máximo, a menor (todas acima de zero)."
            )
        if not (ZERO < self.dias_trabalho_semana.valor <= 7):
            raise ErroDeCalculo("Dias de trabalho por semana: entre 1 e 7.")

    def de(self, cenario: str) -> Valor:
        return getattr(self, cenario)


@dataclass(frozen=True)
class PostoEstimativa:
    identificador: str
    escala: Escala
    quantidade_postos: Valor
    trabalhadores_por_posto: Valor
    dias_cobertura_semana: Valor
    horas_cobertura_semana: Valor

    def __post_init__(self) -> None:
        inteiro_positivo(self.quantidade_postos, f"{self.identificador}: quantidade de postos")
        if self.trabalhadores_por_posto.valor <= ZERO:
            raise ErroDeCalculo(f"{self.identificador}: trabalhadores por posto deve ser maior que zero.")
        if not (ZERO < self.dias_cobertura_semana.valor <= 7):
            raise ErroDeCalculo(f"{self.identificador}: dias de cobertura por semana entre 1 e 7.")
        if not (ZERO < self.horas_cobertura_semana.valor <= 168):
            raise ErroDeCalculo(f"{self.identificador}: horas de cobertura por semana entre 0 e 168.")


@dataclass(frozen=True)
class Tripla:
    """Um resultado em reais nos três cenários (já arredondado)."""

    minimo: Decimal
    provavel: Decimal
    maximo: Decimal

    def vezes_doze(self) -> Tripla:
        return Tripla(self.minimo * DOZE, self.provavel * DOZE, self.maximo * DOZE)

    def mais(self, outra: Tripla) -> Tripla:
        return Tripla(self.minimo + outra.minimo, self.provavel + outra.provavel, self.maximo + outra.maximo)


TRIPLA_ZERO = Tripla(ZERO, ZERO, ZERO)


def valor_mensal_de_referencia(valor_global: Decimal, meses_de_vigencia: int) -> Decimal:
    """Valor global ÷ meses de vigência. É só uma referência para quem preenche o Raio-X a
    partir do PNCP, que não publica o valor mensal: a pessoa confere antes de usar."""
    if not isinstance(valor_global, Decimal) or valor_global <= ZERO:
        raise ErroDeCalculo("Valor global deve ser um Decimal maior que zero.")
    if isinstance(meses_de_vigencia, bool) or not isinstance(meses_de_vigencia, int) or meses_de_vigencia < 1:
        raise ErroDeCalculo("Meses de vigência: inteiro maior ou igual a 1.")
    return arredondar(valor_global / meses_de_vigencia)


@dataclass(frozen=True)
class EstimativaInstrumento:
    instrumento: Instrumento
    cabivel: bool
    observacao: str
    mensal: Tripla
    anual: Tripla


@dataclass(frozen=True)
class ResultadoEstimativa:
    rotulo: str
    valor_mensal: Decimal
    instrumentos: tuple[EstimativaInstrumento, ...]
    total_mensal: Tripla
    total_anual: Tripla
    alertas: tuple[str, ...]
    memoria: tuple[LinhaMemoria, ...]

    def de(self, instrumento: Instrumento) -> EstimativaInstrumento:
        return next(i for i in self.instrumentos if i.instrumento is instrumento)


def _nao_estimado(instrumento: Instrumento, observacao: str) -> EstimativaInstrumento:
    return EstimativaInstrumento(instrumento, False, observacao, TRIPLA_ZERO, TRIPLA_ZERO)


def _estimado(instrumento: Instrumento, observacao: str, valores: dict[str, Decimal]) -> EstimativaInstrumento:
    mensal = Tripla(*(valores[c] for c in CENARIOS))
    return EstimativaInstrumento(instrumento, True, observacao, mensal, mensal.vezes_doze())


@com_contexto_do_motor
def estimar(
    *,
    valor_mensal: Valor,
    participacao_mao_de_obra: Faixa | None = None,
    variacao_cct: Faixa | None = None,
    postos: Sequence[PostoEstimativa] = (),
    jornada: CenariosDeJornada | None = None,
    variacao_indice: Faixa | None = None,
) -> ResultadoEstimativa:
    """Estima o acréscimo mensal e anual por instrumento. Instrumento sem premissa ou sem
    dado fica "não estimado", com o motivo — nunca com zero disfarçado de resultado."""
    if valor_mensal.valor <= ZERO:
        raise ErroDeCalculo("O valor mensal do contrato deve ser maior que zero.")
    if participacao_mao_de_obra is not None and participacao_mao_de_obra.maximo.valor > CEM:
        raise ErroDeCalculo("A participação da mão de obra não pode passar de 100%.")
    identificadores = [p.identificador for p in postos]
    if len(set(identificadores)) != len(identificadores):
        raise ErroDeCalculo("Há postos com o mesmo identificador.")

    memoria = Memoria()
    cod_valor = memoria.entrada("EST_VALOR_MENSAL", "Valor mensal do contrato", valor_mensal, Unidade.REAIS)

    def registrar_faixa(prefixo: str, descricao: str, faixa: Faixa | CenariosDeJornada, unidade: Unidade) -> dict[str, str]:
        return {
            c: memoria.entrada(f"{prefixo}_{_SUFIXO[c]}", f"{descricao} — cenário {_NOME[c]}", faixa.de(c), unidade)
            for c in CENARIOS
        }

    cod_part = (
        registrar_faixa("PREM_MAO_DE_OBRA", "Participação da mão de obra no valor mensal", participacao_mao_de_obra, Unidade.PERCENTUAL)
        if participacao_mao_de_obra is not None
        else None
    )
    instrumentos: list[EstimativaInstrumento] = []

    # ------------------------------------------------------------ repactuação (CCT)
    if participacao_mao_de_obra is None or cod_part is None:
        instrumentos.append(_nao_estimado(Instrumento.REPACTUACAO, "Sem a premissa de participação da mão de obra."))
    elif variacao_cct is None:
        instrumentos.append(_nao_estimado(Instrumento.REPACTUACAO, "Sem a premissa de variação da CCT."))
    else:
        cod_cct = registrar_faixa("PREM_CCT", "Variação esperada da CCT", variacao_cct, Unidade.PERCENTUAL)
        valores = {}
        for c in CENARIOS:
            bruto = valor_mensal.valor * participacao_mao_de_obra.de(c).valor / CEM * variacao_cct.de(c).valor / CEM
            valores[c] = arredondar(bruto)
            memoria.calculo(
                f"REP_MENSAL_{_SUFIXO[c]}", f"Repactuação — acréscimo mensal estimado, cenário {_NOME[c]}", valores[c],
                Unidade.REAIS, f"{cod_valor} × {cod_part[c]} × {cod_cct[c]}", cod_valor, cod_part[c], cod_cct[c],
            )  # fmt: skip
        instrumentos.append(_estimado(Instrumento.REPACTUACAO, "Reflexo da convenção coletiva nova sobre a mão de obra.", valores))

    # ------------------------------------------------------------ revisão 6x1
    em_6x1 = [p for p in postos if p.escala is Escala.E6X1]
    if participacao_mao_de_obra is None or cod_part is None:
        instrumentos.append(_nao_estimado(Instrumento.REVISAO_6X1, "Sem a premissa de participação da mão de obra."))
    elif jornada is None:
        instrumentos.append(_nao_estimado(Instrumento.REVISAO_6X1, "Sem a premissa de jornada máxima semanal."))
    elif not postos:
        instrumentos.append(_nao_estimado(Instrumento.REVISAO_6X1, "Postos e escalas não informados."))
    elif not em_6x1:
        instrumentos.append(_nao_estimado(Instrumento.REVISAO_6X1, "Nenhum posto em escala 6x1: sem impacto."))
    else:
        cod_jornada = registrar_faixa("PREM_JORNADA", "Jornada máxima semanal", jornada, Unidade.HORAS)
        cod_dias = memoria.entrada("PREM_DIAS_TRABALHO", "Dias de trabalho por semana", jornada.dias_trabalho_semana, Unidade.DIAS)
        total_trabalhadores = ZERO
        cods_trab = []
        for p in postos:
            q = memoria.entrada(f"POSTO_{p.identificador}_QTD", f"{p.identificador}: quantidade de postos", p.quantidade_postos, Unidade.QUANTIDADE)
            t = memoria.entrada(f"POSTO_{p.identificador}_TRAB", f"{p.identificador}: trabalhadores por posto", p.trabalhadores_por_posto, Unidade.QUANTIDADE)
            total_trabalhadores += p.quantidade_postos.valor * p.trabalhadores_por_posto.valor
            cods_trab += [q, t]
        cod_total = memoria.calculo(
            "EST_TRABALHADORES", "Total de trabalhadores do contrato", total_trabalhadores, Unidade.QUANTIDADE,
            "Σ postos × trabalhadores por posto", *cods_trab,
        )  # fmt: skip
        cods_cobertura = {}
        for p in em_6x1:
            cods_cobertura[p.identificador] = (
                memoria.entrada(f"POSTO_{p.identificador}_HORAS", f"{p.identificador}: horas de cobertura por semana", p.horas_cobertura_semana, Unidade.HORAS),
                memoria.entrada(f"POSTO_{p.identificador}_DIAS", f"{p.identificador}: dias de cobertura por semana", p.dias_cobertura_semana, Unidade.DIAS),
            )
        valores = {}
        for c in CENARIOS:
            custo = valor_mensal.valor * participacao_mao_de_obra.de(c).valor / CEM / total_trabalhadores
            cod_custo = memoria.calculo(
                f"R6X1_CUSTO_{_SUFIXO[c]}", f"Custo mensal estimado por trabalhador, cenário {_NOME[c]}", custo, Unidade.REAIS,
                f"{cod_valor} × {cod_part[c]} ÷ {cod_total}", cod_valor, cod_part[c], cod_total,
            )  # fmt: skip
            acrescimo_total = ZERO
            cods_acr = []
            for p in em_6x1:
                cod_h, cod_d = cods_cobertura[p.identificador]
                necessarios = max(
                    p.horas_cobertura_semana.valor / jornada.de(c).valor,
                    p.dias_cobertura_semana.valor / jornada.dias_trabalho_semana.valor,
                )
                acrescimo = p.quantidade_postos.valor * max(necessarios - p.trabalhadores_por_posto.valor, ZERO)
                acrescimo_total += acrescimo
                cods_acr.append(
                    memoria.calculo(
                        f"R6X1_{p.identificador}_ACR_{_SUFIXO[c]}", f"{p.identificador}: acréscimo de trabalhadores, cenário {_NOME[c]}",
                        acrescimo, Unidade.QUANTIDADE,
                        f"postos × max(max({cod_h} ÷ {cod_jornada[c]}, {cod_d} ÷ {cod_dias}) − trabalhadores por posto, 0)",
                        f"POSTO_{p.identificador}_QTD", f"POSTO_{p.identificador}_TRAB", cod_h, cod_d, cod_jornada[c], cod_dias,
                    )  # fmt: skip
                )
            valores[c] = arredondar(acrescimo_total * custo)
            memoria.calculo(
                f"R6X1_MENSAL_{_SUFIXO[c]}", f"Revisão 6x1 — acréscimo mensal estimado, cenário {_NOME[c]}", valores[c], Unidade.REAIS,
                f"Σ acréscimos de trabalhadores × {cod_custo}", *cods_acr, cod_custo,
            )  # fmt: skip
        if valores["maximo"] == ZERO:
            instrumentos.append(_nao_estimado(Instrumento.REVISAO_6X1, "Os postos em 6x1 já comportam a nova jornada: sem impacto."))
        else:
            instrumentos.append(_estimado(Instrumento.REVISAO_6X1, "Trabalhadores a mais para cobrir os postos em 6x1 com a nova jornada.", valores))

    # ------------------------------------------------------------ reajuste por índice
    if variacao_indice is None:
        instrumentos.append(_nao_estimado(Instrumento.REAJUSTE, "Sem a premissa de variação do índice (ou reajuste não aplicável)."))
    else:
        cod_indice = registrar_faixa("PREM_INDICE", "Variação esperada do índice de reajuste", variacao_indice, Unidade.PERCENTUAL)
        valores = {}
        for c in CENARIOS:
            valores[c] = arredondar(valor_mensal.valor * variacao_indice.de(c).valor / CEM)
            memoria.calculo(
                f"REAJ_MENSAL_{_SUFIXO[c]}", f"Reajuste — acréscimo mensal estimado, cenário {_NOME[c]}", valores[c], Unidade.REAIS,
                f"{cod_valor} × {cod_indice[c]}", cod_valor, cod_indice[c],
            )  # fmt: skip
        instrumentos.append(_estimado(Instrumento.REAJUSTE, "Aplicação do índice contratual sobre o valor mensal.", valores))

    total = TRIPLA_ZERO
    for item in instrumentos:
        if item.cabivel:
            total = total.mais(item.mensal)
    return ResultadoEstimativa(
        rotulo=ROTULO,
        valor_mensal=arredondar(valor_mensal.valor),
        instrumentos=tuple(instrumentos),
        total_mensal=total,
        total_anual=total.vezes_doze(),
        alertas=(
            "Estimativa preliminar, feita com premissas e sem os documentos do contrato. "
            "O valor do pedido só sai do cálculo com a planilha da proposta e a convenção coletiva.",
        ),
        memoria=memoria.linhas,
    )
