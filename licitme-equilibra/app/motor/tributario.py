"""Regra 2.4 — Tributário IBS/CBS.

    carga antes   = base × (ISS + PIS + Cofins da planilha da proposta)
    débito depois = base × soma das alíquotas do ano de referência (base curada)
    crédito       = (CBS + IBS do ano) × insumos tributados
    carga depois  = débito depois − crédito
    ajuste        = carga depois − carga antes

Folha de salários não gera crédito: só entram na base de crédito os componentes de custo
classificados como insumo tributado (materiais, equipamentos, serviços de terceiros). Um
componente pode vir como valor por empregado e quantidade de empregados (é como a planilha
da proposta o traz): a multiplicação é feita aqui e fica na memória.

O ajuste pode ser positivo ou negativo. O motor devolve o número com o sinal que tiver e diz
o sentido; nunca transforma redução em zero.

As alíquotas do ano de referência vêm da base curada. Durante a transição convivem tributos
antigos e novos, então o motor exige que os cinco (ISS, PIS, Cofins, CBS e IBS) estejam
cadastrados para o ano — com alíquota zero, se for o caso. Faltando um, o cálculo para.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum

from app.dominio.enums import Tributo
from app.motor.base import (
    CEM,
    DOZE,
    ZERO,
    ErroDeCalculo,
    com_contexto_do_motor,
    LinhaMemoria,
    Memoria,
    Unidade,
    Valor,
    arredondar,
    inteiro_positivo,
)

TRIBUTOS_ANTERIORES = (Tributo.ISS, Tributo.PIS, Tributo.COFINS)
TRIBUTOS_NOVOS = (Tributo.CBS, Tributo.IBS)


class AliquotaNaoCadastrada(ErroDeCalculo):
    """O ano de referência não tem todas as alíquotas na base curada."""


class Natureza(StrEnum):
    FOLHA = "folha"  # salários, encargos e benefícios: não gera crédito
    INSUMO_TRIBUTADO = "insumo_tributado"  # materiais, equipamentos, serviços de terceiros
    OUTRO = "outro"  # demais custos sem crédito


class Sentido(StrEnum):
    ACRESCIMO = "acrescimo"
    REDUCAO = "reducao"
    NEUTRO = "neutro"


@dataclass(frozen=True)
class AliquotaPlanilha:
    """Alíquota (em %) de um tributo na planilha da proposta."""

    tributo: Tributo
    aliquota: Valor

    def __post_init__(self) -> None:
        if self.tributo not in TRIBUTOS_ANTERIORES:
            raise ErroDeCalculo(
                f"A carga anterior é formada por ISS, PIS e Cofins; recebido {self.tributo}."
            )
        if self.aliquota.valor < ZERO:
            raise ErroDeCalculo(f"Alíquota negativa para {self.tributo}.")


@dataclass(frozen=True)
class AliquotaAno:
    """Linha da tabela `aliquotas_tributarias` da base curada (alíquota em %)."""

    tributo: Tributo
    ano: int
    aliquota: Valor

    def __post_init__(self) -> None:
        if self.aliquota.valor < ZERO:
            raise ErroDeCalculo(f"Alíquota negativa para {self.tributo} em {self.ano}.")


@dataclass(frozen=True)
class Componente:
    """Parcela do custo mensal do contrato, classificada para fins de crédito."""

    descricao: str
    valor: Valor
    natureza: Natureza
    # Quando o valor é por empregado (como na planilha da proposta), a quantidade de
    # empregados vem à parte e a multiplicação é feita aqui, com as duas origens na memória.
    quantidade: Valor | None = None

    def __post_init__(self) -> None:
        if self.valor.valor < ZERO:
            raise ErroDeCalculo(f"Componente de custo negativo: {self.descricao}.")
        if self.quantidade is not None:
            inteiro_positivo(self.quantidade, f"Quantidade de “{self.descricao}”")


@dataclass(frozen=True)
class ComponenteCalculado:
    """O componente como entrou na conta: valor mensal total (unitário × quantidade)."""

    descricao: str
    natureza: Natureza
    unitario: Decimal
    quantidade: Decimal | None
    valor: Decimal


@dataclass(frozen=True)
class ResultadoTributario:
    ano_referencia: int
    base: Decimal
    aliquota_antes: Decimal  # %
    carga_antes: Decimal
    aliquota_depois: Decimal  # %, soma das alíquotas do ano
    debito_depois: Decimal
    base_de_credito: Decimal  # insumos tributados
    aliquota_de_credito: Decimal  # %, CBS + IBS
    credito: Decimal
    carga_depois: Decimal
    carga_efetiva_antes: Decimal  # %
    carga_efetiva_depois: Decimal  # %
    ajuste_mensal: Decimal  # pode ser negativo
    ajuste_anual: Decimal
    base_ajustada: Decimal  # base + ajuste mensal
    percentual: Decimal  # ajuste mensal ÷ base, em %
    componentes: tuple[ComponenteCalculado, ...]
    sentido: Sentido
    alertas: tuple[str, ...]
    memoria: tuple[LinhaMemoria, ...]


@com_contexto_do_motor
def calcular_tributario(
    *,
    base: Valor,
    aliquotas_da_planilha: Sequence[AliquotaPlanilha],
    tabela: Sequence[AliquotaAno],
    ano_referencia: int,
    componentes: Sequence[Componente],
) -> ResultadoTributario:
    """`base` é o valor mensal do contrato sobre o qual a carga é medida. `tabela` são as
    linhas da base curada; o motor usa as do `ano_referencia`."""
    if base.valor <= ZERO:
        raise ErroDeCalculo("A base do cálculo tributário deve ser maior que zero.")
    if not aliquotas_da_planilha:
        raise ErroDeCalculo("Informe as alíquotas de ISS, PIS e Cofins da planilha da proposta.")
    anteriores = [a.tributo for a in aliquotas_da_planilha]
    if len(set(anteriores)) != len(anteriores):
        raise ErroDeCalculo("Tributo repetido nas alíquotas da planilha.")

    do_ano: dict[Tributo, AliquotaAno] = {}
    for linha in tabela:
        if linha.ano != ano_referencia:
            continue
        if linha.tributo in do_ano:
            raise ErroDeCalculo(
                f"Há mais de uma alíquota de {linha.tributo} para {ano_referencia} "
                "(selecione o município do contrato antes de calcular)."
            )
        do_ano[linha.tributo] = linha
    faltando = [t.value for t in Tributo if t not in do_ano]
    if faltando:
        raise AliquotaNaoCadastrada(
            f"Não há alíquota cadastrada para {ano_referencia}: {', '.join(faltando)}. "
            "Cadastre na base curada (com fonte e data de conferência) antes de calcular."
        )

    memoria = Memoria()
    alertas: list[str] = []
    cod_base = memoria.entrada("BASE", "Valor mensal do contrato (base do cálculo)", base, Unidade.REAIS)

    # --- antes
    cods_antes = [
        memoria.entrada(f"ANTES/{a.tributo.value}%", f"{a.tributo.value} — alíquota da proposta", a.aliquota, Unidade.PERCENTUAL)
        for a in aliquotas_da_planilha
    ]
    aliquota_antes = sum((a.aliquota.valor for a in aliquotas_da_planilha), ZERO)
    cod_aliq_antes = memoria.calculo(
        "ANTES/ALIQUOTA",
        "Carga nominal antes (ISS + PIS + Cofins)",
        aliquota_antes,
        Unidade.PERCENTUAL,
        " + ".join(cods_antes),
        *cods_antes,
    )
    carga_antes = base.valor * aliquota_antes / CEM
    cod_carga_antes = memoria.calculo(
        "ANTES/CARGA",
        "Carga tributária mensal antes",
        carga_antes,
        Unidade.REAIS,
        f"{cod_base} × {cod_aliq_antes}",
        cod_base,
        cod_aliq_antes,
    )

    # --- depois: débito
    cods_depois = {
        t: memoria.entrada(
            f"DEPOIS/{t.value}%",
            f"{t.value} — alíquota de {ano_referencia}",
            do_ano[t].aliquota,
            Unidade.PERCENTUAL,
        )
        for t in Tributo
    }
    aliquota_depois = sum((do_ano[t].aliquota.valor for t in Tributo), ZERO)
    cod_aliq_depois = memoria.calculo(
        "DEPOIS/ALIQUOTA",
        f"Soma das alíquotas de {ano_referencia}",
        aliquota_depois,
        Unidade.PERCENTUAL,
        " + ".join(cods_depois.values()),
        *cods_depois.values(),
    )
    debito = base.valor * aliquota_depois / CEM
    cod_debito = memoria.calculo(
        "DEPOIS/DEBITO",
        "Tributos devidos por mês depois, antes dos créditos",
        debito,
        Unidade.REAIS,
        f"{cod_base} × {cod_aliq_depois}",
        cod_base,
        cod_aliq_depois,
    )

    # --- depois: crédito, só sobre insumos tributados
    cods_insumos: list[str] = []
    base_de_credito = ZERO
    total_componentes = ZERO
    calculados: list[ComponenteCalculado] = []
    for numero, componente in enumerate(componentes, start=1):
        rotulo = f"{componente.descricao} ({componente.natureza.value})"
        if componente.quantidade is None:
            valor = componente.valor.valor
            cod = memoria.entrada(f"CUSTO/{numero}", rotulo, componente.valor, Unidade.REAIS)
        else:
            valor = componente.valor.valor * componente.quantidade.valor
            cod_unitario = memoria.entrada(
                f"CUSTO/{numero}/UNITARIO", f"{componente.descricao} — valor por empregado", componente.valor, Unidade.REAIS
            )
            cod_quantidade = memoria.entrada(
                f"CUSTO/{numero}/QTD", f"{componente.descricao} — quantidade de empregados", componente.quantidade, Unidade.QUANTIDADE
            )
            cod = memoria.calculo(
                f"CUSTO/{numero}", rotulo, valor, Unidade.REAIS, f"{cod_unitario} × {cod_quantidade}", cod_unitario, cod_quantidade
            )
        calculados.append(
            ComponenteCalculado(
                descricao=componente.descricao,
                natureza=componente.natureza,
                unitario=componente.valor.valor,
                quantidade=componente.quantidade.valor if componente.quantidade is not None else None,
                valor=valor,
            )
        )
        total_componentes += valor
        if componente.natureza is Natureza.INSUMO_TRIBUTADO:
            cods_insumos.append(cod)
            base_de_credito += valor
    if total_componentes > base.valor:
        raise ErroDeCalculo(
            f"Os componentes de custo somam {arredondar(total_componentes)}, mais que a base "
            f"({arredondar(base.valor)}). Revise a composição."
        )
    cod_base_credito = memoria.calculo(
        "DEPOIS/BASE_DE_CREDITO",
        "Insumos tributados (base dos créditos; a folha não entra)",
        base_de_credito,
        Unidade.REAIS,
        " + ".join(cods_insumos) if cods_insumos else "não há insumos tributados",
        *cods_insumos,
    )
    aliquota_de_credito = sum((do_ano[t].aliquota.valor for t in TRIBUTOS_NOVOS), ZERO)
    cods_novos = [cods_depois[t] for t in TRIBUTOS_NOVOS]
    cod_aliq_credito = memoria.calculo(
        "DEPOIS/ALIQUOTA_DE_CREDITO",
        f"CBS + IBS de {ano_referencia}",
        aliquota_de_credito,
        Unidade.PERCENTUAL,
        " + ".join(cods_novos),
        *cods_novos,
    )
    credito = base_de_credito * aliquota_de_credito / CEM
    cod_credito = memoria.calculo(
        "DEPOIS/CREDITO",
        "Créditos mensais de CBS e IBS sobre insumos tributados",
        credito,
        Unidade.REAIS,
        f"{cod_base_credito} × {cod_aliq_credito}",
        cod_base_credito,
        cod_aliq_credito,
    )
    carga_depois = debito - credito
    cod_carga_depois = memoria.calculo(
        "DEPOIS/CARGA",
        "Carga tributária mensal depois",
        carga_depois,
        Unidade.REAIS,
        f"{cod_debito} − {cod_credito}",
        cod_debito,
        cod_credito,
    )
    carga_efetiva_antes = carga_antes / base.valor * CEM
    carga_efetiva_depois = carga_depois / base.valor * CEM
    memoria.calculo(
        "ANTES/CARGA_EFETIVA",
        "Carga efetiva antes, em relação à base",
        carga_efetiva_antes,
        Unidade.PERCENTUAL,
        f"{cod_carga_antes} ÷ {cod_base}",
        cod_carga_antes,
        cod_base,
    )
    memoria.calculo(
        "DEPOIS/CARGA_EFETIVA",
        "Carga efetiva depois, em relação à base",
        carga_efetiva_depois,
        Unidade.PERCENTUAL,
        f"{cod_carga_depois} ÷ {cod_base}",
        cod_carga_depois,
        cod_base,
    )

    # --- ajuste: positivo ou negativo, sempre mostrado
    ajuste_mensal = arredondar(carga_depois - carga_antes)
    cod_ajuste = memoria.calculo(
        "AJUSTE_MENSAL",
        "Ajuste mensal do preço pela mudança de carga tributária",
        ajuste_mensal,
        Unidade.REAIS,
        f"{cod_carga_depois} − {cod_carga_antes}",
        cod_carga_depois,
        cod_carga_antes,
    )
    ajuste_anual = ajuste_mensal * DOZE
    memoria.calculo(
        "AJUSTE_ANUAL",
        "Ajuste anual do preço",
        ajuste_anual,
        Unidade.REAIS,
        f"{cod_ajuste} × 12",
        cod_ajuste,
    )
    base_ajustada = base.valor + ajuste_mensal
    memoria.calculo(
        "BASE_AJUSTADA",
        "Valor mensal do contrato com o ajuste",
        base_ajustada,
        Unidade.REAIS,
        f"{cod_base} + {cod_ajuste}",
        cod_base,
        cod_ajuste,
    )
    percentual = ajuste_mensal / base.valor * CEM
    memoria.calculo(
        "PERCENTUAL",
        "Ajuste em relação ao valor mensal do contrato",
        percentual,
        Unidade.PERCENTUAL,
        f"{cod_ajuste} ÷ {cod_base}",
        cod_ajuste,
        cod_base,
    )
    if ajuste_mensal > ZERO:
        sentido = Sentido.ACRESCIMO
    elif ajuste_mensal < ZERO:
        sentido = Sentido.REDUCAO
        alertas.append(
            "A carga tributária cai no ano de referência: o resultado é redução de preço "
            f"de {abs(ajuste_mensal)} por mês e deve constar do dossiê como tal."
        )
    else:
        sentido = Sentido.NEUTRO

    return ResultadoTributario(
        ano_referencia=ano_referencia,
        base=base.valor,
        aliquota_antes=aliquota_antes,
        carga_antes=arredondar(carga_antes),
        aliquota_depois=aliquota_depois,
        debito_depois=arredondar(debito),
        base_de_credito=arredondar(base_de_credito),
        aliquota_de_credito=aliquota_de_credito,
        credito=arredondar(credito),
        carga_depois=arredondar(carga_depois),
        carga_efetiva_antes=carga_efetiva_antes,
        carga_efetiva_depois=carga_efetiva_depois,
        ajuste_mensal=ajuste_mensal,
        ajuste_anual=ajuste_anual,
        base_ajustada=base_ajustada,
        percentual=percentual,
        componentes=tuple(calculados),
        sentido=sentido,
        alertas=tuple(alertas),
        memoria=memoria.linhas,
    )
