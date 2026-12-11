"""Demonstração do motor com um caso fictício de repactuação.

    python -m app.motor.demonstracao

Imprime o resultado e a memória de cálculo completa, com a origem de cada número. Os dados são
inventados (10 serventes; piso de R$ 1.600,00 para R$ 1.720,00; vale-alimentação de R$ 400,00
para R$ 440,00) e servem só para mostrar o formato da saída.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from app.motor import VERSAO_MOTOR
from app.motor.base import Data, Origem, Valor, formatar_memoria, origens_primarias
from app.motor.planilha_in05 import Item, PostoPlanilha, TributoPlanilha
from app.motor.repactuacao import Alteracao, ResultadoRepactuacao, calcular_repactuacao

PROPOSTA = "planilha-da-proposta.pdf"
CCT = "cct-2026.pdf"


def _doc(numero: str, campo: str, pagina: int, documento: str = PROPOSTA) -> Valor:
    return Valor(Decimal(numero), Origem.de_documento(documento, pagina, campo))


def planilha_exemplo() -> PostoPlanilha:
    return PostoPlanilha(
        identificador="P01",
        funcao="Servente de limpeza",
        quantidade=_doc("10", "quantidade de serventes", 1),
        itens=(
            Item("1.A", "1", "Salário-base", valor=_doc("1600", "salário-base", 2), chave="salario_base"),
            Item("2.1.A", "2.1", "13º salário", percentual=_doc("8.33", "13º salário", 2), base=("M1",)),
            Item("2.1.B", "2.1", "Férias e adicional de férias", percentual=_doc("11.11", "férias", 2), base=("M1",)),
            Item("2.2.A", "2.2", "GPS, FGTS e outras contribuições", percentual=_doc("36.80", "encargos", 2), base=("M1", "M2.1")),
            Item("2.3.A", "2.3", "Vale-alimentação", valor=_doc("400", "vale-alimentação", 2), chave="vale_alimentacao"),
            Item(
                "2.3.B",
                "2.3",
                "Vale-transporte",
                valor=_doc("220", "custo do vale-transporte", 2),
                percentual=_doc("-6", "desconto legal do vale-transporte", 2),
                base=("1.A",),
                piso_zero=True,
            ),
            Item("3.A", "3", "Provisão para rescisão", percentual=_doc("4", "provisão para rescisão", 2), base=("M1",)),
            Item("4.1.A", "4.1", "Substituto nas ausências legais", percentual=_doc("3", "reposição", 2), base=("M1", "M2", "M3")),
            Item("5.A", "5", "Uniformes e materiais", valor=_doc("80", "insumos", 3)),
            Item("6.A", "6", "Custos indiretos", percentual=_doc("5", "custos indiretos", 3), base=("M1", "M2", "M3", "M4", "M5")),
            Item("6.B", "6", "Lucro", percentual=_doc("10", "lucro", 3), base=("M1", "M2", "M3", "M4", "M5", "6.A")),
        ),
        tributos=(
            TributoPlanilha("ISS", _doc("5", "ISS", 3)),
            TributoPlanilha("PIS", _doc("0.65", "PIS", 3)),
            TributoPlanilha("COFINS", _doc("3", "Cofins", 3)),
        ),
    )


def repactuacao_exemplo() -> ResultadoRepactuacao:
    return calcular_repactuacao(
        postos=[planilha_exemplo()],
        alteracoes=(
            Alteracao("salario_base", valor=_doc("1720", "piso do servente (cláusula 3ª)", 4, CCT)),
            Alteracao("vale_alimentacao", valor=_doc("440", "vale-alimentação (cláusula 12ª)", 7, CCT)),
        ),
        data_base_cct=Data(date(2026, 1, 1), Origem.de_documento(CCT, 1, "data-base")),
        data_provavel_aditivo=Data(
            date(2026, 4, 1), Origem.de_premissa("aditivo previsto para 01/04/2026")
        ),
        inicio_do_interregno=Data(
            date(2025, 1, 1), Origem.de_documento("proposta.pdf", 1, "data-base da CCT da proposta")
        ),
    )


def _numero(valor: Decimal) -> str:
    return f"{valor:,.2f}".replace(",", "§").replace(".", ",").replace("§", ".")


def _brl(valor: Decimal) -> str:
    return "R$ " + _numero(valor)


def relatorio() -> str:
    r = repactuacao_exemplo()
    posto = r.postos[0]
    partes = [
        f"EQUILIBRA·IA — motor de cálculo {VERSAO_MOTOR} — CASO FICTÍCIO DE DEMONSTRAÇÃO",
        "",
        "REPACTUAÇÃO",
        f"  Custo por empregado antes:   {_brl(posto.custo_por_empregado_antes)}",
        f"  Custo por empregado depois:  {_brl(posto.custo_por_empregado_depois)}",
        f"  Acréscimo por empregado:     {_brl(posto.acrescimo_por_empregado)}",
        f"  Acréscimo mensal ({posto.quantidade} empregados): {_brl(r.acrescimo_mensal)}",
        f"  Acréscimo anual:             {_brl(r.acrescimo_anual)}",
        f"  Retroativo ({r.meses_retroativos} meses):        {_brl(r.retroativo)}",
        f"  Interregno de 1 ano cumprido: {'sim' if r.interregno_cumprido else 'NÃO'}",
        "",
        "ITENS (por empregado)",
    ]
    for item in posto.itens:
        partes.append(
            f"  {item.codigo:<8} {item.descricao:<34} {_numero(item.antes):>10} → {_numero(item.depois):>10}"
            f"   {item.classificacao.value}"
        )
    partes += ["", "DE ONDE VEM O ACRÉSCIMO MENSAL (dados primários)"]
    for linha in origens_primarias(r.memoria, "ACRESCIMO_MENSAL"):
        partes.append(f"  [{linha.codigo}] {linha.descricao}: {linha.origem.descrever()}")
    partes += ["", "MEMÓRIA DE CÁLCULO COMPLETA", formatar_memoria(r.memoria)]
    return "\n".join(partes)


def main() -> None:
    print(relatorio())


if __name__ == "__main__":  # pragma: no cover
    main()
