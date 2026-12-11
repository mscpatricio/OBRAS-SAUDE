"""Gera docs/MANUAL.pdf a partir de docs/MANUAL.md.

    .venv/bin/python docs/manual/gerar_pdf.py        (ou: make manual)

Usa as bibliotecas que o sistema já tem (markdown-it-py e WeasyPrint). O texto é o do
MANUAL.md, sem alteração: o script só monta a capa, o sumário com números de página e a
diagramação. Se um link do sumário não achar o título correspondente, o script para.
"""

from __future__ import annotations

import re
import sys
from datetime import date
from html import escape
from pathlib import Path
from urllib.parse import unquote

from markdown_it import MarkdownIt
from weasyprint import HTML

DOCS = Path(__file__).resolve().parent.parent
ORIGEM = DOCS / "MANUAL.md"
DESTINO = DOCS / "MANUAL.pdf"

MESES = "janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro".split()

CSS = """
@page {
  size: A4; margin: 20mm 17mm 20mm 17mm;
  @bottom-left { content: "EQUILIBRA·IA — Manual de uso"; font: 8pt "DejaVu Sans", sans-serif; color: #64748b; }
  @bottom-right { content: counter(page); font: 8pt "DejaVu Sans", sans-serif; color: #64748b; }
}
@page capa { margin: 0; @bottom-left { content: none; } @bottom-right { content: none; } }
html { font: 10pt/1.5 "DejaVu Sans", sans-serif; color: #0f172a; }
.capa { page: capa; height: 297mm; box-sizing: border-box; padding: 95mm 25mm 0 25mm; background: #0f766e; color: #fff; break-after: page; }
.capa .marca { font-size: 34pt; font-weight: 700; letter-spacing: 0.5pt; }
.capa .titulo { margin-top: 6mm; font-size: 20pt; }
.capa .sub { margin-top: 10mm; font-size: 11.5pt; line-height: 1.6; max-width: 120mm; color: #ccfbf1; }
.capa .rodape { position: absolute; bottom: 22mm; left: 25mm; right: 25mm; font-size: 9.5pt; line-height: 1.6; color: #ccfbf1; }
h1 { font-size: 19pt; color: #0f766e; margin: 0 0 6mm; padding-bottom: 2.5mm; border-bottom: 1.2pt solid #0f766e; break-before: page; break-after: avoid; }
h2 { font-size: 13.5pt; margin: 9mm 0 2.5mm; color: #0f172a; break-after: avoid; }
h3 { font-size: 11pt; margin: 6mm 0 2mm; color: #115e59; break-after: avoid; }
p { margin: 0 0 2.6mm; orphans: 2; widows: 2; }
ul, ol { margin: 0 0 2.6mm; padding-left: 6mm; }
li { margin-bottom: 1mm; }
li > p { margin-bottom: 1mm; }
a { color: #0f766e; text-decoration: none; }
strong { color: #0f172a; }
code { font: 8.6pt "DejaVu Sans Mono", monospace; background: #f1f5f9; padding: 0.2mm 1mm; border-radius: 1mm; }
hr { display: none; }
blockquote { margin: 3mm 0 4mm; padding: 2.5mm 4mm; background: #fffbeb; border-left: 1.2mm solid #f59e0b; break-inside: avoid; }
blockquote p:last-child { margin-bottom: 0; }
table { width: 100%; border-collapse: collapse; margin: 2mm 0 4.5mm; font-size: 8.6pt; line-height: 1.38; }
thead { display: table-header-group; }
th { background: #f1f5f9; text-align: left; font-weight: 700; }
th, td { border: 0.5pt solid #cbd5e1; padding: 1.4mm 1.8mm; vertical-align: top; }
tr { break-inside: avoid; }
figure { margin: 3mm 0 5mm; break-inside: avoid; text-align: center; }
figure img { max-width: 100%; max-height: 150mm; border: 0.5pt solid #cbd5e1; border-radius: 1.2mm; }
figcaption { margin-top: 1.2mm; font-size: 8pt; color: #64748b; }
.sumario { break-after: page; }
.sumario h2 { font-size: 19pt; color: #0f766e; margin-top: 9mm; padding-bottom: 2.5mm; border-bottom: 1.2pt solid #0f766e; }
.sumario p { margin: 5mm 0 1.5mm; }
.sumario ol { list-style: none; padding-left: 0; margin: 0; }
.sumario li { margin: 0; }
.sumario li a { display: block; color: #0f172a; }
.sumario li a::after { content: leader(dotted) target-counter(attr(href), page); color: #64748b; }
.intro h2 { margin-top: 0; }
p.passo { margin-top: 4mm; break-after: avoid; }
"""


def ancora(titulo: str) -> str:
    """A mesma regra do GitHub: minúsculas, sem pontuação, espaços viram hífens."""
    texto = re.sub(r"<[^>]+>", "", titulo).strip().lower()
    return re.sub(r"\s", "-", re.sub(r"[^\w\s-]", "", texto))


def montar_html(markdown: str, hoje: date) -> str:
    linhas = markdown.split("\n")
    assert linhas[0].startswith("# "), "o manual deve começar pelo título"
    corpo = MarkdownIt("commonmark").enable("table").render("\n".join(linhas[1:]))

    ids: set[str] = set()

    def com_id(m: re.Match[str]) -> str:
        nivel, titulo = m.group(1), m.group(2)
        ident = ancora(titulo)
        ids.add(ident)
        return f'<h{nivel} id="{ident}">{titulo}</h{nivel}>'

    corpo = re.sub(r"<h([1-3])>(.*?)</h\1>", com_id, corpo)
    # o markdown-it escreve os acentos dos links em %XX; os ids dos títulos têm os acentos
    corpo = re.sub(r'href="#([^"]+)"', lambda m: f'href="#{unquote(m.group(1))}"', corpo)
    faltando = sorted({h for h in re.findall(r'href="#([^"]+)"', corpo) if h not in ids})
    if faltando:
        sys.exit("Links do sumário sem título correspondente: " + ", ".join(faltando))

    # imagem sozinha no parágrafo vira figura com legenda (o texto alternativo)
    corpo = re.sub(
        r'<p><img src="([^"]+)" alt="([^"]*)" ?/?></p>',
        lambda m: f'<figure><img src="{m.group(1)}" alt="{m.group(2)}"><figcaption>{m.group(2)}</figcaption></figure>',
        corpo,
    )
    # parágrafo curto, todo em negrito no começo e sem ponto final, é subtítulo de um passo:
    # não pode ficar sozinho no pé da página
    def passo(m: re.Match[str]) -> str:
        texto = re.sub(r"<[^>]+>", "", m.group(1))
        e_subtitulo = m.group(1).startswith("<strong>") and len(texto) < 90 and not texto.rstrip().endswith((".", ":", ";"))
        return f'<p class="passo">{m.group(1)}</p>' if e_subtitulo else m.group(0)

    corpo = re.sub(r"<p>((?:(?!</p>).)*)</p>", passo, corpo, flags=re.S)
    # o que vem antes do sumário é a apresentação; o sumário vai até a primeira linha horizontal
    inicio = corpo.index('<h2 id="sumário">')
    fim = corpo.index("<hr", inicio)
    corpo = (
        f'<section class="intro"><h2>Sobre este manual</h2>{corpo[:inicio]}</section>'
        f'<nav class="sumario">{corpo[inicio:fim]}</nav>{corpo[fim:]}'
    )
    capa = (
        '<section class="capa"><div class="marca">EQUILIBRA·IA</div><div class="titulo">Manual de uso</div>'
        '<div class="sub">Passo a passo para a equipe: do primeiro acesso à cobrança do êxito.</div>'
        '<div class="rodape">LICITME ADMTEC — Licitações, contratos e reequilíbrio econômico-financeiro<br>'
        f"Sistema interno, uso restrito à equipe · {escape(MESES[hoje.month - 1])} de {hoje.year}</div></section>"
    )
    return f'<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><title>EQUILIBRA·IA — Manual de uso</title><style>{CSS}</style></head><body>{capa}{corpo}</body></html>'


def main() -> None:
    html = montar_html(ORIGEM.read_text(encoding="utf-8"), date.today())
    # as imagens entram no PDF a 150 pontos por polegada: nítidas na tela e no papel, sem pesar o arquivo
    documento = HTML(string=html, base_url=str(DOCS) + "/").render(optimize_images=True, dpi=150)
    documento.write_pdf(DESTINO)
    print(f"{DESTINO} — {len(documento.pages)} páginas")


if __name__ == "__main__":
    main()
