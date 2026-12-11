"""Leitura dos documentos: camada de texto do PDF e OCR quando ela não existe."""

import io

import pytest
from PIL import Image

from app.ingestao import ocr
from tests.conftest import FIXTURES
from tests.ingestao.apoio import imagem_com_texto, pdf_de_texto

precisa_de_tesseract = pytest.mark.skipif(not ocr.ocr_disponivel(), reason="Tesseract não instalado")


def test_formato_e_decidido_pelo_conteudo_e_nao_pelo_nome():
    assert ocr.identificar_formato(pdf_de_texto("x")) == "pdf"
    assert ocr.identificar_formato(imagem_com_texto("x")) == "png"
    assert ocr.identificar_formato(imagem_com_texto("x", formato="JPEG")) == "jpeg"
    assert ocr.identificar_formato(b"PK\x03\x04 planilha.xlsx") is None
    assert ocr.identificar_formato(b"MZ executavel renomeado para .pdf") is None
    assert ocr.identificar_formato(b"") is None


def test_pdf_com_camada_de_texto_e_lido_sem_ocr(monkeypatch):
    monkeypatch.setattr(ocr, "_ocr", lambda imagem: pytest.fail("não deveria chamar o OCR"))
    leitura = ocr.ler(pdf_de_texto("Contrato numero 012/2026\nValor mensal de R$ 42.715,00", "Clausula setima - reajuste"), "pdf")
    assert leitura.usou_ocr is False
    assert len(leitura.paginas) == 2
    assert "42.715,00" in leitura.paginas[0] and "reajuste" in leitura.paginas[1]


def test_pagina_sem_texto_vai_para_o_ocr(monkeypatch):
    monkeypatch.setattr(ocr, "_ocr", lambda imagem: " texto lido pelo OCR \n")
    leitura = ocr.ler(pdf_de_texto("Pagina com texto suficiente para dispensar o OCR", ""), "pdf")
    assert leitura.usou_ocr is True
    assert leitura.paginas[0].startswith("Pagina com texto") and leitura.paginas[1] == "texto lido pelo OCR"


def test_sem_tesseract_o_documento_digitalizado_falha_com_mensagem_clara(monkeypatch):
    monkeypatch.setattr(ocr, "ocr_disponivel", lambda: False)
    with pytest.raises(ocr.OcrIndisponivel, match="Tesseract não está instalado"):
        ocr.ler(imagem_com_texto("NOTA FISCAL"), "png")


def test_arquivo_corrompido_vira_erro_de_leitura():
    with pytest.raises(ocr.ErroDeLeitura, match="corrompido"):
        ocr.ler(b"%PDF-1.4 isto nao e um pdf de verdade", "pdf")
    with pytest.raises(ocr.ErroDeLeitura, match="corrompida"):
        ocr.ler(b"\x89PNG\r\n\x1a\n lixo", "png")


def test_pdf_com_paginas_demais_e_recusado(monkeypatch):
    monkeypatch.setattr(ocr, "MAXIMO_DE_PAGINAS", 1)
    with pytest.raises(ocr.ErroDeLeitura, match="mais de 1 páginas"):
        ocr.ler(pdf_de_texto("um", "dois"), "pdf")


@precisa_de_tesseract
def test_ocr_de_verdade_le_uma_imagem():
    leitura = ocr.ler(imagem_com_texto("NOTA FISCAL DE SERVICOS", "Valor bruto 42.715,00"), "png")
    assert leitura.usou_ocr is True
    assert "NOTA FISCAL" in leitura.paginas[0].upper() and "42.715,00" in leitura.paginas[0]


@precisa_de_tesseract
def test_ocr_de_verdade_le_a_nota_fiscal_digitalizada_de_exemplo():
    leitura = ocr.ler((FIXTURES / "nota_fiscal_digitalizada.pdf").read_bytes(), "pdf")
    assert leitura.usou_ocr is True and len(leitura.paginas) == 1
    texto = leitura.paginas[0]
    assert "000458" in texto and "42.715,00" in texto and "Amapá Serviços Gerais" in texto


def _tamanho(png: bytes) -> tuple[int, int]:
    assert png.startswith(b"\x89PNG")
    return Image.open(io.BytesIO(png)).size


def test_imagem_da_pagina_para_o_lado_a_lado():
    pdf = pdf_de_texto("Valor mensal de R$ 42.715,00", "Segunda pagina")
    simples = ocr.imagem_da_pagina(pdf, "pdf", 1)
    largura, altura = _tamanho(simples)
    assert 800 < largura < altura  # A4 em pé, em resolução de tela
    com_destaque = ocr.imagem_da_pagina(pdf, "pdf", 1, "Valor mensal de R$ 42.715,00")
    assert com_destaque != simples  # o trecho foi marcado
    assert ocr.imagem_da_pagina(pdf, "pdf", 1, "trecho que nao existe na pagina") == simples
    with pytest.raises(ocr.ErroDeLeitura, match="Página inexistente"):
        ocr.imagem_da_pagina(pdf, "pdf", 3)


def test_imagem_enviada_tem_uma_pagina_so():
    png = imagem_com_texto("NOTA FISCAL")
    assert _tamanho(ocr.imagem_da_pagina(png, "png", 1)) == (1400, 190)
    with pytest.raises(ocr.ErroDeLeitura):
        ocr.imagem_da_pagina(png, "png", 2)


def test_destaque_tenta_o_comeco_do_trecho_quando_ele_quebra_de_linha():
    longo = "uma duas tres quatro cinco seis sete oito nove dez"
    assert ocr._candidatos_de_destaque(longo) == [longo, "uma duas tres quatro cinco seis sete oito", "uma duas tres quatro cinco", "uma duas tres"]
    assert ocr._candidatos_de_destaque(None) == []
