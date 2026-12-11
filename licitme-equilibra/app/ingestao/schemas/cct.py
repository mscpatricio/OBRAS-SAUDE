"""Convenção coletiva de trabalho (roteiro, M1.6)."""

from __future__ import annotations

from pydantic import Field

from app.ingestao.schemas.base import Bloco, CampoData, CampoDinheiro, CampoPercentual, CampoTexto


class PisoCCT(Bloco):
    funcao: str = Field(description="Função ou cargo, como escrito na convenção.")
    piso: CampoDinheiro = Field(title="Piso salarial")

    def titulo(self, posicao: int) -> str:
        return f"Piso · {self.funcao}"


class AdicionalCCT(Bloco):
    descricao: str = Field(description='Nome do adicional, ex.: "Adicional de insalubridade".')
    percentual: CampoPercentual | None = Field(title="Percentual", description="Se for fixado em percentual; senão, null.")
    valor: CampoDinheiro | None = Field(title="Valor", description="Se for fixado em reais; senão, null.")

    def titulo(self, posicao: int) -> str:
        return self.descricao


class VerbaCCT(Bloco):
    descricao: str = Field(description="Nome da verba ou benefício, como escrito na convenção.")
    valor: CampoDinheiro = Field(title="Valor")

    def titulo(self, posicao: int) -> str:
        return self.descricao


class CCTExtraida(Bloco):
    sindicato_laboral: CampoTexto = Field(title="Sindicato laboral")
    sindicato_patronal: CampoTexto = Field(title="Sindicato patronal")
    registro_mediador: CampoTexto = Field(title="Registro no Mediador (MTE)", description="Número do registro, se constar.")
    data_base: CampoData = Field(title="Data-base")
    inicio_vigencia: CampoData = Field(title="Início da vigência")
    fim_vigencia: CampoData = Field(title="Fim da vigência")
    pisos: list[PisoCCT]
    adicionais: list[AdicionalCCT]
    vale_alimentacao: CampoDinheiro = Field(title="Vale-alimentação", description="Valor unitário fixado na convenção.")
    plano_saude: CampoDinheiro = Field(title="Plano de saúde", description="Valor mensal a cargo do empregador.")
    outras_verbas: list[VerbaCCT]
    clausula_jornada: CampoTexto = Field(title="Cláusula de jornada", description="Identificação e teor resumido, como escrito.")
    clausula_escala: CampoTexto = Field(title="Cláusula de escala", description="Identificação e teor resumido, como escrito.")
