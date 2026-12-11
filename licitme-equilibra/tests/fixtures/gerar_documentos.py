"""Gera os documentos FICTÍCIOS de exemplo e as respostas fixas da IA simulada.

    python tests/fixtures/gerar_documentos.py

Tudo aqui é inventado: empresa, órgão, sindicatos, pessoas, CPFs e valores. Os números da
planilha repetem o exemplo usado nos testes do motor (tests/motor/apoio.py).

As "respostas da IA" (tests/fixtures/respostas_ia/) são JSON fixo, escrito à mão neste
arquivo — inclusive a confiança de cada campo e alguns erros propositais, para exercitar a
tela de validação. Elas NÃO medem a qualidade de extração de um modelo real.

Precisa de reportlab e Pillow (dependências de desenvolvimento) e, para conferir o
documento digitalizado, do Tesseract. Os arquivos gerados ficam versionados; só rode de
novo se mudar o conteúdo dos documentos.
"""

from __future__ import annotations

import hashlib
import io
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))

from PIL import Image, ImageDraw, ImageFont  # noqa: E402
from reportlab.lib.pagesizes import A4, landscape  # noqa: E402
from reportlab.lib.utils import ImageReader  # noqa: E402
from reportlab.pdfgen import canvas  # noqa: E402

from app.ingestao import ocr  # noqa: E402
from app.ingestao.privacidade import ocultar_cpf  # noqa: E402
from app.ingestao.schemas import SCHEMAS  # noqa: E402
from app.ingestao.texto import trecho_esta_na_pagina  # noqa: E402

PASTA = Path(__file__).parent
RESPOSTAS = PASTA / "respostas_ia"
MARGEM = 56
AVISO = "DOCUMENTO FICTÍCIO — gerado para testes do EQUILIBRA·IA. Sem valor legal."


# ------------------------------------------------------------------ desenho


def pdf(nome: str, paginas: list[list], paisagem: bool = False) -> bytes:
    """Cada página é uma lista de linhas: texto, ("titulo", texto) ou ("colunas", [(x, texto), ...])."""
    tamanho = landscape(A4) if paisagem else A4
    saida = io.BytesIO()
    c = canvas.Canvas(saida, pagesize=tamanho, invariant=1)
    c.setTitle(nome)
    c.setAuthor("EQUILIBRA·IA — documento fictício de teste")
    largura, altura = tamanho
    for numero, linhas in enumerate(paginas, 1):
        y = altura - MARGEM
        for linha in linhas:
            if isinstance(linha, tuple) and linha[0] == "titulo":
                c.setFont("Helvetica-Bold", 12)
                c.drawString(MARGEM, y, linha[1])
                y -= 20
            elif isinstance(linha, tuple) and linha[0] == "colunas":
                c.setFont("Helvetica", 9)
                for x, texto in linha[1]:
                    c.drawString(MARGEM + x, y, texto)
                y -= 15
            elif linha == "":
                y -= 8
            else:
                c.setFont("Helvetica", 10)
                c.drawString(MARGEM, y, linha)
                y -= 14
        c.setFont("Helvetica-Oblique", 7)
        c.drawString(MARGEM, 28, f"{AVISO}  Página {numero} de {len(paginas)}")
        c.showPage()
    c.save()
    return saida.getvalue()


def pdf_digitalizado(nome: str, linhas: list[str]) -> bytes:
    """PDF de uma página só com uma imagem — sem camada de texto, como um documento escaneado."""
    imagem = Image.new("RGB", (1654, 2339), "white")  # A4 a 200 dpi
    desenho = ImageDraw.Draw(imagem)
    fonte = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 34)
    y = 150
    for linha in linhas:
        desenho.text((140, y), linha, fill=(25, 25, 25), font=fonte)
        y += 64 if linha else 34
    imagem = imagem.rotate(0.4, fillcolor="white", resample=Image.BICUBIC)  # leve inclinação de scanner
    saida = io.BytesIO()
    c = canvas.Canvas(saida, pagesize=A4, invariant=1)
    c.setTitle(nome)
    c.drawImage(ImageReader(imagem), 0, 0, width=A4[0], height=A4[1])
    c.showPage()
    c.save()
    return saida.getvalue()


# ------------------------------------------------------------------ conteúdo dos documentos

CONTRATO = [
    [
        ("titulo", "CONTRATO Nº 012/2026-SESA"),
        "CONTRATO DE PRESTAÇÃO DE SERVIÇOS CONTINUADOS QUE ENTRE SI CELEBRAM O ESTADO DO",
        "AMAPÁ, POR INTERMÉDIO DA SECRETARIA DE ESTADO DA SAÚDE, E A EMPRESA AMAPÁ SERVIÇOS",
        "GERAIS LTDA.",
        "",
        "CONTRATANTE: Secretaria de Estado da Saúde do Amapá, inscrita no CNPJ sob o",
        "nº 90.000.001/0001-08, com sede em Macapá-AP.",
        "CONTRATADA: Amapá Serviços Gerais Ltda, inscrita no CNPJ sob o nº 11.222.333/0001-81.",
        "",
        "As partes celebram o presente contrato, decorrente do Pregão Eletrônico nº 045/2025,",
        "regido pela Lei nº 14.133, de 1º de abril de 2021, mediante as cláusulas a seguir.",
        "",
        ("titulo", "CLÁUSULA PRIMEIRA — DO OBJETO"),
        "1.1. Prestação de serviços continuados de limpeza e conservação predial, com dedicação",
        "exclusiva de mão de obra, nas unidades da Secretaria de Estado da Saúde em Macapá.",
        "1.2. O serviço será executado por 10 (dez) serventes de limpeza, em regime de 44 horas",
        "semanais, conforme a planilha de custos e formação de preços da proposta.",
        "",
        ("titulo", "CLÁUSULA SEGUNDA — DO VALOR"),
        "2.1. Valor mensal: R$ 42.715,00 (quarenta e dois mil, setecentos e quinze reais).",
        "2.2. Valor global: R$ 512.580,00 (quinhentos e doze mil, quinhentos e oitenta reais).",
        "2.3. A proposta da contratada foi apresentada em 18 de novembro de 2025.",
        "2.4. O orçamento estimado da contratação tem data-base de 10 de novembro de 2025.",
    ],
    [
        ("titulo", "CLÁUSULA TERCEIRA — DA VIGÊNCIA E DA PRORROGAÇÃO"),
        "3.1. O prazo de vigência é de 12 (doze) meses, de 1º de março de 2026 a 28 de fevereiro",
        "de 2027.",
        "Parágrafo único. O contrato poderá ser prorrogado sucessivamente, respeitada a vigência",
        "máxima decenal, na forma dos arts. 106 e 107 da Lei nº 14.133/2021.",
        "",
        ("titulo", "CLÁUSULA NONA — DO REAJUSTE"),
        "9.1. Os insumos e materiais serão reajustados pelo IPCA, do IBGE, após o interregno",
        "mínimo de 12 (doze) meses, contado da data do orçamento estimado.",
        "",
        ("titulo", "CLÁUSULA DÉCIMA — DA REPACTUAÇÃO"),
        "10.1. Os custos de mão de obra serão repactuados para manter o equilíbrio",
        "econômico-financeiro, observado o interregno mínimo de 1 (um) ano, contado da data-base",
        "do acordo, convenção ou dissídio coletivo a que a proposta esteja vinculada.",
        "10.2. A repactuação deve ser solicitada durante a vigência do contrato e antes da",
        "prorrogação, sob pena de preclusão.",
        "",
        ("titulo", "CLÁUSULA DÉCIMA QUINTA — DO FORO"),
        "15.1. Fica eleito o foro da Comarca de Macapá-AP.",
        "",
        "Macapá-AP, 20 de fevereiro de 2026.",
    ],
]

# (código, grupo, descrição, percentual ou None, valor)
RUBRICAS = [
    ("1.A", "1", "Salário-base", None, "1.600,00"),
    ("2.1.A", "2.1", "13º salário", "8,33%", "133,28"),
    ("2.1.B", "2.1", "Férias e adicional de férias", "11,11%", "177,76"),
    ("2.2.A", "2.2", "GPS, FGTS e outras contribuições", "36,80%", "703,26"),
    ("2.3.A", "2.3", "Vale-alimentação", None, "400,00"),
    ("2.3.B", "2.3", "Vale-transporte (custo 220,00 menos 6% do salário)", "-6,00%", "124,00"),
    ("3.A", "3", "Provisão para rescisão", "4,00%", "64,00"),
    ("4.1.A", "4.1", "Substituto nas ausências legais", "3,00%", "96,07"),
    ("5.A", "5", "Uniformes e materiais", None, "80,00"),
    ("6.A", "6", "Custos indiretos", "5,00%", "168,92"),
    ("6.B", "6", "Lucro", "10,00%", "354,73"),
]
TRIBUTOS = [("ISS", "5,00%", "213,58"), ("PIS", "0,65%", "27,76"), ("COFINS", "3,00%", "128,15")]


def _linha_planilha(codigo: str, descricao: str, percentual: str | None, valor: str) -> tuple:
    return ("colunas", [(0, codigo), (50, descricao), (330, percentual or ""), (410, valor)])


PLANILHA = [
    [
        ("titulo", "PLANILHA DE CUSTOS E FORMAÇÃO DE PREÇOS"),
        "Pregão Eletrônico nº 045/2025 — Proponente: Amapá Serviços Gerais Ltda",
        "Modelo do Anexo VII-D da IN SEGES/MP nº 5/2017. Valores mensais por empregado.",
        "",
        "Posto: Servente de limpeza",
        "Quantidade de empregados: 10",
        "Data-base da categoria considerada na proposta: 1º de janeiro de 2025",
        "",
        ("colunas", [(0, "Item"), (50, "Rubrica"), (330, "Percentual"), (410, "Valor (R$)")]),
        *[_linha_planilha(cod, desc, perc, valor) for cod, _g, desc, perc, valor in RUBRICAS],
        "",
        ("colunas", [(50, "Subtotal antes dos tributos"), (410, "3.902,02")]),
        *[_linha_planilha("6.C", f"Tributo {nome}", aliq, valor) for nome, aliq, valor in TRIBUTOS],
        "",
        "Valor mensal por empregado: R$ 4.271,50",
        "Valor mensal do posto (10 empregados): R$ 42.715,00",
        "",
        "VALOR MENSAL TOTAL DA PROPOSTA: R$ 42.715,00",
        "VALOR GLOBAL (12 meses): R$ 512.580,00",
    ]
]

CCT = [
    [
        ("titulo", "CONVENÇÃO COLETIVA DE TRABALHO 2027/2027"),
        "NÚMERO DE REGISTRO NO MTE: AP000123/2026",
        "DATA DE REGISTRO NO MTE: 14/12/2026",
        "",
        "SINDICATO DOS TRABALHADORES EM ASSEIO E CONSERVAÇÃO DO ESTADO DO AMAPÁ (fictício),",
        "CNPJ nº 90.000.010/0001-12, neste ato representado por seu presidente;",
        "E",
        "SINDICATO DAS EMPRESAS DE ASSEIO E CONSERVAÇÃO DO ESTADO DO AMAPÁ (fictício),",
        "CNPJ nº 90.000.011/0001-67, neste ato representado por seu presidente;",
        "celebram a presente CONVENÇÃO COLETIVA DE TRABALHO, nas condições seguintes.",
        "",
        ("titulo", "CLÁUSULA PRIMEIRA — VIGÊNCIA E DATA-BASE"),
        "As partes fixam a vigência da presente convenção no período de 1º de janeiro de 2027 a",
        "31 de dezembro de 2027 e a data-base da categoria em 1º de janeiro.",
        "",
        ("titulo", "CLÁUSULA TERCEIRA — PISOS SALARIAIS"),
        "A partir de 1º de janeiro de 2027, os pisos salariais da categoria passam a ser:",
        ("colunas", [(20, "Servente de limpeza"), (260, "R$ 1.720,00")]),
        ("colunas", [(20, "Auxiliar de serviços gerais"), (260, "R$ 1.720,00")]),
        ("colunas", [(20, "Encarregado de limpeza"), (260, "R$ 2.236,00")]),
    ],
    [
        ("titulo", "CLÁUSULA OITAVA — ADICIONAL DE INSALUBRIDADE"),
        "Os empregados que fazem a limpeza de banheiros de uso coletivo de grande circulação",
        "receberão adicional de insalubridade de 40% (quarenta por cento) do salário mínimo.",
        "",
        ("titulo", "CLÁUSULA NONA — ADICIONAL NOTURNO"),
        "O trabalho noturno será remunerado com adicional de 20% (vinte por cento) sobre a hora diurna.",
        "",
        ("titulo", "CLÁUSULA DÉCIMA SEGUNDA — VALE-ALIMENTAÇÃO"),
        "As empresas fornecerão vale-alimentação no valor de R$ 22,00 (vinte e dois reais) por dia",
        "efetivamente trabalhado, sem natureza salarial.",
        "",
        ("titulo", "CLÁUSULA DÉCIMA QUARTA — PLANO DE SAÚDE"),
        "As empresas custearão plano de saúde ambulatorial aos empregados, limitado a",
        "R$ 95,00 (noventa e cinco reais) mensais por empregado. O valor de R$ 60,00 previsto na",
        "convenção anterior fica revogado.",
        "",
        ("titulo", "CLÁUSULA DÉCIMA QUINTA — BENEFÍCIO SOCIAL FAMILIAR"),
        "As empresas recolherão R$ 28,00 (vinte e oito reais) mensais por empregado.",
        "",
        ("titulo", "CLÁUSULA DÉCIMA SEXTA — SEGURO DE VIDA"),
        "As empresas contratarão seguro de vida em grupo ao custo de R$ 12,50 mensais por empregado.",
    ],
    [
        ("titulo", "CLÁUSULA VIGÉSIMA — JORNADA DE TRABALHO"),
        "A jornada normal de trabalho é de 44 (quarenta e quatro) horas semanais, admitida a",
        "compensação dentro da mesma semana.",
        "",
        ("titulo", "CLÁUSULA VIGÉSIMA PRIMEIRA — ESCALA 12X36"),
        "Fica autorizada a jornada de 12 horas de trabalho por 36 horas de descanso, mediante",
        "acordo individual escrito.",
        "",
        "Macapá-AP, 10 de dezembro de 2026.",
    ],
]

# (matrícula, nome, CPF, função, salário, adicionais, horas extras, jornada, escala, posto)
EMPREGADOS = [
    ("0101", "Ana Beatriz Monteiro Lima", "012.345.678-90", "Servente de limpeza", "1.600,00", "0,00", "0,00", "44", "6x1", "Hospital de Emergências"),
    ("0102", "Carlos Eduardo Pantoja", "123.456.789-09", "Servente de limpeza", "1.600,00", "607,20", "0,00", "44", "6x1", "Hospital de Emergências"),
    ("0103", "Deusa Maria dos Santos", "234.567.890-92", "Servente de limpeza", "1.600,00", "0,00", "130,00", "44", "6x1", "Maternidade Mãe Luzia"),
    ("0104", "Edmilson Farias Cordeiro", "345.678.901-75", "Servente de limpeza", "1.600,00", "0,00", "0,00", "44", "5x2", "Sede adm. SESA"),
    ("0105", "Francisca Tavares Nunes", "456.789.012-49", "Servente de limpeza", "1.600,00", "607,20", "0,00", "44", "6x1", "Maternidade Mãe Luzia"),
]
_COLUNAS_FOLHA = (0, 40, 190, 280, 390, 445, 500, 550, 585, 625)

FOLHA = [
    [
        ("titulo", "FOLHA DE PAGAMENTO — AMAPÁ SERVIÇOS GERAIS LTDA"),
        "CNPJ 11.222.333/0001-81 — Contrato nº 012/2026-SESA",
        "Competência: 11/2026",
        "",
        ("colunas", list(zip(_COLUNAS_FOLHA, ("Matr.", "Nome", "CPF", "Função", "Salário", "Adic.", "H. extras", "Jorn.", "Escala", "Posto")))),
        *[("colunas", list(zip(_COLUNAS_FOLHA, e))) for e in EMPREGADOS],
        "",
        "Adic. = adicional de insalubridade. Jorn. = jornada semanal, em horas.",
        "Total de empregados nesta folha: 5",
    ]
]

NOTA_FISCAL = [
    "PREFEITURA MUNICIPAL DE MACAPÁ",
    "NOTA FISCAL DE SERVIÇOS ELETRÔNICA",
    "",
    "Número da nota: 000458",
    "Data de emissão: 02/12/2026",
    "Competência: 11/2026",
    "",
    "Prestador: Amapá Serviços Gerais Ltda",
    "CNPJ do prestador: 11.222.333/0001-81",
    "",
    "Tomador: Secretaria de Estado da Saúde do Amapá",
    "",
    "Discriminação dos serviços:",
    "Limpeza e conservação predial, contrato 012/2026",
    "",
    "Valor bruto: R$ 42.715,00",
    "ISS retido: R$ 2.135,75",
    "Valor líquido: R$ 40.579,25",
    "",
    "DOCUMENTO FICTÍCIO DE TESTE, SEM VALOR FISCAL",
]


# ------------------------------------------------------------------ respostas fixas da "IA"


class Trechos:
    """Monta os campos da resposta copiando o trecho do texto realmente lido do PDF."""

    def __init__(self, paginas: list[str]):
        self.paginas = paginas

    def linha(self, pagina: int, contendo: str) -> str:
        for linha in self.paginas[pagina - 1].splitlines():
            if contendo in linha:
                return linha.strip()[:200]
        raise SystemExit(f"Trecho {contendo!r} não está na página {pagina}:\n{self.paginas[pagina - 1]}")

    def campo(self, valor: str | None, pagina: int | None = None, contendo: str | None = None, confianca: float = 0.97, trecho: str | None = None):
        if valor is None:
            return {"valor": None, "pagina": None, "trecho_origem": None, "confianca": 0.0}
        return {
            "valor": valor,
            "pagina": pagina,
            "trecho_origem": trecho if trecho is not None else self.linha(pagina, contendo),
            "confianca": confianca,
        }


def _ponto(numero_br: str) -> str:
    return numero_br.replace("%", "").replace(".", "").replace(",", ".")


def resposta_contrato(t: Trechos) -> dict:
    return {
        "numero": t.campo("012/2026-SESA", 1, "CONTRATO Nº", 0.99),
        "orgao": t.campo("Secretaria de Estado da Saúde do Amapá", 1, "CONTRATANTE:", 0.98),
        "objeto": t.campo(
            "Prestação de serviços continuados de limpeza e conservação predial, com dedicação exclusiva de mão de obra",
            1, "1.1.", 0.95,
        ),
        "valor_mensal": t.campo("42715.00", 1, "Valor mensal", 0.99),
        "valor_global": t.campo("512580.00", 1, "Valor global", 0.99),
        "inicio_vigencia": t.campo("2026-03-01", 2, "3.1.", 0.96),
        "fim_vigencia": t.campo("2027-02-28", 2, "3.1.", 0.9),
        # Há duas datas próximas no contrato (proposta e orçamento): confiança baixa de propósito
        "data_orcamento_estimado": t.campo("2025-11-10", 1, "2.4.", 0.62),
        "reajuste_indice": t.campo("IPCA", 2, "9.1.", 0.98),
        "reajuste_periodicidade_meses": t.campo("12", 2, "mínimo de 12", 0.93),
        "clausula_repactuacao": t.campo("Cláusula Décima — Da Repactuação", 2, "CLÁUSULA DÉCIMA — DA REPACTUAÇÃO", 0.97),
        "matriz_riscos": t.campo(None),  # o contrato não tem matriz de riscos
        "clausula_prorrogacao": t.campo("Cláusula Terceira, parágrafo único", 2, "Parágrafo único", 0.8),
    }


def resposta_planilha(t: Trechos) -> dict:
    rubricas = []
    for codigo, grupo, descricao, percentual, valor in RUBRICAS:
        # No vale-transporte a "IA" hesita no sinal do percentual: vai para a validação
        confianca_do_percentual = 0.7 if codigo == "2.3.B" else 0.96
        rubricas.append(
            {
                "grupo": grupo,
                "descricao": descricao,
                "percentual": t.campo(_ponto(percentual), 1, descricao, confianca_do_percentual) if percentual else None,
                "valor": t.campo(_ponto(valor), 1, descricao, 0.97),
            }
        )
    tributos = [
        {"nome": nome, "aliquota": t.campo(_ponto(aliq), 1, f"Tributo {nome}", 0.97), "valor": t.campo(_ponto(valor), 1, f"Tributo {nome}", 0.97)}
        for nome, aliq, valor in TRIBUTOS
    ]
    return {
        "postos": [
            {
                "funcao": "Servente de limpeza",
                "quantidade": t.campo("10", 1, "Quantidade de empregados", 0.99),
                "rubricas": rubricas,
                "tributos": tributos,
                "valor_por_empregado": t.campo("4271.50", 1, "Valor mensal por empregado", 0.99),
                "valor_mensal_do_posto": t.campo("42715.00", 1, "Valor mensal do posto", 0.99),
            }
        ],
        "valor_mensal_total": t.campo("42715.00", 1, "VALOR MENSAL TOTAL", 0.99),
    }


def resposta_cct(t: Trechos) -> dict:
    return {
        "sindicato_laboral": t.campo("Sindicato dos Trabalhadores em Asseio e Conservação do Estado do Amapá", 1, "SINDICATO DOS TRABALHADORES", 0.97),
        "sindicato_patronal": t.campo("Sindicato das Empresas de Asseio e Conservação do Estado do Amapá", 1, "SINDICATO DAS EMPRESAS", 0.97),
        "registro_mediador": t.campo("AP000123/2026", 1, "NÚMERO DE REGISTRO", 0.99),
        "data_base": t.campo("2027-01-01", 1, "data-base da categoria", 0.9),
        "inicio_vigencia": t.campo("2027-01-01", 1, "As partes fixam a vigência", 0.95),
        "fim_vigencia": t.campo("2027-12-31", 1, "31 de dezembro de 2027", 0.95),
        "pisos": [
            {"funcao": "Servente de limpeza", "piso": t.campo("1720.00", 1, "Servente de limpeza", 0.98)},
            {"funcao": "Auxiliar de serviços gerais", "piso": t.campo("1720.00", 1, "Auxiliar de serviços gerais", 0.98)},
            {"funcao": "Encarregado de limpeza", "piso": t.campo("2236.00", 1, "Encarregado de limpeza", 0.98)},
        ],
        "adicionais": [
            {"descricao": "Adicional de insalubridade", "percentual": t.campo("40", 2, "adicional de insalubridade de 40%", 0.93), "valor": None},
            {"descricao": "Adicional noturno", "percentual": t.campo("20", 2, "adicional de 20%", 0.95), "valor": None},
        ],
        "vale_alimentacao": t.campo("22.00", 2, "vale-alimentação no valor", 0.96),
        # Erro proposital da "IA": pegou o valor revogado (R$ 60,00) e declarou pouca confiança
        "plano_saude": t.campo("60.00", 2, "R$ 95,00", 0.78),
        "outras_verbas": [
            {"descricao": "Benefício social familiar", "valor": t.campo("28.00", 2, "R$ 28,00", 0.94)},
            {"descricao": "Seguro de vida em grupo", "valor": t.campo("12.50", 2, "R$ 12,50", 0.94)},
        ],
        "clausula_jornada": t.campo("Cláusula Vigésima — 44 horas semanais", 3, "44 (quarenta e quatro) horas", 0.95),
        # Erro proposital da "IA": cita a página 2, mas a cláusula está na página 3. A confiança
        # declarada é alta; quem barra é a conferência do trecho feita pelo Python.
        "clausula_escala": t.campo(
            "Cláusula Vigésima Primeira — escala 12x36 autorizada",
            2,
            confianca=0.95,
            trecho="Fica autorizada a jornada de 12 horas de trabalho por 36 horas de descanso, mediante",
        ),
    }


def resposta_folha(t: Trechos) -> dict:
    empregados = []
    for matricula, nome, _cpf, funcao, salario, adicionais, extras, jornada, escala, posto in EMPREGADOS:
        linha = dict(pagina=1, contendo=f"{matricula} {nome}")
        empregados.append(
            {
                "nome": t.campo(nome, confianca=0.98, **linha),
                "funcao": t.campo(funcao, confianca=0.98, **linha),
                "salario_base": t.campo(_ponto(salario), confianca=0.98, **linha),
                "adicionais": t.campo(_ponto(adicionais), confianca=0.95, **linha),
                # Erro proposital da "IA" na matrícula 0103: leu 180,00 onde está 130,00
                "horas_extras": t.campo("180.00" if matricula == "0103" else _ponto(extras), confianca=0.7 if matricula == "0103" else 0.95, **linha),
                "jornada_semanal_horas": t.campo(jornada, confianca=0.96, **linha),
                "escala": t.campo(escala, confianca=0.96, **linha),
                # Posto abreviado na matrícula 0104: a "IA" não tem certeza
                "posto": t.campo(posto, confianca=0.6 if matricula == "0104" else 0.95, **linha),
            }
        )
    return {"competencia": t.campo("11/2026", 1, "Competência", 0.99), "empregados": empregados}


def resposta_nota_fiscal(t: Trechos) -> dict:
    return {
        "numero": t.campo("000458", 1, "000458", 0.97),
        "data_emissao": t.campo("2026-12-02", 1, "02/12/2026", 0.96),
        "competencia": t.campo("11/2026", 1, "11/2026", 0.96),
        "tomador": t.campo("Secretaria de Estado da Saúde do Amapá", 1, "Tomador", 0.95),
        "descricao_servicos": t.campo("Limpeza e conservação predial, contrato 012/2026", 1, "Limpeza e conserva", 0.93),
        "valor_bruto": t.campo("42715.00", 1, "42.715,00", 0.96),
        "valor_iss": t.campo("2135.75", 1, "2.135,75", 0.95),
        "valor_liquido": t.campo("40579.25", 1, "40.579,25", 0.96),
    }


DOCUMENTOS = {
    # nome: (tipo, bytes do PDF, função que monta a resposta, confiança da classificação)
    "contrato": ("contrato", lambda: pdf("contrato", CONTRATO), resposta_contrato, 0.99),
    "planilha_proposta": ("planilha_proposta", lambda: pdf("planilha_proposta", PLANILHA), resposta_planilha, 0.98),
    "cct": ("cct", lambda: pdf("cct", CCT), resposta_cct, 0.99),
    "folha": ("folha", lambda: pdf("folha", FOLHA, paisagem=True), resposta_folha, 0.97),
    "nota_fiscal_digitalizada": ("nota_fiscal", lambda: pdf_digitalizado("nota_fiscal", NOTA_FISCAL), resposta_nota_fiscal, 0.72),
}


def main() -> None:
    RESPOSTAS.mkdir(exist_ok=True)
    indice = {}
    for nome, (tipo, gerar, responder, confianca_tipo) in DOCUMENTOS.items():
        conteudo = gerar()
        (PASTA / f"{nome}.pdf").write_bytes(conteudo)
        leitura = ocr.ler(conteudo, "pdf")
        paginas = [ocultar_cpf(p) for p in leitura.paginas]  # é este o texto que a IA recebe
        resposta = responder(Trechos(paginas))
        dados = SCHEMAS[next(t for t in SCHEMAS if t.value == tipo)].model_validate(resposta)
        (RESPOSTAS / f"{nome}.classificacao.json").write_text(
            json.dumps({"tipo": tipo, "confianca": confianca_tipo}, ensure_ascii=False, indent=2) + "\n", "utf-8"
        )
        (RESPOSTAS / f"{nome}.extracao.json").write_text(json.dumps(resposta, ensure_ascii=False, indent=2) + "\n", "utf-8")
        indice[hashlib.sha256(conteudo).hexdigest()] = nome

        from app.ingestao.schemas.base import achatar

        campos = [p.campo for p in achatar(dados)]
        aceitos = sum(
            1 for c in campos
            if c.valor is not None and c.confianca >= 0.85 and trecho_esta_na_pagina(c.trecho_origem, c.pagina, paginas)
        )
        print(f"{nome}: {len(paginas)} pág., OCR={leitura.usou_ocr}, {len(campos)} campos, {aceitos} aceitos automaticamente")
    (RESPOSTAS / "indice.json").write_text(json.dumps(indice, indent=2, sort_keys=True) + "\n", "utf-8")


if __name__ == "__main__":
    main()
