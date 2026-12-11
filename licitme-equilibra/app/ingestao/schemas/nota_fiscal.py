"""Nota fiscal de serviços."""

from __future__ import annotations

from pydantic import Field

from app.ingestao.schemas.base import Bloco, CampoData, CampoDinheiro, CampoTexto


class NotaFiscalExtraida(Bloco):
    numero: CampoTexto = Field(title="Número da nota")
    data_emissao: CampoData = Field(title="Data de emissão")
    competencia: CampoTexto = Field(title="Competência", description='Mês de referência, como escrito, ex.: "11/2026".')
    tomador: CampoTexto = Field(title="Tomador do serviço")
    descricao_servicos: CampoTexto = Field(title="Descrição dos serviços")
    valor_bruto: CampoDinheiro = Field(title="Valor bruto")
    valor_iss: CampoDinheiro = Field(title="ISS")
    valor_liquido: CampoDinheiro = Field(title="Valor líquido")
