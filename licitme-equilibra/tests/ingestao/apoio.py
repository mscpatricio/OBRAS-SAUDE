"""Peças de apoio aos testes da ingestão."""

from __future__ import annotations

import io
import json

from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from app.ingestao.classificador import Classificacao


def pdf_de_texto(*paginas: str) -> bytes:
    """PDF com camada de texto, uma string (com quebras de linha) por página."""
    saida = io.BytesIO()
    c = canvas.Canvas(saida, pagesize=A4, invariant=1)
    for texto in paginas:
        y = 800
        for linha in texto.splitlines():
            c.drawString(60, y, linha)
            y -= 16
        c.showPage()
    c.save()
    return saida.getvalue()


def imagem_com_texto(*linhas: str, formato: str = "PNG") -> bytes:
    imagem = Image.new("RGB", (1400, 120 + 70 * len(linhas)), "white")
    desenho = ImageDraw.Draw(imagem)
    fonte = ImageFont.load_default(size=40)
    for n, linha in enumerate(linhas):
        desenho.text((60, 60 + 70 * n), linha, fill="black", font=fonte)
    saida = io.BytesIO()
    imagem.save(saida, format=formato)
    return saida.getvalue()


class IARoteirizada:
    """Cliente de IA que devolve, em ordem, as respostas combinadas e guarda o que recebeu.

    Uma resposta pode ser texto (devolvido como está), dict (vira JSON) ou exceção (levantada)."""

    simulado = True

    def __init__(self, classificacao=None, extracoes=()):
        self._classificacao = classificacao
        self._extracoes = list(extracoes)
        self.chamadas: list[dict] = []

    def gerar_json(self, *, formato, **kw) -> str:
        self.chamadas.append({"formato": formato, **kw})
        resposta = self._classificacao if formato is Classificacao else self._extracoes.pop(0)
        if isinstance(resposta, Exception):
            raise resposta
        return resposta if isinstance(resposta, str) else json.dumps(resposta, ensure_ascii=False)

    @property
    def extracoes_pedidas(self) -> list[dict]:
        return [c for c in self.chamadas if c["formato"] is not Classificacao]


def campo(valor, pagina=1, trecho=None, confianca=0.95) -> dict:
    return {"valor": valor, "pagina": pagina if valor is not None else None, "trecho_origem": trecho, "confianca": confianca}


AUSENTE = {"valor": None, "pagina": None, "trecho_origem": None, "confianca": 0.0}


def nota_fiscal(**campos) -> dict:
    """Extração de nota fiscal com os campos dados; o resto vai como ausente."""
    nomes = ["numero", "data_emissao", "competencia", "tomador", "descricao_servicos", "valor_bruto", "valor_iss", "valor_liquido"]
    return {nome: campos.get(nome, AUSENTE) for nome in nomes}


TEXTO_NOTA = "NOTA FISCAL DE SERVICOS No 000777\nEmissao: 05/12/2026\nValor bruto: R$ 42.715,00\nCPF do responsavel: 529.982.247-25"
