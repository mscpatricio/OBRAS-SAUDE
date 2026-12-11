"""03_Requerimento.docx — o requerimento em formato editável, com o cabeçalho do cliente (M5) —
e, no reajuste (P5), 05_Minuta_Apostilamento.docx, a minuta do termo que o órgão assina.

O texto vem do Markdown já conferido (sem HTML, imagem ou link). O cliente completa local,
data e o nome de quem assina; a minuta do apostilamento é sugestão para o órgão adaptar.
"""

from __future__ import annotations

import io

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt, RGBColor
from markdown_it import MarkdownIt

from app.dominio.enums import TipoTexto
from app.dominio.validadores import formatar_cnpj
from app.entregaveis.dossie import IDENTIDADE, Dossie

ESTILOS_DE_LISTA = {"bullet_list_open": "List Bullet", "ordered_list_open": "List Number"}


def _escrever_inline(paragrafo, filhos) -> None:
    negrito = italico = False
    for filho in filhos or []:
        if filho.type == "strong_open":
            negrito = True
        elif filho.type == "strong_close":
            negrito = False
        elif filho.type == "em_open":
            italico = True
        elif filho.type == "em_close":
            italico = False
        elif filho.type in ("softbreak", "hardbreak"):
            paragrafo.add_run().add_break() if filho.type == "hardbreak" else paragrafo.add_run(" ")
        elif filho.content:
            trecho = paragrafo.add_run(filho.content)
            trecho.bold, trecho.italic = negrito, italico


def escrever_markdown(documento, texto: str) -> None:
    """Títulos, parágrafos, listas, negrito e itálico. O que não for isso entra como texto."""
    fichas = MarkdownIt("commonmark", {"html": False}).disable(["image", "link", "autolink"]).parse(texto)
    listas: list[str] = []
    titulo = 0
    for ficha in fichas:
        if ficha.type in ESTILOS_DE_LISTA:
            listas.append(ESTILOS_DE_LISTA[ficha.type])
        elif ficha.type in ("bullet_list_close", "ordered_list_close"):
            listas.pop()
        elif ficha.type == "heading_open":
            titulo = int(ficha.tag[1])
        elif ficha.type == "heading_close":
            titulo = 0
        elif ficha.type == "inline":
            if titulo:
                paragrafo = documento.add_heading(level=min(titulo, 3))
            elif listas:
                paragrafo = documento.add_paragraph(style=listas[-1])
            else:
                paragrafo = documento.add_paragraph()
                paragrafo.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            _escrever_inline(paragrafo, ficha.children)
        elif ficha.type in ("fence", "code_block") and ficha.content.strip():
            documento.add_paragraph(ficha.content.strip())


def _novo_documento():
    documento = Document()
    secao = documento.sections[0]
    secao.page_width, secao.page_height = Cm(21), Cm(29.7)
    secao.left_margin, secao.right_margin = Cm(3), Cm(2)
    secao.top_margin, secao.bottom_margin = Cm(2.5), Cm(2)
    normal = documento.styles["Normal"]
    normal.font.name, normal.font.size = "Arial", Pt(11)
    for nivel in (1, 2, 3):
        estilo = documento.styles[f"Heading {nivel}"]
        estilo.font.name, estilo.font.size, estilo.font.color.rgb = "Arial", Pt(13 - nivel), RGBColor(0, 0, 0)
    return documento, secao


def _salvar(documento, titulo: str) -> bytes:
    documento.core_properties.title = titulo
    documento.core_properties.author = IDENTIDADE
    saida = io.BytesIO()
    documento.save(saida)
    return saida.getvalue()


def _aviso_de_minuta(cabecalho) -> None:
    aviso = cabecalho.add_run("\nMINUTA — sem aprovação do analista responsável")
    aviso.bold, aviso.font.size, aviso.font.color.rgb = True, Pt(9), RGBColor(0xAA, 0, 0)


def gerar(dossie: Dossie) -> bytes:
    cliente = dossie.caso.cliente
    documento, secao = _novo_documento()

    cabecalho = secao.header.paragraphs[0]
    cabecalho.alignment = WD_ALIGN_PARAGRAPH.CENTER
    nome = cabecalho.add_run(cliente.razao_social)
    nome.bold, nome.font.size = True, Pt(12)
    cabecalho.add_run(f"\nCNPJ {formatar_cnpj(cliente.cnpj)}").font.size = Pt(9)
    if dossie.minuta:
        _aviso_de_minuta(cabecalho)

    titulo = documento.add_paragraph()
    titulo.alignment = WD_ALIGN_PARAGRAPH.CENTER
    trecho = titulo.add_run(dossie.modulo.titulo_requerimento.upper())
    trecho.bold, trecho.font.size = True, Pt(13)

    escrever_markdown(documento, dossie.textos[TipoTexto.REQUERIMENTO])

    documento.add_paragraph()
    local = documento.add_paragraph("______________________, ____ de ________________ de ________.")
    local.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    documento.add_paragraph()
    documento.add_paragraph()
    assinatura = documento.add_paragraph()
    assinatura.alignment = WD_ALIGN_PARAGRAPH.CENTER
    assinatura.add_run("_____________________________________________\n")
    assinatura.add_run(cliente.razao_social).bold = True
    assinatura.add_run(f"\nCNPJ {formatar_cnpj(cliente.cnpj)}\nRepresentante legal")

    return _salvar(documento, f"{dossie.modulo.titulo_requerimento} — {dossie.contrato_rotulo}")


def gerar_apostilamento(dossie: Dossie) -> bytes:
    """A minuta do termo de apostilamento (só no reajuste). O ato é do órgão: o cabeçalho é o
    dele, e número do termo, dotação, local, data e autoridade ficam em branco."""
    contrato = dossie.caso.contrato
    documento, secao = _novo_documento()

    cabecalho = secao.header.paragraphs[0]
    cabecalho.alignment = WD_ALIGN_PARAGRAPH.CENTER
    nome = cabecalho.add_run(contrato.orgao.nome if contrato else "Órgão contratante")
    nome.bold, nome.font.size = True, Pt(12)
    cabecalho.add_run("\nMinuta sugerida pela contratada, para adaptação pelo órgão").font.size = Pt(9)
    if dossie.minuta:
        _aviso_de_minuta(cabecalho)

    titulo = documento.add_paragraph()
    titulo.alignment = WD_ALIGN_PARAGRAPH.CENTER
    trecho = titulo.add_run(f"TERMO DE APOSTILAMENTO Nº ____/______\n{dossie.contrato_rotulo.upper()}")
    trecho.bold, trecho.font.size = True, Pt(13)

    escrever_markdown(documento, dossie.textos[TipoTexto.APOSTILAMENTO])

    documento.add_paragraph()
    documento.add_paragraph("Dotação orçamentária: ______________________________________________.")
    local = documento.add_paragraph("______________________, ____ de ________________ de ________.")
    local.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    documento.add_paragraph()
    documento.add_paragraph()
    assinatura = documento.add_paragraph()
    assinatura.alignment = WD_ALIGN_PARAGRAPH.CENTER
    assinatura.add_run("_____________________________________________\n")
    assinatura.add_run("Autoridade competente").bold = True
    assinatura.add_run("\nNome, cargo e matrícula")
    return _salvar(documento, f"Minuta do termo de apostilamento — {dossie.contrato_rotulo}")
