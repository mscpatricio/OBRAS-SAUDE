"""Schemas de extração: o Pydantic é quem valida o que a IA devolve."""

import json

import pytest
from pydantic import ValidationError

from app.dominio.enums import TipoDado, TipoDocumento
from app.ingestao.schemas import SCHEMAS
from app.ingestao.schemas.base import (
    CampoData,
    CampoDinheiro,
    CampoInteiro,
    CampoPercentual,
    CampoPessoal,
    CampoTexto,
    ValorInvalido,
    achatar,
    normalizar_digitado,
)
from app.ingestao.schemas.contrato import ContratoExtraido
from app.ingestao.schemas.folha import FolhaExtraida
from tests.conftest import FIXTURES

T = TipoDocumento


def _campo(valor, confianca=0.9, pagina=1, trecho="trecho"):
    return {"valor": valor, "pagina": pagina, "trecho_origem": trecho, "confianca": confianca}


def test_ha_schema_para_os_cinco_tipos_do_roteiro():
    assert set(SCHEMAS) == {T.CONTRATO, T.PLANILHA_PROPOSTA, T.CCT, T.FOLHA, T.NOTA_FISCAL}


@pytest.mark.parametrize(
    "classe, valor",
    [
        (CampoData, "01/03/2026"),
        (CampoData, "2026-02-30"),
        (CampoDinheiro, "42.715,00"),
        (CampoDinheiro, "R$ 100.00"),
        (CampoDinheiro, "10.123"),
        (CampoPercentual, "8,33"),
        (CampoPercentual, "8.33%"),
        (CampoInteiro, "10,0"),
        (CampoInteiro, "-3"),
    ],
)
def test_valor_fora_do_formato_canonico_e_rejeitado(classe, valor):
    with pytest.raises(ValidationError):
        classe.model_validate(_campo(valor))


@pytest.mark.parametrize(
    "classe, valor",
    [(CampoData, "2026-03-01"), (CampoDinheiro, "42715.00"), (CampoPercentual, "-6.00"), (CampoInteiro, "10")],
)
def test_valor_no_formato_canonico_e_aceito(classe, valor):
    assert classe.model_validate(_campo(valor)).valor == valor


def test_confianca_fora_de_zero_a_um_e_pagina_zero_sao_rejeitadas():
    with pytest.raises(ValidationError):
        CampoTexto.model_validate(_campo("x", confianca=1.2))
    with pytest.raises(ValidationError):
        CampoTexto.model_validate(_campo("x", confianca=-0.1))
    with pytest.raises(ValidationError):
        CampoTexto.model_validate(_campo("x", pagina=0))


def test_campo_ausente_tem_confianca_zero_mesmo_que_a_ia_diga_outra_coisa():
    """Ausência declarada pela IA sempre passa por uma pessoa."""
    campo = CampoTexto.model_validate(_campo(None, confianca=0.99))
    assert campo.valor is None and campo.confianca == 0.0
    assert CampoTexto.model_validate(_campo("   ", confianca=0.99)).confianca == 0.0


def test_trecho_e_limitado_a_200_caracteres():
    assert len(CampoTexto.model_validate(_campo("x", trecho="a" * 500)).trecho_origem) == 200


def test_campo_desconhecido_e_rejeitado():
    with pytest.raises(ValidationError):
        CampoTexto.model_validate({**_campo("x"), "calculo": "2+2"})
    dados = ContratoExtraido.vazio().model_dump()
    dados["valor_reajustado"] = _campo("1.00")
    with pytest.raises(ValidationError):
        ContratoExtraido.model_validate(dados)


def test_schema_vazio_tem_todos_os_campos_ausentes():
    planos = list(achatar(ContratoExtraido.vazio()))
    assert len(planos) == 13
    assert all(p.campo.valor is None and p.campo.confianca == 0.0 for p in planos)
    assert [p.rotulo for p in planos][:3] == ["Número do contrato", "Órgão contratante", "Objeto"]


def test_achatar_da_caminho_grupo_e_rotulo_a_cada_campo_da_folha():
    dados = FolhaExtraida.model_validate(json.loads((FIXTURES / "respostas_ia" / "folha.extracao.json").read_text("utf-8")))
    planos = list(achatar(dados))
    assert len(planos) == 41  # competência + 5 empregados × 8 campos
    caminhos = [p.caminho for p in planos]
    assert len(set(caminhos)) == len(caminhos)
    nome = next(p for p in planos if p.caminho == "empregados[2].nome")
    assert nome.grupo == "Empregado 3" and nome.rotulo == "Nome"
    assert isinstance(nome.campo, CampoPessoal) and nome.campo.PESSOAL
    assert sum(1 for p in planos if p.campo.PESSOAL) == 5


@pytest.mark.parametrize("nome", ["contrato", "planilha_proposta", "cct", "folha", "nota_fiscal_digitalizada"])
def test_respostas_fixas_da_ia_simulada_sao_validas(nome):
    pasta = FIXTURES / "respostas_ia"
    tipo = TipoDocumento(json.loads((pasta / f"{nome}.classificacao.json").read_text("utf-8"))["tipo"])
    SCHEMAS[tipo].model_validate(json.loads((pasta / f"{nome}.extracao.json").read_text("utf-8")))


@pytest.mark.parametrize(
    "tipo, digitado, esperado",
    [
        (TipoDado.DINHEIRO, "42.715,00", "42715.00"),
        (TipoDado.DINHEIRO, "R$ 1.234,5", "1234.50"),
        (TipoDado.DINHEIRO, "130", "130.00"),
        (TipoDado.DATA, "1/3/2026", "2026-03-01"),
        (TipoDado.DATA, "2026-03-01", "2026-03-01"),
        (TipoDado.PERCENTUAL, "8,33%", "8.33"),
        (TipoDado.PERCENTUAL, "-6,00", "-6.00"),
        (TipoDado.INTEIRO, "1.200", "1200"),
        (TipoDado.DECIMAL, "36,5", "36.5"),
        (TipoDado.TEXTO, "  Cláusula   Sétima ", "Cláusula Sétima"),
    ],
)
def test_normaliza_o_que_o_analista_digita(tipo, digitado, esperado):
    assert normalizar_digitado(tipo, digitado) == esperado


@pytest.mark.parametrize(
    "tipo, digitado",
    [
        (TipoDado.DINHEIRO, ""),
        (TipoDado.DINHEIRO, "muito"),
        (TipoDado.DINHEIRO, "10,123"),
        (TipoDado.DATA, "31/02/2026"),
        (TipoDado.DATA, "março de 2026"),
        (TipoDado.INTEIRO, "dez"),
        (TipoDado.INTEIRO, "10,5"),
    ],
)
def test_recusa_valor_digitado_fora_do_formato(tipo, digitado):
    with pytest.raises(ValorInvalido):
        normalizar_digitado(tipo, digitado)
