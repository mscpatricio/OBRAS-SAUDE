"""Auditor de IA: segunda leitura, depois da determinística. Ele confere coerência — não
calcula e não aprova: quem decide é o analista."""

from __future__ import annotations

import json

import pytest

from app.auditor import auditor_ia
from app.ia.cliente import ErroIA
from tests.producao import apoio

TEXTOS = {"Requerimento": "O acréscimo mensal é de R$ 3.043,20.\nPede   deferimento."}


def _parecer(*achados) -> str:
    return json.dumps({"achados": list(achados)})


def _achado(gravidade="bloqueante", trecho="O acréscimo mensal é de R$ 3.043,20.") -> dict:
    return {"gravidade": gravidade, "trecho": trecho, "problema": "Diverge do cálculo.", "evidencia": "CALCULOS: ACRESCIMO_MENSAL"}


def _auditar(ia):
    return auditor_ia.auditar(
        ia, "modelo-y", textos=TEXTOS, dados_extraidos=["contrato.pdf, p. 1 — Número: 012/2026"],
        calculos=["ACRESCIMO_MENSAL — Acréscimo mensal: R$ 3.043,20"], normas=["Lei nº 14.133/2021, art. 135 — resumo"],
    )  # fmt: skip


def test_o_pedido_leva_texto_dados_calculos_e_normas(db):
    ia = apoio.IAFalsa(_parecer())
    achados, prompt_hash = _auditar(ia)
    assert achados == [] and len(prompt_hash) == 64
    pedido = ia.pedidos[0]
    assert pedido["modelo"] == "modelo-y" and pedido["referencia"] == "auditor"
    for trecho in ("=== Requerimento ===", "DADOS_EXTRAIDOS", "contrato.pdf, p. 1", "CALCULOS", "ACRESCIMO_MENSAL", "NORMAS_PERMITIDAS", "art. 135"):
        assert trecho in pedido["mensagem"]
    assert "audita um dossiê" in pedido["sistema"]


def test_cada_achado_diz_se_o_trecho_existe_no_texto():
    achados, _ = _auditar(
        apoio.IAFalsa(_parecer(_achado(), _achado("importante", "pede deferimento."), _achado("sugestao", "frase que não está no texto")))
    )
    assert [(a["gravidade"], a["localizado"]) for a in achados] == [("bloqueante", True), ("importante", True), ("sugestao", False)]


def test_json_invalido_ganha_segunda_chance_e_depois_vira_erro():
    ia = apoio.IAFalsa('{"achados": [{"gravidade": "gravíssimo"}]}', _parecer(_achado()))
    achados, _ = _auditar(ia)
    assert len(achados) == 1 and len(ia.pedidos) == 2 and "NÃO ERA UM JSON VÁLIDO" in ia.pedidos[1]["mensagem"]
    with pytest.raises(ErroIA, match="não devolveu um parecer válido em 2 tentativas"):
        _auditar(apoio.IAFalsa("isto não é json"))
