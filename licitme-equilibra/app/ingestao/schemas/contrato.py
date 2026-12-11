"""Contrato administrativo (roteiro, M1.6)."""

from __future__ import annotations

from pydantic import Field

from app.ingestao.schemas.base import Bloco, CampoData, CampoDinheiro, CampoInteiro, CampoTexto


class ContratoExtraido(Bloco):
    numero: CampoTexto = Field(title="Número do contrato", description='Como escrito no documento, ex.: "012/2025".')
    orgao: CampoTexto = Field(title="Órgão contratante", description="Nome do órgão ou entidade contratante.")
    objeto: CampoTexto = Field(title="Objeto", description="Objeto do contrato, como descrito na cláusula própria.")
    valor_mensal: CampoDinheiro = Field(title="Valor mensal")
    valor_global: CampoDinheiro = Field(title="Valor global")
    inicio_vigencia: CampoData = Field(title="Início da vigência")
    fim_vigencia: CampoData = Field(title="Fim da vigência")
    data_orcamento_estimado: CampoData = Field(
        title="Data do orçamento estimado",
        description="Data-base do orçamento estimado ou da proposta a que o contrato vincula o reajuste.",
    )
    reajuste_indice: CampoTexto = Field(title="Reajuste — índice", description='Índice da cláusula de reajuste, ex.: "IPCA".')
    reajuste_periodicidade_meses: CampoInteiro = Field(
        title="Reajuste — periodicidade (meses)", description="Intervalo mínimo entre reajustes, em meses."
    )
    clausula_repactuacao: CampoTexto = Field(
        title="Cláusula de repactuação", description="Identificação da cláusula que trata de repactuação, como escrita."
    )
    matriz_riscos: CampoTexto = Field(
        title="Matriz de riscos", description="Identificação da cláusula ou anexo de matriz de riscos, se houver."
    )
    clausula_prorrogacao: CampoTexto = Field(
        title="Cláusula de prorrogação", description="Identificação da cláusula que trata de prorrogação, como escrita."
    )
