"""Regra 2.1 — Planilha de custos e formação de preços (IN SEGES/MP 05/2017, Anexo VII-D).

Recalcula os módulos 1 a 6 por posto a partir dos parâmetros da planilha do cliente. O motor
não embute percentual nenhum: encargos, provisões, reposição, custos indiretos, lucro e
tributos são os da proposta, lidos do documento. Cada item é

    valor do item = parcela fixa (R$) + percentual × soma das bases

onde as bases são itens ou módulos já calculados. Isso cobre o que as planilhas reais trazem:
valor fixo (salário, vale-alimentação), percentual sobre base (13º sobre o módulo 1, encargos
sobre módulo 1 + submódulo 2.1) e os dois juntos (vale-transporte = custo − 6% do salário).

A parcela fixa pode ser um valor unitário vezes uma quantidade por mês (`multiplicador`) —
é como as convenções fixam o vale-alimentação: tantos reais por dia trabalhado.

Tributos incidem sobre o faturamento ("por dentro"):

    preço por empregado = custo sem tributos ÷ (1 − soma das alíquotas)

Saídas: custo mensal por empregado (2 casas), por posto (= por empregado × quantidade) e total
do contrato (= soma dos postos). Como o total é a soma de parcelas já arredondadas, a planilha
fecha ao centavo.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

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

# Grupos de itens, na ordem de cálculo. O grupo "6" reúne custos indiretos e lucro; os tributos
# do módulo 6 ficam à parte porque não têm base própria: incidem sobre o preço.
GRUPOS: tuple[str, ...] = ("1", "2.1", "2.2", "2.3", "3", "4.1", "4.2", "5", "6")

NOMES: dict[str, str] = {
    "M1": "Módulo 1 — Composição da remuneração",
    "M2.1": "Submódulo 2.1 — 13º salário, férias e adicional de férias",
    "M2.2": "Submódulo 2.2 — GPS, FGTS e outras contribuições",
    "M2.3": "Submódulo 2.3 — Benefícios mensais e diários",
    "M2": "Módulo 2 — Encargos e benefícios anuais, mensais e diários",
    "M3": "Módulo 3 — Provisão para rescisão",
    "M4.1": "Submódulo 4.1 — Substituto nas ausências legais",
    "M4.2": "Submódulo 4.2 — Substituto na intrajornada",
    "M4": "Módulo 4 — Custo de reposição do profissional ausente",
    "M5": "Módulo 5 — Insumos diversos",
    "M6.CL": "Módulo 6 — Custos indiretos e lucro",
}

# Cada agregado e os grupos que o formam. Um agregado só pode servir de base depois que todos
# os seus grupos foram calculados.
AGREGADOS: dict[str, tuple[str, ...]] = {
    "M1": ("1",),
    "M2.1": ("2.1",),
    "M2.2": ("2.2",),
    "M2.3": ("2.3",),
    "M2": ("2.1", "2.2", "2.3"),
    "M3": ("3",),
    "M4.1": ("4.1",),
    "M4.2": ("4.2",),
    "M4": ("4.1", "4.2"),
    "M5": ("5",),
    "M6.CL": ("6",),
}

RESERVADOS = frozenset(AGREGADOS) | {"QTD", "SUBTOTAL", "ALIQUOTAS", "PRECO", "TRIBUTOS", "UNITARIO", "POSTO"}


@dataclass(frozen=True)
class Item:
    """Uma linha da planilha. `chave` identifica o item para a repactuação
    (ex.: `salario_base`, `vale_alimentacao`)."""

    codigo: str
    grupo: str
    descricao: str
    valor: Valor | None = None
    percentual: Valor | None = None
    base: tuple[str, ...] = ()
    chave: str | None = None
    piso_zero: bool = False
    # Quantidade por mês que multiplica `valor` (ex.: dias de vale-alimentação)
    multiplicador: Valor | None = None

    def __post_init__(self) -> None:
        if self.grupo not in GRUPOS:
            raise ErroDeCalculo(f"Item {self.codigo}: grupo desconhecido ({self.grupo}).")
        if not self.codigo or "/" in self.codigo or self.codigo in RESERVADOS:
            raise ErroDeCalculo(f"Código de item inválido ou reservado: {self.codigo!r}.")
        if self.codigo.startswith("T.") or self.codigo.endswith(("%", ".fixo", ".unit", ".qtd")):
            raise ErroDeCalculo(f"Código de item reservado: {self.codigo!r}.")
        if self.valor is None and self.percentual is None:
            raise ErroDeCalculo(f"Item {self.codigo}: informe valor fixo, percentual ou ambos.")
        if self.percentual is not None and not self.base:
            raise ErroDeCalculo(f"Item {self.codigo}: percentual sem base de incidência.")
        if self.percentual is None and self.base:
            raise ErroDeCalculo(f"Item {self.codigo}: base de incidência sem percentual.")
        if self.multiplicador is not None:
            if self.valor is None:
                raise ErroDeCalculo(f"Item {self.codigo}: quantidade por mês sem valor unitário.")
            if self.multiplicador.valor <= ZERO:
                raise ErroDeCalculo(f"Item {self.codigo}: a quantidade por mês deve ser maior que zero.")
        object.__setattr__(self, "base", tuple(self.base))


@dataclass(frozen=True)
class TributoPlanilha:
    """Tributo do módulo 6, com a alíquota em % que consta na proposta."""

    nome: str
    aliquota: Valor

    def __post_init__(self) -> None:
        if not self.nome or "/" in self.nome:
            raise ErroDeCalculo(f"Nome de tributo inválido: {self.nome!r}.")
        if self.aliquota.valor < ZERO:
            raise ErroDeCalculo(f"Alíquota negativa para {self.nome}.")


@dataclass(frozen=True)
class PostoPlanilha:
    """Um tipo de posto da planilha: função, quantidade de empregados e os itens de custo
    por empregado."""

    identificador: str
    funcao: str
    quantidade: Valor
    itens: tuple[Item, ...]
    tributos: tuple[TributoPlanilha, ...] = ()
    valor_contratado_por_empregado: Valor | None = None

    def __post_init__(self) -> None:
        if not self.identificador or "/" in self.identificador or ":" in self.identificador:
            raise ErroDeCalculo(f"Identificador de posto inválido: {self.identificador!r}.")
        inteiro_positivo(self.quantidade, f"Posto {self.identificador}, quantidade")
        object.__setattr__(self, "itens", tuple(self.itens))
        object.__setattr__(self, "tributos", tuple(self.tributos))
        codigos = [i.codigo for i in self.itens]
        if len(set(codigos)) != len(codigos):
            raise ErroDeCalculo(f"Posto {self.identificador}: há itens com o mesmo código.")
        nomes = [t.nome for t in self.tributos]
        if len(set(nomes)) != len(nomes):
            raise ErroDeCalculo(f"Posto {self.identificador}: tributo repetido.")
        if not self.itens:
            raise ErroDeCalculo(f"Posto {self.identificador}: planilha sem itens.")


@dataclass(frozen=True)
class ItemCalculado:
    codigo: str
    grupo: str
    descricao: str
    chave: str | None
    valor: Decimal  # exato, por empregado

    @property
    def exibido(self) -> Decimal:
        return arredondar(self.valor)


@dataclass(frozen=True)
class TributoCalculado:
    nome: str
    aliquota: Decimal
    valor: Decimal  # exato, por empregado


@dataclass(frozen=True)
class ResultadoPosto:
    identificador: str
    funcao: str
    quantidade: int
    itens: tuple[ItemCalculado, ...]
    modulos: dict[str, Decimal]  # agregados exatos, por empregado
    custo_sem_tributos: Decimal  # exato
    tributos: tuple[TributoCalculado, ...]
    preco_exato: Decimal
    custo_por_empregado: Decimal  # 2 casas
    custo_mensal: Decimal  # custo_por_empregado × quantidade
    diferenca_para_contratado: Decimal | None


@dataclass(frozen=True)
class ResultadoPlanilha:
    postos: tuple[ResultadoPosto, ...]
    total_mensal: Decimal
    total_anual: Decimal
    alertas: tuple[str, ...]
    memoria: tuple[LinhaMemoria, ...]

    def posto(self, identificador: str) -> ResultadoPosto:
        for posto in self.postos:
            if posto.identificador == identificador:
                return posto
        raise ErroDeCalculo(f"Não há posto {identificador} na planilha.")


def _calcular_posto(
    posto: PostoPlanilha, prefixo: str, memoria: Memoria, alertas: list[str]
) -> ResultadoPosto:
    p = f"{prefixo}{posto.identificador}/"
    quantidade = inteiro_positivo(posto.quantidade, f"Posto {posto.identificador}, quantidade")
    cod_qtd = memoria.entrada(
        f"{p}QTD", f"{posto.funcao} — quantidade de empregados", posto.quantidade, Unidade.QUANTIDADE
    )

    valores: dict[str, Decimal] = {}
    calculados: list[ItemCalculado] = []
    codigos_do_grupo: dict[str, list[str]] = {g: [] for g in GRUPOS}
    grupos_prontos: set[str] = set()

    def registrar_agregados() -> None:
        for agregado, grupos in AGREGADOS.items():
            if agregado in valores or not grupos_prontos.issuperset(grupos):
                continue
            partes = [c for g in grupos for c in codigos_do_grupo[g]]
            valores[agregado] = sum((valores[c] for c in partes), ZERO)
            formula = " + ".join(partes) if partes else "sem itens na planilha"
            memoria.calculo(
                f"{p}{agregado}",
                NOMES[agregado],
                valores[agregado],
                Unidade.REAIS,
                formula,
                *(f"{p}{c}" for c in partes),
            )

    for grupo in GRUPOS:
        for item in (i for i in posto.itens if i.grupo == grupo):
            operandos: list[str] = []
            termos: list[str] = []
            total = ZERO
            if item.valor is not None:
                # Item só de valor fixo: a própria linha do item é a entrada, com a origem
                # do documento. Com percentual junto, a parcela fixa ganha linha própria.
                # Valor unitário × quantidade: as duas entradas e a multiplicação ficam à vista.
                so_fixo = item.percentual is None
                cod_fixo = f"{p}{item.codigo}" if so_fixo else f"{p}{item.codigo}.fixo"
                nome_fixo = item.descricao if so_fixo else f"{item.descricao} — parcela fixa"
                if item.multiplicador is None:
                    fixo = item.valor.valor
                    memoria.entrada(cod_fixo, nome_fixo, item.valor, Unidade.REAIS)
                else:
                    cod_unit = memoria.entrada(
                        f"{p}{item.codigo}.unit", f"{item.descricao} — valor unitário", item.valor, Unidade.REAIS
                    )
                    cod_qtd = memoria.entrada(
                        f"{p}{item.codigo}.qtd",
                        f"{item.descricao} — quantidade por mês",
                        item.multiplicador,
                        Unidade.QUANTIDADE,
                    )
                    fixo = item.valor.valor * item.multiplicador.valor
                    memoria.calculo(
                        cod_fixo, nome_fixo, fixo, Unidade.REAIS, f"{cod_unit} × {cod_qtd}", cod_unit, cod_qtd
                    )
                if so_fixo:
                    valores[item.codigo] = fixo
                    calculados.append(ItemCalculado(item.codigo, grupo, item.descricao, item.chave, fixo))
                    codigos_do_grupo[grupo].append(item.codigo)
                    continue
                operandos.append(cod_fixo)
                termos.append(cod_fixo)
                total += fixo
            assert item.percentual is not None
            faltando = [b for b in item.base if b not in valores]
            if faltando:
                raise ErroDeCalculo(
                    f"Posto {posto.identificador}, item {item.codigo}: a base "
                    f"{', '.join(faltando)} não existe ou ainda não foi calculada "
                    "(um item só pode incidir sobre itens e módulos anteriores a ele)."
                )
            cod_pct = memoria.entrada(
                f"{p}{item.codigo}%",
                f"{item.descricao} — percentual",
                item.percentual,
                Unidade.PERCENTUAL,
            )
            bases = [f"{p}{b}" for b in item.base]
            soma_bases = sum((valores[b] for b in item.base), ZERO)
            total += item.percentual.valor / CEM * soma_bases
            operandos += [cod_pct, *bases]
            incidencia = bases[0] if len(bases) == 1 else "(" + " + ".join(bases) + ")"
            termos.append(f"{cod_pct} × {incidencia}")
            formula = " + ".join(termos)
            if item.piso_zero:
                total = max(total, ZERO)
                formula = f"máx(0, {formula})"
            valores[item.codigo] = total
            memoria.calculo(
                f"{p}{item.codigo}", item.descricao, total, Unidade.REAIS, formula, *operandos
            )
            calculados.append(ItemCalculado(item.codigo, grupo, item.descricao, item.chave, total))
            codigos_do_grupo[grupo].append(item.codigo)
        grupos_prontos.add(grupo)
        registrar_agregados()

    partes_subtotal = ("M1", "M2", "M3", "M4", "M5", "M6.CL")
    subtotal = sum((valores[m] for m in partes_subtotal), ZERO)
    cod_subtotal = memoria.calculo(
        f"{p}SUBTOTAL",
        "Custo por empregado antes dos tributos",
        subtotal,
        Unidade.REAIS,
        " + ".join(partes_subtotal),
        *(f"{p}{m}" for m in partes_subtotal),
    )

    cods_aliquotas = [
        memoria.entrada(f"{p}T.{t.nome}%", f"{t.nome} — alíquota", t.aliquota, Unidade.PERCENTUAL)
        for t in posto.tributos
    ]
    soma_aliquotas = sum((t.aliquota.valor for t in posto.tributos), ZERO)
    if soma_aliquotas >= CEM:
        raise ErroDeCalculo(
            f"Posto {posto.identificador}: a soma das alíquotas ({soma_aliquotas}%) "
            "tem de ser menor que 100%."
        )
    cod_aliquotas = memoria.calculo(
        f"{p}ALIQUOTAS",
        "Soma das alíquotas dos tributos sobre o faturamento",
        soma_aliquotas,
        Unidade.PERCENTUAL,
        " + ".join(cods_aliquotas) if cods_aliquotas else "planilha sem tributos",
        *cods_aliquotas,
    )
    preco = subtotal / (1 - soma_aliquotas / CEM)
    cod_preco = memoria.calculo(
        f"{p}PRECO",
        "Preço por empregado, com os tributos por dentro (valor exato)",
        preco,
        Unidade.REAIS,
        f"{cod_subtotal} ÷ (1 − {cod_aliquotas})",
        cod_subtotal,
        cod_aliquotas,
    )
    tributos = []
    for tributo, cod_aliquota in zip(posto.tributos, cods_aliquotas, strict=True):
        valor = preco * tributo.aliquota.valor / CEM
        memoria.calculo(
            f"{p}T.{tributo.nome}",
            f"{tributo.nome} — valor",
            valor,
            Unidade.REAIS,
            f"{cod_preco} × {cod_aliquota}",
            cod_preco,
            cod_aliquota,
        )
        tributos.append(TributoCalculado(tributo.nome, tributo.aliquota.valor, valor))
    memoria.calculo(
        f"{p}TRIBUTOS",
        "Tributos por empregado",
        preco - subtotal,
        Unidade.REAIS,
        f"{cod_preco} − {cod_subtotal}",
        cod_preco,
        cod_subtotal,
    )

    unitario = arredondar(preco)
    cod_unitario = memoria.calculo(
        f"{p}UNITARIO",
        f"{posto.funcao} — custo mensal por empregado",
        unitario,
        Unidade.REAIS,
        f"{cod_preco} arredondado a 2 casas",
        cod_preco,
    )
    custo_mensal = unitario * quantidade
    memoria.calculo(
        f"{p}POSTO",
        f"{posto.funcao} — custo mensal do posto",
        custo_mensal,
        Unidade.REAIS,
        f"{cod_unitario} × {cod_qtd}",
        cod_unitario,
        cod_qtd,
    )

    diferenca = None
    if posto.valor_contratado_por_empregado is not None:
        cod_contratado = memoria.entrada(
            f"{p}CONTRATADO",
            f"{posto.funcao} — valor por empregado que consta no contrato",
            posto.valor_contratado_por_empregado,
            Unidade.REAIS,
        )
        diferenca = unitario - arredondar(posto.valor_contratado_por_empregado.valor)
        memoria.calculo(
            f"{p}CONFERENCIA",
            "Diferença entre o recálculo e o valor contratado",
            diferenca,
            Unidade.REAIS,
            f"{cod_unitario} − {cod_contratado}",
            cod_unitario,
            cod_contratado,
        )
        if diferenca != ZERO:
            alertas.append(
                f"Posto {posto.identificador}: o recálculo ({unitario}) não reproduz o valor "
                f"contratado ({arredondar(posto.valor_contratado_por_empregado.valor)}); "
                f"diferença de {diferenca} por empregado. Revise os parâmetros da planilha."
            )

    return ResultadoPosto(
        identificador=posto.identificador,
        funcao=posto.funcao,
        quantidade=quantidade,
        itens=tuple(calculados),
        modulos={m: valores[m] for m in AGREGADOS},
        custo_sem_tributos=subtotal,
        tributos=tuple(tributos),
        preco_exato=preco,
        custo_por_empregado=unitario,
        custo_mensal=custo_mensal,
        diferenca_para_contratado=diferenca,
    )


@com_contexto_do_motor
def calcular_planilha(postos: Sequence[PostoPlanilha], *, prefixo: str = "") -> ResultadoPlanilha:
    """Recalcula a planilha inteira. `prefixo` distingue as linhas da memória quando duas
    planilhas convivem no mesmo cálculo (ex.: "ANTES:" e "DEPOIS:" na repactuação)."""
    if not postos:
        raise ErroDeCalculo("Planilha sem postos.")
    identificadores = [p.identificador for p in postos]
    if len(set(identificadores)) != len(identificadores):
        raise ErroDeCalculo("Há postos com o mesmo identificador na planilha.")

    memoria = Memoria()
    alertas: list[str] = []
    resultados = tuple(_calcular_posto(p, prefixo, memoria, alertas) for p in postos)

    total_mensal = sum((r.custo_mensal for r in resultados), ZERO)
    cods_postos = [f"{prefixo}{r.identificador}/POSTO" for r in resultados]
    cod_total = memoria.calculo(
        f"{prefixo}TOTAL_MENSAL",
        "Valor mensal do contrato",
        total_mensal,
        Unidade.REAIS,
        "soma dos postos",
        *cods_postos,
    )
    total_anual = total_mensal * DOZE
    memoria.calculo(
        f"{prefixo}TOTAL_ANUAL",
        "Valor anual do contrato",
        total_anual,
        Unidade.REAIS,
        f"{cod_total} × 12",
        cod_total,
    )
    return ResultadoPlanilha(
        postos=resultados,
        total_mensal=total_mensal,
        total_anual=total_anual,
        alertas=tuple(alertas),
        memoria=memoria.linhas,
    )
