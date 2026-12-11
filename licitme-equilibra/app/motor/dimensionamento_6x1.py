"""Regra 2.3 — Dimensionamento 6x1 → 5x2.

Para cada posto de trabalho:

    trabalhadores necessários = máx(horas de cobertura na semana ÷ jornada máxima semanal,
                                    dias de cobertura na semana ÷ dias de trabalho por semana)
    acréscimo de força de trabalho = necessários − atuais
    custo = acréscimo × custo mensal por empregado (regra 2.1)

Os totais do contrato (efetivo e custo mensal, antes e depois) são a soma dos grupos.

O resultado é fracionário de propósito: 0,2 trabalhador por posto é a fração de um folguista.

Todos os parâmetros legais vêm da base curada e são editáveis: a jornada máxima e os dias de
trabalho por semana de cada período da transição, e a carência para terceirizados do poder público.
O motor não traz nenhum deles embutido.

Postos em 12x36 ou em outra escala que a mudança não alcança ficam "sem impacto" e não entram
no pedido. O cenário de horas extras é calculado só para comparação: o dossiê adota o cenário
de menor custo entre os que respeitam a nova jornada.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum

from app.dominio.enums import Escala
from app.motor.base import (
    CEM,
    DOZE,
    ZERO,
    Data,
    ErroDeCalculo,
    com_contexto_do_motor,
    LinhaMemoria,
    Memoria,
    Unidade,
    Valor,
    arredondar,
    inteiro_positivo,
    somar_meses,
)

ESCALAS_DIMENSIONADAS = (Escala.E6X1, Escala.E5X2)


@dataclass(frozen=True)
class FaixaJornada:
    """Regime que vale a partir de uma data: jornada máxima semanal (em horas) e número
    máximo de dias de trabalho por semana. A faixa anterior à mudança também é cadastrada
    (ex.: 44 h e 6 dias), para que um cálculo com data antiga não aponte impacto indevido."""

    vigente_desde: date
    jornada_maxima_semanal: Valor
    dias_trabalho_semana: Valor

    def __post_init__(self) -> None:
        if self.jornada_maxima_semanal.valor <= ZERO:
            raise ErroDeCalculo("Jornada máxima semanal deve ser maior que zero.")
        if not ZERO < self.dias_trabalho_semana.valor <= Decimal(7):
            raise ErroDeCalculo("Dias de trabalho por semana deve estar entre 1 e 7.")


@dataclass(frozen=True)
class ParametrosJornada:
    """Parâmetros da base curada para o dimensionamento.

    `carencia_terceirizados_meses`, quando informada com `data_promulgacao`, é o prazo após a
    promulgação a partir do qual a nova jornada vale para terceirizados do poder público.
    Antes dessa data, os postos ficam sem impacto."""

    faixas: tuple[FaixaJornada, ...]
    data_promulgacao: Data | None = None
    carencia_terceirizados_meses: Valor | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "faixas", tuple(self.faixas))
        if not self.faixas:
            raise ErroDeCalculo("Cadastre ao menos uma faixa de jornada máxima na base curada.")
        datas = [f.vigente_desde for f in self.faixas]
        if len(set(datas)) != len(datas):
            raise ErroDeCalculo("Há duas faixas de jornada com a mesma data de início.")
        if (self.data_promulgacao is None) != (self.carencia_terceirizados_meses is None):
            raise ErroDeCalculo(
                "A carência dos terceirizados exige a data de promulgação e o prazo em meses."
            )
        if self.carencia_terceirizados_meses is not None:
            meses = self.carencia_terceirizados_meses.valor
            if meses < ZERO or meses != meses.to_integral_value():
                raise ErroDeCalculo("A carência dos terceirizados é um número inteiro de meses.")

    def faixa_em(self, dia: date) -> FaixaJornada:
        vigentes = [f for f in self.faixas if f.vigente_desde <= dia]
        if not vigentes:
            raise ErroDeCalculo(
                f"Não há jornada máxima cadastrada para {dia:%d/%m/%Y}. "
                "Cadastre a faixa na base curada."
            )
        return max(vigentes, key=lambda f: f.vigente_desde)


@dataclass(frozen=True)
class ParametrosHorasExtras:
    """Dados para o cenário de comparação por horas extras.

    `fator_de_custo` leva a hora extra paga ao empregado até o preço cobrado do órgão
    (reflexos, encargos, custos indiretos, lucro e tributos); sai da planilha do cliente.
    `limite_semanal_por_trabalhador` é o máximo de horas extras que a base curada admite."""

    valor_hora_normal: Valor
    adicional_percentual: Valor
    semanas_por_mes: Valor
    fator_de_custo: Valor
    limite_semanal_por_trabalhador: Valor


@dataclass(frozen=True)
class PostoDimensionamento:
    """Um grupo de postos de trabalho iguais."""

    identificador: str
    funcao: str
    escala: Escala
    quantidade_postos: Valor
    trabalhadores_por_posto: Valor
    horas_cobertura_semana: Valor
    dias_cobertura_semana: Valor
    custo_mensal_por_empregado: Valor
    horas_extras: ParametrosHorasExtras | None = None
    # Quantidade de empregados do grupo na planilha da proposta. Quando informada, o motor
    # exige que postos × trabalhadores por posto dê esse número: é o que garante que o custo
    # "antes" do dimensionamento é o valor contratado.
    empregados_na_planilha: Valor | None = None

    def __post_init__(self) -> None:
        if not self.identificador or "/" in self.identificador:
            raise ErroDeCalculo(f"Identificador de posto inválido: {self.identificador!r}.")
        inteiro_positivo(self.quantidade_postos, f"Posto {self.identificador}, quantidade de postos")
        if self.trabalhadores_por_posto.valor <= ZERO:
            raise ErroDeCalculo(f"Posto {self.identificador}: trabalhadores por posto deve ser > 0.")
        if not ZERO < self.horas_cobertura_semana.valor <= Decimal(168):
            raise ErroDeCalculo(f"Posto {self.identificador}: horas de cobertura fora de 0–168.")
        if not ZERO < self.dias_cobertura_semana.valor <= Decimal(7):
            raise ErroDeCalculo(f"Posto {self.identificador}: dias de cobertura fora de 1–7.")
        if self.custo_mensal_por_empregado.valor <= ZERO:
            raise ErroDeCalculo(f"Posto {self.identificador}: custo por empregado deve ser > 0.")


class Situacao(StrEnum):
    COM_IMPACTO = "com_impacto"
    SEM_IMPACTO = "sem_impacto"


class Motivo(StrEnum):
    ESCALA_NAO_ALCANCADA = "escala_nao_alcancada"
    EFETIVO_JA_ATENDE = "efetivo_ja_atende"
    REGRA_AINDA_NAO_EXIGIVEL = "regra_ainda_nao_exigivel"


class Cenario(StrEnum):
    CONTRATACAO = "contratacao"
    HORAS_EXTRAS = "horas_extras"


class MotivoDaEscolha(StrEnum):
    UNICO_CENARIO = "unico_cenario_calculado"
    MENOR_CUSTO = "menor_custo"
    HORAS_EXTRAS_EXIGEM_MAIS_DE_CINCO_DIAS = "horas_extras_nao_resolvem_os_dias_de_trabalho"
    HORAS_EXTRAS_ACIMA_DO_LIMITE = "horas_extras_acima_do_limite"


@dataclass(frozen=True)
class CenarioHorasExtras:
    horas_extras_semana_por_posto: Decimal
    horas_extras_semana_por_trabalhador: Decimal
    custo_mensal: Decimal
    respeita_nova_jornada: bool


@dataclass(frozen=True)
class LinhaDimensionamento:
    identificador: str
    funcao: str
    escala_atual: Escala
    escala_nova: Escala
    situacao: Situacao
    motivo: Motivo | None
    quantidade_postos: int
    necessarios_por_posto: Decimal | None
    trabalhadores_antes: Decimal
    trabalhadores_depois: Decimal
    acrescimo_trabalhadores: Decimal
    custo_antes: Decimal
    custo_depois: Decimal
    custo_contratacao: Decimal
    cenario_horas_extras: CenarioHorasExtras | None
    cenario_adotado: Cenario | None
    motivo_da_escolha: MotivoDaEscolha | None
    acrescimo_mensal: Decimal


@dataclass(frozen=True)
class ResultadoDimensionamento:
    data_referencia: date
    jornada_maxima_semanal: Decimal
    dias_trabalho_semana: Decimal
    exigivel_desde: date | None
    linhas: tuple[LinhaDimensionamento, ...]
    acrescimo_mensal: Decimal
    acrescimo_anual: Decimal
    # Totais do contrato (soma dos grupos): efetivo e custo mensal, antes e depois
    trabalhadores_antes: Decimal
    trabalhadores_depois: Decimal
    acrescimo_trabalhadores: Decimal
    custo_mensal_antes: Decimal
    custo_mensal_depois: Decimal
    percentual: Decimal  # acréscimo mensal ÷ custo mensal antes, em %
    alertas: tuple[str, ...]
    memoria: tuple[LinhaMemoria, ...]


@com_contexto_do_motor
def calcular_dimensionamento(
    *,
    postos: Sequence[PostoDimensionamento],
    parametros: ParametrosJornada,
    data_referencia: Data,
) -> ResultadoDimensionamento:
    """`data_referencia` é a data para a qual se dimensiona: define a faixa de jornada."""
    if not postos:
        raise ErroDeCalculo("Dimensionamento sem postos.")
    identificadores = [p.identificador for p in postos]
    if len(set(identificadores)) != len(identificadores):
        raise ErroDeCalculo("Há postos com o mesmo identificador.")

    memoria = Memoria()
    alertas: list[str] = []
    memoria.data("DATA_REFERENCIA", "Data de referência do dimensionamento", data_referencia)
    faixa = parametros.faixa_em(data_referencia.valor)
    jornada = faixa.jornada_maxima_semanal.valor
    cod_jornada = memoria.entrada(
        "JORNADA_MAXIMA",
        f"Jornada máxima semanal vigente desde {faixa.vigente_desde:%d/%m/%Y}",
        faixa.jornada_maxima_semanal,
        Unidade.HORAS,
    )
    dias_trabalho = faixa.dias_trabalho_semana.valor
    cod_dias_trabalho = memoria.entrada(
        "DIAS_TRABALHO",
        f"Dias de trabalho por semana no regime vigente desde {faixa.vigente_desde:%d/%m/%Y}",
        faixa.dias_trabalho_semana,
        Unidade.DIAS,
    )

    exigivel_desde: date | None = None
    exigivel = True
    if parametros.data_promulgacao is not None:
        assert parametros.carencia_terceirizados_meses is not None
        cod_promulgacao = memoria.data(
            "PROMULGACAO", "Data de promulgação da norma", parametros.data_promulgacao
        )
        cod_carencia = memoria.entrada(
            "CARENCIA_TERCEIRIZADOS",
            "Prazo de adaptação para terceirizados do poder público",
            parametros.carencia_terceirizados_meses,
            Unidade.MESES,
        )
        exigivel_desde = somar_meses(
            parametros.data_promulgacao.valor, int(parametros.carencia_terceirizados_meses.valor)
        )
        memoria.calculo(
            "EXIGIVEL_DESDE",
            "Data em que a nova jornada passa a valer para terceirizados do poder público",
            exigivel_desde,
            Unidade.DATA,
            f"{cod_promulgacao} + {cod_carencia}",
            cod_promulgacao,
            cod_carencia,
        )
        exigivel = data_referencia.valor >= exigivel_desde
        if not exigivel:
            alertas.append(
                f"A data de referência ({data_referencia.valor:%d/%m/%Y}) é anterior a "
                f"{exigivel_desde:%d/%m/%Y}, quando a nova jornada passa a valer para "
                "terceirizados do poder público: nenhum posto tem impacto ainda."
            )

    linhas: list[LinhaDimensionamento] = []
    cods_acrescimo: list[str] = []
    cods_custo_antes: list[str] = []
    cods_efetivo: list[str] = []
    cods_contratados: list[str] = []
    for posto in postos:
        p = f"{posto.identificador}/"
        quantidade = inteiro_positivo(posto.quantidade_postos, "quantidade de postos")
        cod_postos = memoria.entrada(
            f"{p}POSTOS", f"{posto.funcao} — postos de trabalho", posto.quantidade_postos, Unidade.QUANTIDADE
        )
        cod_atuais = memoria.entrada(
            f"{p}ATUAIS",
            f"{posto.funcao} — trabalhadores atuais por posto",
            posto.trabalhadores_por_posto,
            Unidade.QUANTIDADE,
        )
        cod_custo = memoria.entrada(
            f"{p}CUSTO_EMPREGADO",
            f"{posto.funcao} — custo mensal por empregado",
            posto.custo_mensal_por_empregado,
            Unidade.REAIS,
        )
        atuais = posto.trabalhadores_por_posto.valor
        custo_empregado = posto.custo_mensal_por_empregado.valor
        trabalhadores_antes = atuais * quantidade
        custo_antes = arredondar(trabalhadores_antes * custo_empregado)
        cods_custo_antes.append(
            memoria.calculo(
                f"{p}CUSTO_ANTES",
                f"{posto.funcao} — custo mensal atual",
                custo_antes,
                Unidade.REAIS,
                f"{cod_atuais} × {cod_postos} × {cod_custo}",
                cod_atuais,
                cod_postos,
                cod_custo,
            )
        )
        cods_efetivo.append(
            memoria.calculo(
                f"{p}EFETIVO_ATUAL",
                f"{posto.funcao} — trabalhadores atuais",
                trabalhadores_antes,
                Unidade.QUANTIDADE,
                f"{cod_atuais} × {cod_postos}",
                cod_atuais,
                cod_postos,
            )
        )
        if posto.empregados_na_planilha is not None:
            memoria.entrada(
                f"{p}EMPREGADOS_PLANILHA",
                f"{posto.funcao} — empregados na planilha da proposta (conferência do efetivo atual)",
                posto.empregados_na_planilha,
                Unidade.QUANTIDADE,
            )
            if posto.empregados_na_planilha.valor != trabalhadores_antes:
                raise ErroDeCalculo(
                    f"Posto {posto.identificador} ({posto.funcao}): {quantidade} posto(s) × "
                    f"{atuais.normalize():f} trabalhador(es) por posto = {trabalhadores_antes.normalize():f}, "
                    f"mas a planilha da proposta tem {posto.empregados_na_planilha.valor.normalize():f} empregado(s). "
                    "Ajuste os postos ou os trabalhadores por posto."
                )

        def sem_impacto(
            motivo: Motivo,
            necessarios: Decimal | None = None,
            *,
            posto: PostoDimensionamento = posto,
            quantidade: int = quantidade,
            trabalhadores_antes: Decimal = trabalhadores_antes,
            custo_antes: Decimal = custo_antes,
        ) -> LinhaDimensionamento:
            return LinhaDimensionamento(
                identificador=posto.identificador,
                funcao=posto.funcao,
                escala_atual=posto.escala,
                escala_nova=posto.escala,
                situacao=Situacao.SEM_IMPACTO,
                motivo=motivo,
                quantidade_postos=quantidade,
                necessarios_por_posto=necessarios,
                trabalhadores_antes=trabalhadores_antes,
                trabalhadores_depois=trabalhadores_antes,
                acrescimo_trabalhadores=ZERO,
                custo_antes=custo_antes,
                custo_depois=custo_antes,
                custo_contratacao=ZERO,
                cenario_horas_extras=None,
                cenario_adotado=None,
                motivo_da_escolha=None,
                acrescimo_mensal=ZERO,
            )

        if posto.escala not in ESCALAS_DIMENSIONADAS:
            linhas.append(sem_impacto(Motivo.ESCALA_NAO_ALCANCADA))
            continue
        if not exigivel:
            linhas.append(sem_impacto(Motivo.REGRA_AINDA_NAO_EXIGIVEL))
            continue

        cod_horas = memoria.entrada(
            f"{p}HORAS_COBERTURA",
            f"{posto.funcao} — horas de cobertura por semana",
            posto.horas_cobertura_semana,
            Unidade.HORAS,
        )
        cod_dias = memoria.entrada(
            f"{p}DIAS_COBERTURA",
            f"{posto.funcao} — dias de cobertura por semana",
            posto.dias_cobertura_semana,
            Unidade.DIAS,
        )
        por_horas = posto.horas_cobertura_semana.valor / jornada
        por_dias = posto.dias_cobertura_semana.valor / dias_trabalho
        necessarios = max(por_horas, por_dias)
        cod_necessarios = memoria.calculo(
            f"{p}NECESSARIOS",
            f"{posto.funcao} — trabalhadores necessários por posto",
            necessarios,
            Unidade.QUANTIDADE,
            f"máx({cod_horas} ÷ {cod_jornada}, {cod_dias} ÷ {cod_dias_trabalho})",
            cod_horas,
            cod_jornada,
            cod_dias,
            cod_dias_trabalho,
        )
        if necessarios <= atuais:
            linhas.append(sem_impacto(Motivo.EFETIVO_JA_ATENDE, necessarios))
            continue

        acrescimo_trabalhadores = (necessarios - atuais) * quantidade
        cod_acrescimo_trab = memoria.calculo(
            f"{p}ACRESCIMO_TRABALHADORES",
            f"{posto.funcao} — acréscimo de força de trabalho",
            acrescimo_trabalhadores,
            Unidade.QUANTIDADE,
            f"({cod_necessarios} − {cod_atuais}) × {cod_postos}",
            cod_necessarios,
            cod_atuais,
            cod_postos,
        )
        custo_contratacao = arredondar(acrescimo_trabalhadores * custo_empregado)
        cod_contratacao = memoria.calculo(
            f"{p}CUSTO_CONTRATACAO",
            f"{posto.funcao} — custo mensal do acréscimo por contratação",
            custo_contratacao,
            Unidade.REAIS,
            f"{cod_acrescimo_trab} × {cod_custo}",
            cod_acrescimo_trab,
            cod_custo,
        )

        cenario_he: CenarioHorasExtras | None = None
        adotado = Cenario.CONTRATACAO
        motivo_escolha = MotivoDaEscolha.UNICO_CENARIO
        cod_adotado = cod_contratacao
        acrescimo = custo_contratacao
        if posto.horas_extras is not None:
            he = posto.horas_extras
            cod_he_hora = memoria.entrada(f"{p}HE_VALOR_HORA", "Valor da hora normal", he.valor_hora_normal, Unidade.REAIS)
            cod_he_adicional = memoria.entrada(
                f"{p}HE_ADICIONAL", "Adicional de hora extra", he.adicional_percentual, Unidade.PERCENTUAL
            )
            cod_he_semanas = memoria.entrada(
                f"{p}HE_SEMANAS", "Semanas por mês", he.semanas_por_mes, Unidade.FATOR
            )
            cod_he_fator = memoria.entrada(
                f"{p}HE_FATOR",
                "Fator de custo da hora extra (reflexos, encargos, custos indiretos, lucro e tributos)",
                he.fator_de_custo,
                Unidade.FATOR,
            )
            cod_he_limite = memoria.entrada(
                f"{p}HE_LIMITE",
                "Limite semanal de horas extras por trabalhador",
                he.limite_semanal_por_trabalhador,
                Unidade.HORAS,
            )
            excedente = max(posto.horas_cobertura_semana.valor - jornada * atuais, ZERO)
            cod_he_horas = memoria.calculo(
                f"{p}HE_HORAS_SEMANA",
                f"{posto.funcao} — horas extras por semana, por posto",
                excedente,
                Unidade.HORAS,
                f"máx(0, {cod_horas} − {cod_jornada} × {cod_atuais})",
                cod_horas,
                cod_jornada,
                cod_atuais,
            )
            custo_he = arredondar(
                excedente
                * quantidade
                * he.semanas_por_mes.valor
                * he.valor_hora_normal.valor
                * (1 + he.adicional_percentual.valor / CEM)
                * he.fator_de_custo.valor
            )
            cod_custo_he = memoria.calculo(
                f"{p}CUSTO_HORAS_EXTRAS",
                f"{posto.funcao} — custo mensal do cenário de horas extras (comparação)",
                custo_he,
                Unidade.REAIS,
                f"{cod_he_horas} × {cod_postos} × {cod_he_semanas} × {cod_he_hora} × "
                f"(1 + {cod_he_adicional}) × {cod_he_fator}",
                cod_he_horas,
                cod_postos,
                cod_he_semanas,
                cod_he_hora,
                cod_he_adicional,
                cod_he_fator,
            )
            por_trabalhador = excedente / atuais
            resolve_dias = por_dias <= atuais
            dentro_do_limite = por_trabalhador <= he.limite_semanal_por_trabalhador.valor
            cenario_he = CenarioHorasExtras(
                horas_extras_semana_por_posto=excedente,
                horas_extras_semana_por_trabalhador=por_trabalhador,
                custo_mensal=custo_he,
                respeita_nova_jornada=resolve_dias and dentro_do_limite,
            )
            memoria.calculo(
                f"{p}HE_POR_TRABALHADOR",
                f"{posto.funcao} — horas extras por semana, por trabalhador",
                por_trabalhador,
                Unidade.HORAS,
                f"{cod_he_horas} ÷ {cod_atuais} (limite: {cod_he_limite})",
                cod_he_horas,
                cod_atuais,
                cod_he_limite,
            )
            if not resolve_dias:
                motivo_escolha = MotivoDaEscolha.HORAS_EXTRAS_EXIGEM_MAIS_DE_CINCO_DIAS
            elif not dentro_do_limite:
                motivo_escolha = MotivoDaEscolha.HORAS_EXTRAS_ACIMA_DO_LIMITE
            else:
                motivo_escolha = MotivoDaEscolha.MENOR_CUSTO
                if custo_he < custo_contratacao:
                    adotado = Cenario.HORAS_EXTRAS
                    cod_adotado = cod_custo_he
                    acrescimo = custo_he

        cods_acrescimo.append(
            memoria.calculo(
                f"{p}ACRESCIMO",
                f"{posto.funcao} — acréscimo mensal adotado",
                acrescimo,
                Unidade.REAIS,
                f"{cod_adotado} (cenário adotado: {adotado.value})",
                cod_adotado,
            )
        )
        por_contratacao = adotado is Cenario.CONTRATACAO
        if por_contratacao:
            cods_contratados.append(cod_acrescimo_trab)
        linhas.append(
            LinhaDimensionamento(
                identificador=posto.identificador,
                funcao=posto.funcao,
                escala_atual=posto.escala,
                escala_nova=Escala.E5X2,
                situacao=Situacao.COM_IMPACTO,
                motivo=None,
                quantidade_postos=quantidade,
                necessarios_por_posto=necessarios,
                trabalhadores_antes=trabalhadores_antes,
                trabalhadores_depois=(
                    trabalhadores_antes + acrescimo_trabalhadores
                    if por_contratacao
                    else trabalhadores_antes
                ),
                acrescimo_trabalhadores=acrescimo_trabalhadores if por_contratacao else ZERO,
                custo_antes=custo_antes,
                custo_depois=custo_antes + acrescimo,
                custo_contratacao=custo_contratacao,
                cenario_horas_extras=cenario_he,
                cenario_adotado=adotado,
                motivo_da_escolha=motivo_escolha,
                acrescimo_mensal=acrescimo,
            )
        )

    acrescimo_mensal = sum((linha.acrescimo_mensal for linha in linhas), ZERO)
    cod_mensal = memoria.calculo(
        "ACRESCIMO_MENSAL",
        "Acréscimo mensal pelo redimensionamento",
        acrescimo_mensal,
        Unidade.REAIS,
        "soma dos acréscimos dos postos com impacto" if cods_acrescimo else "nenhum posto com impacto",
        *cods_acrescimo,
    )
    acrescimo_anual = acrescimo_mensal * DOZE
    memoria.calculo(
        "ACRESCIMO_ANUAL",
        "Acréscimo anual pelo redimensionamento",
        acrescimo_anual,
        Unidade.REAIS,
        f"{cod_mensal} × 12",
        cod_mensal,
    )
    # Totais do contrato: o que o dossiê mostra como "antes" e "depois"
    trabalhadores_antes = sum((linha.trabalhadores_antes for linha in linhas), ZERO)
    cod_efetivo = memoria.calculo(
        "EFETIVO_ATUAL",
        "Trabalhadores atuais nos postos do contrato",
        trabalhadores_antes,
        Unidade.QUANTIDADE,
        " + ".join(cods_efetivo),
        *cods_efetivo,
    )
    acrescimo_trabalhadores = sum((linha.acrescimo_trabalhadores for linha in linhas), ZERO)
    cod_contratados = memoria.calculo(
        "ACRESCIMO_TRABALHADORES",
        "Acréscimo de força de trabalho (postos em que a contratação foi adotada)",
        acrescimo_trabalhadores,
        Unidade.QUANTIDADE,
        " + ".join(cods_contratados) if cods_contratados else "nenhum posto com contratação",
        *cods_contratados,
    )
    trabalhadores_depois = trabalhadores_antes + acrescimo_trabalhadores
    memoria.calculo(
        "EFETIVO_NOVO",
        "Trabalhadores necessários com a nova jornada",
        trabalhadores_depois,
        Unidade.QUANTIDADE,
        f"{cod_efetivo} + {cod_contratados}",
        cod_efetivo,
        cod_contratados,
    )
    custo_mensal_antes = sum((linha.custo_antes for linha in linhas), ZERO)
    cod_custo_antes = memoria.calculo(
        "CUSTO_MENSAL_ANTES",
        "Custo mensal atual dos postos",
        custo_mensal_antes,
        Unidade.REAIS,
        " + ".join(cods_custo_antes),
        *cods_custo_antes,
    )
    custo_mensal_depois = custo_mensal_antes + acrescimo_mensal
    memoria.calculo(
        "CUSTO_MENSAL_DEPOIS",
        "Custo mensal dos postos com o redimensionamento",
        custo_mensal_depois,
        Unidade.REAIS,
        f"{cod_custo_antes} + {cod_mensal}",
        cod_custo_antes,
        cod_mensal,
    )
    percentual = acrescimo_mensal / custo_mensal_antes * CEM
    memoria.calculo(
        "PERCENTUAL",
        "Acréscimo em relação ao custo mensal atual",
        percentual,
        Unidade.PERCENTUAL,
        f"{cod_mensal} ÷ {cod_custo_antes}",
        cod_mensal,
        cod_custo_antes,
    )
    return ResultadoDimensionamento(
        data_referencia=data_referencia.valor,
        jornada_maxima_semanal=jornada,
        dias_trabalho_semana=dias_trabalho,
        exigivel_desde=exigivel_desde,
        linhas=tuple(linhas),
        acrescimo_mensal=acrescimo_mensal,
        acrescimo_anual=acrescimo_anual,
        trabalhadores_antes=trabalhadores_antes,
        trabalhadores_depois=trabalhadores_depois,
        acrescimo_trabalhadores=acrescimo_trabalhadores,
        custo_mensal_antes=custo_mensal_antes,
        custo_mensal_depois=custo_mensal_depois,
        percentual=percentual,
        alertas=tuple(alertas),
        memoria=memoria.linhas,
    )
