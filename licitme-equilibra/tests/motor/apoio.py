"""Dados fictícios compartilhados pelos testes do motor. Nenhum valor aqui é parâmetro legal
real: são números redondos, escolhidos para permitir a conferência à mão."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from app.motor.base import Data, Origem, Valor
from app.motor.planilha_in05 import Item, PostoPlanilha, TributoPlanilha

D = Decimal
CONFERIDO = date(2026, 1, 15)


def doc(numero: str | int, campo: str, pagina: int = 1, documento: str = "planilha-proposta.pdf") -> Valor:
    """Valor extraído de um documento do caso."""
    return Valor(D(str(numero)), Origem.de_documento(documento, pagina, campo))


def base(numero: str | int, chave: str, tabela: str = "parametros") -> Valor:
    """Valor da base curada (fictício, mas já conferido)."""
    return Valor(D(str(numero)), Origem.de_base_curada(tabela, chave, "fonte fictícia de teste", CONFERIDO))


def data_doc(dia: date, campo: str, documento: str = "contrato.pdf", pagina: int = 1) -> Data:
    return Data(dia, Origem.de_documento(documento, pagina, campo))


def premissa(numero: str | int, descricao: str) -> Valor:
    """Valor adotado como premissa (declarada, sem documento)."""
    return Valor(D(str(numero)), Origem.de_premissa(descricao))


def data_premissa(dia: date, descricao: str) -> Data:
    return Data(dia, Origem.de_premissa(descricao))


TRIBUTOS = (
    TributoPlanilha("ISS", doc("5", "ISS", 3)),
    TributoPlanilha("PIS", doc("0.65", "PIS", 3)),
    TributoPlanilha("COFINS", doc("3", "Cofins", 3)),
)


def posto_servente(
    salario: str = "1600", vale_alimentacao: str = "400", quantidade: int = 10, identificador: str = "P01"
) -> PostoPlanilha:
    """Planilha fictícia de servente de limpeza. Percentuais redondos de propósito."""
    return PostoPlanilha(
        identificador=identificador,
        funcao="Servente de limpeza",
        quantidade=doc(quantidade, "quantidade de serventes"),
        itens=(
            Item("1.A", "1", "Salário-base", valor=doc(salario, "salário-base", 2), chave="salario_base"),
            Item("2.1.A", "2.1", "13º salário", percentual=doc("8.33", "13º", 2), base=("M1",)),
            Item("2.1.B", "2.1", "Férias e adicional de férias", percentual=doc("11.11", "férias", 2), base=("M1",)),
            Item("2.2.A", "2.2", "GPS, FGTS e outras contribuições", percentual=doc("36.80", "encargos", 2), base=("M1", "M2.1")),
            Item("2.3.A", "2.3", "Vale-alimentação", valor=doc(vale_alimentacao, "vale-alimentação", 2), chave="vale_alimentacao"),
            Item(
                "2.3.B",
                "2.3",
                "Vale-transporte",
                valor=doc("220", "custo do vale-transporte", 2),
                percentual=doc("-6", "desconto legal do vale-transporte", 2),
                base=("1.A",),
                chave="vale_transporte",
                piso_zero=True,
            ),
            Item("3.A", "3", "Provisão para rescisão", percentual=doc("4", "rescisão", 2), base=("M1",)),
            Item("4.1.A", "4.1", "Substituto nas ausências legais", percentual=doc("3", "reposição", 2), base=("M1", "M2", "M3")),
            Item("5.A", "5", "Uniformes e materiais", valor=doc("80", "insumos", 3)),
            Item("6.A", "6", "Custos indiretos", percentual=doc("5", "custos indiretos", 3), base=("M1", "M2", "M3", "M4", "M5")),
            Item("6.B", "6", "Lucro", percentual=doc("10", "lucro", 3), base=("M1", "M2", "M3", "M4", "M5", "6.A")),
        ),
        tributos=TRIBUTOS,
    )
