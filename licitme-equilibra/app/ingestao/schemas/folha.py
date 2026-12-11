"""Folha de pagamento — por empregado (roteiro, M1.6).

O nome é extraído só para o analista vincular cada empregado ao posto; depois do vínculo
ele é mascarado (regra inegociável 7). O CPF nunca chega a este schema: é removido do
texto antes do envio à IA (app/ingestao/privacidade.py). O dossiê usa apenas função,
salário e quantidade.
"""

from __future__ import annotations

from typing import ClassVar

from pydantic import Field

from app.ingestao.schemas.base import Bloco, CampoDecimal, CampoDinheiro, CampoPessoal, CampoTexto


class EmpregadoFolha(Bloco):
    FORMA_GRUPO: ClassVar[bool] = True
    NOME_DO_ITEM: ClassVar[str] = "Empregado"

    nome: CampoPessoal = Field(title="Nome")
    funcao: CampoTexto = Field(title="Função")
    salario_base: CampoDinheiro = Field(title="Salário-base")
    adicionais: CampoDinheiro = Field(title="Adicionais", description="Soma dos adicionais pagos no mês, como informado na folha.")
    horas_extras: CampoDinheiro = Field(title="Horas extras", description="Valor pago em horas extras no mês.")
    jornada_semanal_horas: CampoDecimal = Field(title="Jornada semanal (horas)")
    escala: CampoTexto = Field(title="Escala", description='Como escrita, ex.: "6x1", "5x2", "12x36".')
    posto: CampoTexto = Field(title="Posto", description="Local ou posto de trabalho do empregado.")


class FolhaExtraida(Bloco):
    competencia: CampoTexto = Field(title="Competência", description='Mês de referência, como escrito, ex.: "11/2026".')
    empregados: list[EmpregadoFolha]
