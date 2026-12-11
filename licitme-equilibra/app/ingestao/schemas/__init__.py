"""Schemas de extração, um por tipo de documento. Tipos fora deste mapa (aditivo, escala,
edital, outro) são guardados e classificados, mas ainda não têm extração de campos."""

from __future__ import annotations

from app.dominio.enums import TipoDocumento
from app.ingestao.schemas.base import Bloco
from app.ingestao.schemas.cct import CCTExtraida
from app.ingestao.schemas.contrato import ContratoExtraido
from app.ingestao.schemas.folha import FolhaExtraida
from app.ingestao.schemas.nota_fiscal import NotaFiscalExtraida
from app.ingestao.schemas.planilha_proposta import PlanilhaPropostaExtraida

SCHEMAS: dict[TipoDocumento, type[Bloco]] = {
    TipoDocumento.CONTRATO: ContratoExtraido,
    TipoDocumento.PLANILHA_PROPOSTA: PlanilhaPropostaExtraida,
    TipoDocumento.CCT: CCTExtraida,
    TipoDocumento.FOLHA: FolhaExtraida,
    TipoDocumento.NOTA_FISCAL: NotaFiscalExtraida,
}
