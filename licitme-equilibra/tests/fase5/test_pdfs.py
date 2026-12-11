"""One-pager do Raio-X e relatório mensal: o que sai no PDF é o que está gravado."""

from __future__ import annotations

import io
from datetime import date
from decimal import Decimal

import pytest
from pypdf import PdfReader
from sqlalchemy import select

from app.db.models import ContratoPncp, Norma
from app.entregaveis import carteira
from app.entregaveis.dossie import ErroDeEntregavel
from app.servicos import acompanhamento, comercial, gestao
from tests.fase5.conftest import HOJE, POSTOS, definir_premissas

D = Decimal


def _texto(pdf: bytes) -> list[str]:
    return [" ".join((p.extract_text() or "").split()) for p in PdfReader(io.BytesIO(pdf)).pages]


def _norma(db, codigo: str, dispositivo: str, conferida: bool, usuarios) -> None:
    db.add(
        Norma(
            codigo=codigo, dispositivo=dispositivo, texto_resumo="Resumo de teste.", url_oficial="https://example.org/norma",
            vigente_desde=date(2021, 4, 1), fonte="https://example.org/norma",
            conferido_em=HOJE if conferida else None, conferido_por_id=usuarios["analista"].id if conferida else None,
        )
    )  # fmt: skip
    db.commit()


@pytest.fixture
def estimativa(db, radar_sincronizado, usuarios):
    definir_premissas(db, usuarios["analista"])
    publicado = db.scalar(select(ContratoPncp).where(ContratoPncp.numero == "012/2026"))
    prospect = comercial.prospectar_do_radar(db, publicado, usuarios["comercial"])
    return comercial.gerar_estimativa(
        db, prospect=prospect, publicado=publicado, valor_mensal=D("42715.00"), postos=POSTOS, usuario=usuarios["comercial"], hoje=HOJE
    )


def test_one_pager_tem_uma_pagina_rotulo_de_estimativa_prazo_e_os_numeros_do_motor(db, estimativa, usuarios):
    _norma(db, "L14133-ART-131-PU", "Lei nº 14.133/2021, art. 131, parágrafo único", True, usuarios)
    _norma(db, "L14133-ART-135", "Lei nº 14.133/2021, art. 135", True, usuarios)
    _norma(db, "L14133-ART-124-II-D", "Lei nº 14.133/2021, art. 124, II, “d”", False, usuarios)  # não conferida
    pdf = carteira.gerar_one_pager(db, estimativa, HOJE)
    paginas = _texto(pdf)
    assert len(paginas) == 1
    t = paginas[0]
    assert "ESTIMATIVA" in t and "Isto é uma estimativa" in t
    assert "29/06/2027" in t  # a data-limite: véspera do fim da vigência
    # os três instrumentos e os totais, iguais aos do motor
    for valor in ("1.794,03", "1.993,37", "1.922,18", "4.015,21", "5.709,58", "7.574,79", "68.514,96", "42.715,00"):
        assert valor in t, valor
    assert "fim da escala 6x1" in t and "convenção coletiva" in t
    # norma conferida aparece; a que não foi conferida e as que não estão na base, não
    assert "art. 131, parágrafo único" in t and "art. 135" in t
    assert "art. 124" not in t and "art. 25" not in t
    assert "11.222.333/0001-81" in t and "012/2026" in t
    assert carteira.nome_do_one_pager(estimativa) == f"Raio-X_11222333000181_{estimativa.id:04d}.pdf"


def test_one_pager_sem_norma_conferida_nao_cita_lei(db, estimativa):
    t = _texto(carteira.gerar_one_pager(db, estimativa, HOJE))[0]
    assert "Lei" not in t and "art." not in t
    assert "29/06/2027" in t


def test_one_pager_que_nao_cabe_em_uma_pagina_e_recusado(db, estimativa):
    entrada = dict(estimativa.entrada_json)
    entrada["postos"] = [dict(entrada["postos"][0], funcao="Função de nome muito comprido " * 12) for _ in range(40)]
    estimativa.entrada_json = entrada
    with pytest.raises(ErroDeEntregavel, match="uma página"):
        carteira.gerar_one_pager(db, estimativa, HOJE)


def test_relatorio_mensal_em_pdf(db, cliente, usuarios, caso_entregue):
    acompanhamento.registrar_protocolo(db, caso_entregue, data=HOJE, numero="P-1", usuario=usuarios["analista"], hoje=HOJE)
    relatorio = gestao.gerar_relatorio(db, cliente, HOJE, HOJE, usuario=usuarios["analista"], fuso="UTC")
    t = " ".join(_texto(carteira.gerar_relatorio_mensal(relatorio)))
    assert "Relatório mensal da carteira" in t and "dezembro de 2026" in t
    assert "Amapá Serviços Gerais" in t and "11.222.333/0001-81" in t
    assert "012/2025" in t and "3.043,20" in t and "Entregue → Protocolado" in t
    assert "Página 1 de" in t and "Nenhum alerta" in t
    assert carteira.nome_do_relatorio(relatorio) == "Relatorio_11222333000181_2026-12.pdf"


def test_relatorio_de_carteira_vazia(db, cliente, usuarios):
    relatorio = gestao.gerar_relatorio(db, cliente, HOJE, HOJE)
    t = " ".join(_texto(carteira.gerar_relatorio_mensal(relatorio)))
    assert "Nenhum contrato vigente" in t and "Nenhum pedido" in t
