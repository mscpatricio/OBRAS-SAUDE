"""Leitura dos documentos: texto por página, com OCR quando não há camada de texto.

- PDF: `pdfplumber` lê a camada de texto; a página que vier (quase) vazia é tratada como
  digitalizada e passa pelo Tesseract (`pytesseract`, idioma português).
- Imagem (PNG/JPEG): sempre OCR.

Também gera a imagem de cada página para a tela de validação lado a lado.
"""

from __future__ import annotations

import io
import shutil
from dataclasses import dataclass

import pdfplumber
from PIL import Image, UnidentifiedImageError

FORMATOS = {"pdf": "application/pdf", "png": "image/png", "jpeg": "image/jpeg"}
EXTENSOES = {"pdf": "pdf", "png": "png", "jpeg": "jpg"}

# Página com menos caracteres do que isto na camada de texto é tratada como digitalizada
MINIMO_DE_TEXTO = 20
RESOLUCAO_OCR = 200  # pontos por polegada ao rasterizar a página para o Tesseract
RESOLUCAO_TELA = 110
IDIOMA_OCR = "por"
MAXIMO_DE_PAGINAS = 300


class ErroDeLeitura(Exception):
    """O arquivo não pôde ser lido; a mensagem pode ser mostrada ao analista."""


class OcrIndisponivel(ErroDeLeitura):
    pass


@dataclass(frozen=True)
class Leitura:
    paginas: list[str]  # texto de cada página, na ordem
    usou_ocr: bool


def identificar_formato(conteudo: bytes) -> str | None:
    """Formato pelo conteúdo (assinatura do arquivo), nunca pelo nome ou pelo navegador."""
    if conteudo.startswith(b"%PDF-"):
        return "pdf"
    if conteudo.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if conteudo.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    return None


def ocr_disponivel() -> bool:
    return shutil.which("tesseract") is not None


def _ocr(imagem: Image.Image) -> str:
    if not ocr_disponivel():
        raise OcrIndisponivel(
            "O documento é digitalizado (sem camada de texto) e o Tesseract não está instalado no servidor."
        )
    import pytesseract

    try:
        return pytesseract.image_to_string(imagem, lang=IDIOMA_OCR)
    except pytesseract.TesseractError as erro:
        raise OcrIndisponivel(f"O OCR falhou: {str(erro)[:200]}") from erro


def _abrir_imagem(conteudo: bytes) -> Image.Image:
    try:
        imagem = Image.open(io.BytesIO(conteudo))
        imagem.load()
    except (UnidentifiedImageError, OSError) as erro:
        raise ErroDeLeitura("A imagem está corrompida ou em formato não suportado.") from erro
    return imagem.convert("RGB")


def _abrir_pdf(conteudo: bytes) -> pdfplumber.PDF:
    try:
        return pdfplumber.open(io.BytesIO(conteudo))
    except Exception as erro:  # o pdfminer levanta tipos variados para arquivo corrompido ou com senha
        raise ErroDeLeitura("O PDF está corrompido ou protegido por senha.") from erro


def ler(conteudo: bytes, formato: str) -> Leitura:
    """Texto de cada página. Levanta `ErroDeLeitura` se o arquivo não puder ser lido."""
    if formato != "pdf":
        return Leitura([_ocr(_abrir_imagem(conteudo)).strip()], usou_ocr=True)
    paginas: list[str] = []
    usou_ocr = False
    with _abrir_pdf(conteudo) as pdf:
        if len(pdf.pages) > MAXIMO_DE_PAGINAS:
            raise ErroDeLeitura(f"O PDF tem mais de {MAXIMO_DE_PAGINAS} páginas; divida o arquivo.")
        for pagina in pdf.pages:
            try:
                texto = (pagina.extract_text() or "").strip()
                if len(texto) < MINIMO_DE_TEXTO:
                    texto = _ocr(pagina.to_image(resolution=RESOLUCAO_OCR).original).strip()
                    usou_ocr = True
            except ErroDeLeitura:
                raise
            except Exception as erro:
                raise ErroDeLeitura(f"A página {pagina.page_number} do PDF não pôde ser lida.") from erro
            paginas.append(texto)
    if not paginas:
        raise ErroDeLeitura("O PDF não tem páginas.")
    return Leitura(paginas, usou_ocr)


def _png(imagem: Image.Image) -> bytes:
    saida = io.BytesIO()
    imagem.save(saida, format="PNG")
    return saida.getvalue()


def imagem_da_pagina(conteudo: bytes, formato: str, numero: int, destaque: str | None = None) -> bytes:
    """PNG da página `numero` (a partir de 1). Se `destaque` for um trecho presente na camada
    de texto da página, ele sai marcado — é o "lado a lado" da validação."""
    if formato != "pdf":
        if numero != 1:
            raise ErroDeLeitura("Página inexistente.")
        return _png(_abrir_imagem(conteudo))
    with _abrir_pdf(conteudo) as pdf:
        if not 1 <= numero <= len(pdf.pages):
            raise ErroDeLeitura("Página inexistente.")
        pagina = pdf.pages[numero - 1]
        imagem = pagina.to_image(resolution=RESOLUCAO_TELA)
        for trecho in _candidatos_de_destaque(destaque):
            try:
                achados = pagina.search(trecho, regex=False, case=False)
            except Exception:  # destaque é um extra: nunca impede a exibição da página
                achados = []
            if achados:
                imagem.draw_rects(
                    [(a["x0"] - 2, a["top"] - 2, a["x1"] + 2, a["bottom"] + 2) for a in achados],
                    fill=(250, 204, 21, 70),
                    stroke=(202, 138, 4),
                    stroke_width=2,
                )
                break
        return _png(imagem.annotated)


def _candidatos_de_destaque(trecho: str | None) -> list[str]:
    """O trecho inteiro e, se ele não couber numa linha do PDF, o começo dele."""
    if not trecho:
        return []
    trecho = " ".join(trecho.split())
    candidatos = [trecho]
    palavras = trecho.split()
    for n in (8, 5, 3):
        if len(palavras) > n:
            candidatos.append(" ".join(palavras[:n]))
    return candidatos
