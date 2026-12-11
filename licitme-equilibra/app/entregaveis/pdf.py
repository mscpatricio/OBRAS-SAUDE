"""01_Dossie_Protocolo.pdf e 04_Resumo_Diretoria.pdf (M5).

O dossiê é montado em três partes:

1. o corpo (capa, sumário, requerimento, nota técnica, tabelas), de HTML para PDF;
2. os anexos, cada página do original encaixada numa folha A4 com margem para o carimbo;
3. o carimbo, aplicado sobre TODAS as folhas: "Página X de Y", a identificação do anexo e,
   na minuta, a marca-d'água.

O HTML é gerado aqui, a partir de textos que passaram pela conferência (sem HTML, sem
imagem, sem link), e o conversor é proibido de buscar qualquer recurso externo.
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markdown_it import MarkdownIt
from markupsafe import Markup
from pypdf import PageObject, PdfReader, PdfWriter, Transformation
from pypdf.errors import PyPdfError

from app.dominio.enums import TipoTexto
from app.dominio.validadores import formatar_brl, formatar_cnpj
from app.entregaveis.dossie import (
    IDENTIDADE,
    IDENTIDADE_DESCRICAO,
    IDENTIDADE_ENDERECO,
    Anexo,
    Dossie,
    ErroDeEntregavel,
)
from app.entregaveis.xlsx import ROTULOS_CLASSIFICACAO
from app.motor.base import formatar_numero

MODELOS = Path(__file__).parent / "templates"
A4 = (595.276, 841.89)  # pontos
# Área de uma folha A4 em que a página do anexo é encaixada (sobra para o carimbo)
MARGEM_LATERAL, MARGEM_DE_BAIXO, MARGEM_DE_CIMA = 26.0, 54.0, 46.0
SECOES = (
    ("Requerimento", "sec-requerimento"),
    ("Nota técnica", "sec-nota"),
    ("Quadro-resumo do pedido", "sec-resumo"),
    ("Planilha de custos — proposta × repactuada", "sec-planilhas"),
    ("Memória de cálculo", "sec-memoria"),
    ("Normas citadas e relação de anexos", "sec-normas"),
)


def _markdown() -> MarkdownIt:
    # Sem HTML cru, sem imagem e sem link: o texto não traz nada de fora para o PDF.
    return MarkdownIt("commonmark", {"html": False}).disable(["image", "link", "autolink"])


def markdown_para_html(texto: str) -> Markup:
    return Markup(_markdown().render(texto))


def _data(valor: date | None) -> str:
    return f"{valor:%d/%m/%Y}" if valor else "—"


def _pct(valor: Decimal) -> str:
    return f"{valor.normalize():f}".replace(".", ",") + "%"


def _ambiente() -> Environment:
    ambiente = Environment(loader=FileSystemLoader(MODELOS), autoescape=select_autoescape(["html"]))
    ambiente.filters.update(brl=formatar_brl, data=_data, pct=_pct, numero=formatar_numero)
    return ambiente


def _para_pdf(html: str):
    """Converte e devolve o documento do WeasyPrint. Só `data:` é aceito como recurso."""
    from weasyprint import HTML
    from weasyprint.urls import URLFetcher

    return HTML(string=html, base_url=None, url_fetcher=URLFetcher(allowed_protocols=("data",))).render()


def _contexto(dossie: Dossie, fuso: str) -> dict:
    aprovado_em = ""
    if dossie.aprovacao is not None:
        momento = dossie.aprovacao.data_hora
        if momento.tzinfo is None:  # o SQLite devolve sem fuso; o valor gravado é UTC
            momento = momento.replace(tzinfo=ZoneInfo("UTC"))
        aprovado_em = f"{momento.astimezone(ZoneInfo(fuso)):%d/%m/%Y às %H:%M}"
    return {
        "d": dossie,
        "r": dossie.resultado,
        "cnpj": formatar_cnpj(dossie.caso.cliente.cnpj),
        "identidade": IDENTIDADE,
        "identidade_descricao": IDENTIDADE_DESCRICAO,
        "identidade_endereco": IDENTIDADE_ENDERECO,
        "aprovado_em": aprovado_em,
    }


# ------------------------------------------------------------------ anexos


@dataclass
class _Folha:
    original: PageObject  # página do anexo, já sem rotação pendente
    largura: float  # da folha A4 em que ela será encaixada
    altura: float
    encaixe: Transformation
    topo: str
    deitada: bool


def _imagem_para_pdf(conteudo: bytes) -> bytes:
    from PIL import Image

    saida = io.BytesIO()
    with Image.open(io.BytesIO(conteudo)) as imagem:
        imagem.convert("RGB").save(saida, format="PDF", resolution=150.0)
    return saida.getvalue()


def _folhas_do_anexo(anexo: Anexo) -> list[_Folha]:
    """Cada página do original, centralizada numa folha A4 (em pé ou deitada, como a original)
    e reduzida, se preciso, para caber na área útil. Nunca é ampliada."""
    try:
        conteudo = anexo.conteudo if anexo.formato == "pdf" else _imagem_para_pdf(anexo.conteudo)
        leitor = PdfReader(io.BytesIO(conteudo))
        if leitor.is_encrypted:
            raise ErroDeEntregavel(f"O anexo “{anexo.nome_arquivo}” está protegido por senha e não pode ser juntado.")
        copia = PdfWriter(clone_from=leitor)
        folhas = []
        total = len(copia.pages)
        for numero, original in enumerate(copia.pages, start=1):
            original.transfer_rotation_to_content()
            caixa = original.cropbox
            largura, altura = float(caixa.width), float(caixa.height)
            if largura <= 0 or altura <= 0:
                raise ValueError("página sem dimensões")
            deitada = largura > altura
            folha_l, folha_a = (A4[1], A4[0]) if deitada else A4
            util_l, util_a = folha_l - 2 * MARGEM_LATERAL, folha_a - MARGEM_DE_BAIXO - MARGEM_DE_CIMA
            escala = min(util_l / largura, util_a / altura, 1.0)
            x = MARGEM_LATERAL + (util_l - largura * escala) / 2 - float(caixa.left) * escala
            y = MARGEM_DE_BAIXO + (util_a - altura * escala) / 2 - float(caixa.bottom) * escala
            encaixe = Transformation().scale(escala).translate(x, y)
            topo = f"{anexo.titulo} · {anexo.nome_arquivo} · folha {numero} de {total}"
            folhas.append(_Folha(original, folha_l, folha_a, encaixe, topo, deitada))
        return folhas
    except ErroDeEntregavel:
        raise
    except (PyPdfError, OSError, ValueError) as erro:
        raise ErroDeEntregavel(f"O anexo “{anexo.nome_arquivo}” não pôde ser lido para entrar no dossiê: {erro}") from erro


# ------------------------------------------------------------------ dossiê


def _corpo(dossie: Dossie, ambiente: Environment, contexto: dict, sumario, anexos):
    r = dossie.resultado
    html = ambiente.get_template("dossie.html").render(
        **contexto,
        sumario=sumario,
        anexos=anexos,
        requerimento=markdown_para_html(dossie.textos[TipoTexto.REQUERIMENTO]),
        nota_tecnica=markdown_para_html(dossie.textos[TipoTexto.NOTA_TECNICA]),
        postos=list(zip(r.planilha_antes.postos, r.planilha_depois.postos, r.postos, strict=True)),
        situacoes=ROTULOS_CLASSIFICACAO,
    )
    return _para_pdf(html)


def _paginas_das_secoes(documento) -> dict[str, int]:
    onde: dict[str, int] = {}
    for numero, pagina in enumerate(documento.pages, start=1):
        for ancora in pagina.anchors:
            onde.setdefault(ancora, numero)
    return onde


def gerar_dossie(dossie: Dossie, fuso: str = "America/Belem") -> bytes:
    ambiente = _ambiente()
    contexto = _contexto(dossie, fuso)
    grupos = [(anexo, _folhas_do_anexo(anexo)) for anexo in dossie.anexos]

    # O sumário precisa das páginas, e as páginas dependem do sumário: monta-se até estabilizar.
    sumario = [(titulo, "") for titulo, _ in SECOES] + [(anexo.titulo, "") for anexo, _ in grupos]
    anexos = [(anexo.titulo, anexo.nome_arquivo, "") for anexo, _ in grupos]
    corpo = None
    for _ in range(4):
        corpo = _corpo(dossie, ambiente, contexto, sumario, anexos)
        onde = _paginas_das_secoes(corpo)
        inicio, inicios = len(corpo.pages) + 1, []
        for _, folhas in grupos:
            inicios.append(inicio)
            inicio += len(folhas)
        novo_sumario = [(titulo, onde.get(ancora, "")) for titulo, ancora in SECOES]
        novo_sumario += [(anexo.titulo, pagina) for (anexo, _), pagina in zip(grupos, inicios, strict=True)]
        novos_anexos = [(anexo.titulo, anexo.nome_arquivo, pagina) for (anexo, _), pagina in zip(grupos, inicios, strict=True)]
        if novo_sumario == sumario:
            break
        sumario, anexos = novo_sumario, novos_anexos
    else:
        raise ErroDeEntregavel("O sumário do dossiê não estabilizou; tente gerar de novo.")
    assert corpo is not None

    escritor = PdfWriter()
    carimbos = []
    for pagina in PdfReader(io.BytesIO(corpo.write_pdf())).pages:
        escritor.add_page(pagina)
        carimbos.append({"topo": "", "deitada": False})
    for _, folhas in grupos:
        for folha in folhas:
            escritor.add_blank_page(width=folha.largura, height=folha.altura).merge_transformed_page(folha.original, folha.encaixe)
            carimbos.append({"topo": folha.topo, "deitada": folha.deitada})

    carimbo = _para_pdf(ambiente.get_template("carimbo.html").render(paginas=carimbos, minuta=dossie.minuta))
    sobre = PdfReader(io.BytesIO(carimbo.write_pdf())).pages
    if len(sobre) != len(escritor.pages):
        raise ErroDeEntregavel("A paginação do dossiê não fechou com o número de folhas.")
    for pagina, marca in zip(escritor.pages, sobre, strict=True):
        pagina.merge_page(marca)
    escritor.add_metadata(
        {
            "/Title": f"{dossie.titulo} — {dossie.contrato_rotulo}",
            "/Author": IDENTIDADE,
            "/Subject": dossie.caso.cliente.razao_social,
        }
    )
    saida = io.BytesIO()
    escritor.write(saida)
    return saida.getvalue()


def gerar_resumo(dossie: Dossie, fuso: str = "America/Belem") -> bytes:
    """Uma página, para o dono da empresa: quanto, até quando e a chance estimada pelo analista."""
    html = _ambiente().get_template("resumo.html").render(
        **_contexto(dossie, fuso), resumo=markdown_para_html(dossie.textos[TipoTexto.RESUMO])
    )
    documento = _para_pdf(html)
    if len(documento.pages) != 1:
        raise ErroDeEntregavel("O resumo para a diretoria não coube em uma página: encurte o texto do resumo.")
    return documento.write_pdf(pdf_identifier=None)


def contar_paginas(pdf: bytes) -> int:
    return len(PdfReader(io.BytesIO(pdf)).pages)
