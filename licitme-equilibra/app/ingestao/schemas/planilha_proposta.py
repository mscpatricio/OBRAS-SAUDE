"""Planilha de custos e formação de preços da proposta — por posto, módulos 1 a 6 da
IN SEGES/MP nº 5/2017 (roteiro, M1.6)."""

from __future__ import annotations

from typing import ClassVar, Literal

from pydantic import Field

from app.ingestao.schemas.base import Bloco, CampoDinheiro, CampoInteiro, CampoPercentual

# Os mesmos grupos do motor (app/motor/planilha_in05.py)
Grupo = Literal["1", "2.1", "2.2", "2.3", "3", "4.1", "4.2", "5", "6"]


class RubricaPlanilha(Bloco):
    """Uma linha da planilha: a rubrica, com o percentual e/ou o valor em reais."""

    grupo: Grupo = Field(description="Módulo ou submódulo da IN 05/2017 a que a linha pertence.")
    descricao: str = Field(description="Nome da rubrica como escrito na planilha.")
    percentual: CampoPercentual | None = Field(
        title="Percentual", description="Percentual da linha, se a planilha o informar; senão, null."
    )
    valor: CampoDinheiro = Field(title="Valor", description="Valor mensal da linha, em reais, por empregado.")

    def titulo(self, posicao: int) -> str:
        return f"{self.grupo} · {self.descricao}"


class TributoPlanilhaExtraido(Bloco):
    nome: str = Field(description='Nome do tributo, ex.: "ISS", "PIS", "COFINS".')
    aliquota: CampoPercentual = Field(title="Alíquota")
    valor: CampoDinheiro = Field(title="Valor")

    def titulo(self, posicao: int) -> str:
        return f"Tributo {self.nome}"


class PostoPlanilhaExtraido(Bloco):
    FORMA_GRUPO: ClassVar[bool] = True

    funcao: str = Field(description="Função ou cargo do posto, como escrito na planilha.")
    quantidade: CampoInteiro = Field(title="Quantidade de empregados")
    rubricas: list[RubricaPlanilha] = Field(description="Linhas dos módulos 1 a 6, exceto tributos.")
    tributos: list[TributoPlanilhaExtraido]
    valor_por_empregado: CampoDinheiro = Field(title="Valor mensal por empregado")
    valor_mensal_do_posto: CampoDinheiro = Field(title="Valor mensal do posto")

    def titulo(self, posicao: int) -> str:
        return f"Posto {posicao} · {self.funcao}"


class PlanilhaPropostaExtraida(Bloco):
    postos: list[PostoPlanilhaExtraido]
    valor_mensal_total: CampoDinheiro = Field(title="Valor mensal total da proposta")
