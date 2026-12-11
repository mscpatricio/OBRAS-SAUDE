"""Entregáveis: PDF do dossiê, planilha XLSX com fórmulas, requerimento DOCX, resumo e zip.

A planilha é conferida de duas formas: o valor esperado de cada fórmula é o que o motor
produziu, e o LibreOffice (quando instalado) recalcula o arquivo e tem de chegar ao mesmo
número — é a prova de que as fórmulas reproduzem o motor."""

from __future__ import annotations

import io
import shutil
import subprocess
import zipfile
from decimal import Decimal

import pytest
from docx import Document
from openpyxl import load_workbook
from pypdf import PdfReader, PdfWriter

from app.db.models import Documento
from app.dominio.enums import StatusDocumento, TipoDocumento, TipoTexto
from app.entregaveis import docx as gerador_docx
from app.entregaveis import pacote, pdf, xlsx
from app.entregaveis.dossie import Anexo, ErroDeEntregavel, anexos_do_caso, montar_dossie
from app.servicos import calculo as servico_calculo
from app.servicos import producao
from tests.conftest import FIXTURES
from app.servicos.calculo import TEXTOS_PADRAO
from tests.producao import apoio

T = TipoTexto
SOFFICE = shutil.which("soffice") or shutil.which("libreoffice")


@pytest.fixture
def montar(db, cofre):
    def _montar(caso, **opcoes):
        base = producao.base_do_caso(db, caso, apoio.HOJE)
        return montar_dossie(caso, base.calculo, producao.textos_atuais(db, caso), base.normas, cofre, apoio.HOJE, **opcoes)

    return _montar


@pytest.fixture
def dossie(caso_redigido, montar):
    return montar(caso_redigido)


def _paginas(conteudo: bytes) -> list[str]:
    return [" ".join((pagina.extract_text() or "").split()) for pagina in PdfReader(io.BytesIO(conteudo)).pages]


# ------------------------------------------------------------------ o dossiê em memória


def test_dossie_tem_textos_finais_normas_citadas_e_anexos(dossie):
    assert set(dossie.textos) == set(TEXTOS_PADRAO) and dossie.versoes == {t: 1 for t in TEXTOS_PADRAO}
    for texto in dossie.textos.values():
        assert "{{" not in texto and "R$ 3.043,20" in texto
    assert "Lei nº 14.133/2021, art. 135" in dossie.textos[T.NOTA_TECNICA]
    assert [n.codigo for n in dossie.normas_citadas] == [
        "CF-ART-37-XXI", "L14133-ART-6-LIX", "L14133-ART-135", "L14133-ART-92-V", "IN05-2017", "L14133-ART-131-PU",
    ]  # fmt: skip
    assert [(a.titulo, a.nome_arquivo) for a in dossie.anexos] == [
        (f"Anexo I — {TipoDocumento.CONTRATO.rotulo}", "contrato.pdf"),
        (f"Anexo II — {TipoDocumento.PLANILHA_PROPOSTA.rotulo}", "planilha_proposta.pdf"),
        (f"Anexo III — {TipoDocumento.CCT.rotulo}", "cct.pdf"),
    ]
    assert dossie.minuta and dossie.chance_rotulo == "A definir" and dossie.resultado.acrescimo_mensal == Decimal("3043.20")


def test_folha_de_pagamento_nunca_vira_anexo(db, caso_redigido, cofre, analista):
    """LGPD: o dossiê usa função, salário e quantidade; a folha, com dados pessoais, não sai do sistema."""
    bruto = (FIXTURES / "folha.pdf").read_bytes()
    db.add(
        Documento(
            caso_id=caso_redigido.id, tipo=TipoDocumento.FOLHA, nome_arquivo="folha.pdf", formato="pdf", tamanho_bytes=len(bruto),
            arquivo_cifrado=cofre.cifrar(bruto), hash_sha256="0" * 64, status=StatusDocumento.VALIDADO, enviado_por_id=analista.id,
        )
    )  # fmt: skip
    db.commit()
    db.refresh(caso_redigido)
    assert len(caso_redigido.documentos) == 4
    tipos = servico_calculo.REPACTUACAO.tipos_de_anexo
    assert TipoDocumento.FOLHA not in tipos and TipoDocumento.ESCALA not in tipos
    assert [a.nome_arquivo for a in anexos_do_caso(caso_redigido, cofre, tipos)] == ["contrato.pdf", "planilha_proposta.pdf", "cct.pdf"]


def test_texto_com_marcador_invalido_ou_faltando_nao_vira_dossie(db, caso_redigido, analista, montar):
    resumo = producao.textos_atuais(db, caso_redigido)[T.RESUMO].conteudo_md
    producao.salvar_texto(db, caso_redigido, T.RESUMO, resumo + " {{inventado}}", analista, apoio.HOJE)
    with pytest.raises(ErroDeEntregavel, match="Marcador desconhecido"):
        montar(caso_redigido)
    with pytest.raises(producao.ErroDeProducao, match="A minuta não pôde ser gerada"):
        producao.gerar_minuta(db, caso_redigido, pacote.NOME_RESUMO, None, analista, apoio.HOJE)
    base = producao.base_do_caso(db, caso_redigido, apoio.HOJE)
    with pytest.raises(ErroDeEntregavel, match="Falta o texto"):
        montar_dossie(caso_redigido, base.calculo, {}, base.normas, None, apoio.HOJE)


# ------------------------------------------------------------------ XLSX


def test_planilha_tem_abas_formulas_vivas_e_entradas_destravadas(dossie):
    wb, esperados = xlsx.montar(dossie)
    assert wb.sheetnames == ["Resumo", "P01 Servente de limpeza", "Comparativo", "Memória de Cálculo"]
    assert len(esperados) > 60
    for (aba, celula), _valor in esperados.items():
        assert str(wb[aba][celula].value).startswith("="), (aba, celula)
    posto = wb["P01 Servente de limpeza"]
    formulas = [c.value for linha in posto.iter_rows() for c in linha if isinstance(c.value, str) and c.value.startswith("=")]
    assert any("SUM(" in f for f in formulas) and any("MAX(0," in f for f in formulas) and any("ROUND(" in f for f in formulas)
    # entradas (valores digitáveis) em azul e destravadas; fórmulas travadas; abas protegidas
    entradas = [c for linha in posto.iter_rows() for c in linha if isinstance(c.value, (int, float)) and not c.protection.locked]
    assert len(entradas) > 15 and all(c.font.color is not None and c.font.color.rgb.endswith("0000FF") for c in entradas)
    assert all(wb[aba].protection.sheet for aba in wb.sheetnames)
    assert all(wb[aba][celula].protection.locked for aba, celula in esperados)
    assert wb["Resumo"]["A2"].value.endswith("MINUTA, sem aprovação")


def test_cada_linha_da_planilha_e_da_memoria_aponta_a_origem(dossie):
    wb, _ = xlsx.montar(dossie)
    memoria = wb["Memória de Cálculo"]
    linhas = list(memoria.iter_rows(min_row=2, values_only=True))
    assert len(linhas) == len(dossie.resultado.memoria) and all(linha[4] for linha in linhas)
    posto = "\n".join(str(c.value) for linha in wb["P01 Servente de limpeza"].iter_rows() for c in linha if c.value)
    assert "planilha_proposta.pdf, p. " in posto and "cct.pdf, p. " in posto


@pytest.mark.skipif(SOFFICE is None, reason="LibreOffice não instalado: sem recálculo independente da planilha")
def test_o_libreoffice_recalcula_a_planilha_e_chega_aos_numeros_do_motor(dossie, tmp_path):
    _, esperados = xlsx.montar(dossie)
    origem = tmp_path / "planilha.xlsx"
    origem.write_bytes(xlsx.gerar(dossie))
    saida = tmp_path / "recalculada"
    subprocess.run(
        [SOFFICE, "--headless", "--norestore", f"-env:UserInstallation=file://{tmp_path}/perfil",
         "--convert-to", "xlsx", "--outdir", str(saida), str(origem)],
        check=True, capture_output=True, timeout=180,
    )  # fmt: skip
    wb = load_workbook(saida / "planilha.xlsx", data_only=True)
    for (aba, celula), esperado in esperados.items():
        valor = wb[aba][celula].value
        assert valor is not None, f"{aba}!{celula} não foi calculada"
        assert abs(Decimal(str(valor)) - esperado) < Decimal("0.005"), f"{aba}!{celula}: {valor} ≠ {esperado}"
    resumo = wb["Resumo"]
    assert round(resumo["B7"].value, 2) == 3043.20 and round(resumo["B8"].value, 2) == 36518.40
    assert round(resumo["B13"].value, 2) == 3043.20 and round(resumo["B6"].value, 2) == 45758.20


def test_planilha_final_nao_diz_minuta(caso_redigido, montar):
    wb = load_workbook(io.BytesIO(xlsx.gerar(montar(caso_redigido, minuta=False))))
    assert "MINUTA" not in wb["Resumo"]["A2"].value and wb.properties.creator == "LICITME ADMTEC"


# ------------------------------------------------------------------ DOCX


def test_requerimento_docx_editavel(dossie, caso_redigido, montar):
    documento = Document(io.BytesIO(gerador_docx.gerar(dossie)))
    texto = "\n".join(p.text for p in documento.paragraphs)
    cabecalho = "\n".join(p.text for s in documento.sections for p in s.header.paragraphs)
    assert "Amapá Serviços Gerais Ltda" in cabecalho + texto and "11.222.333/0001-81" in cabecalho + texto
    assert "acréscimo mensal de R$ 3.043,20" in texto and "Lei nº 14.133/2021, art. 135" in texto
    assert "{{" not in texto and "MINUTA — sem aprovação" in cabecalho
    assert any(p.style.name == "List Bullet" for p in documento.paragraphs)  # os pedidos são uma lista
    final = Document(io.BytesIO(gerador_docx.gerar(montar(caso_redigido, minuta=False))))
    assert "MINUTA" not in "\n".join(p.text for s in final.sections for p in s.header.paragraphs)


# ------------------------------------------------------------------ PDF


def test_pdf_do_dossie_paginado_com_sumario_anexos_e_marca_de_minuta(dossie):
    conteudo = pdf.gerar_dossie(dossie)
    paginas = _paginas(conteudo)
    total = len(paginas)
    assert total == pdf.contar_paginas(conteudo) and total >= 15
    for n, pagina in enumerate(paginas, start=1):
        assert f"Página {n} de {total}" in pagina, f"página {n} sem numeração"
        assert "MINUTA" in pagina
    tudo = " ".join(paginas)
    assert "DOSSIÊ DE REPACTUAÇÃO" in paginas[0] and "012/2026-SESA" in paginas[0] and "data-base em 01/01/2027" in paginas[0]
    for trecho in ("Sumário", "Requerimento", "Nota técnica", "Quadro-resumo", "Memória de cálculo", "Normas citadas"):
        assert trecho in tudo, trecho
    assert "R$ 3.043,20" in tudo and "R$ 36.518,40" in tudo and "Lei nº 14.133/2021, art. 135" in tudo
    assert "{{" not in tudo and "CPF" not in tudo.replace("CNPJ", "")
    # os anexos vêm no fim, cada folha com o cabeçalho do anexo
    primeiras = {
        titulo: next(i for i, p in enumerate(paginas) if titulo in p and "· folha 1 de " in p)
        for titulo in ("Anexo I —", "Anexo II —", "Anexo III —")
    }
    assert primeiras["Anexo I —"] < primeiras["Anexo II —"] < primeiras["Anexo III —"]
    originais = sum(len(PdfReader(FIXTURES / nome).pages) for nome in apoio.DOCUMENTOS)
    assert total - primeiras["Anexo I —"] == originais  # nenhuma folha de anexo se perde
    # o sumário aponta a página em que cada anexo começa de verdade
    sumario = paginas[1]
    for titulo, indice in primeiras.items():
        assert f"{titulo} {TipoDocumento.CONTRATO.rotulo if titulo == 'Anexo I —' else ''}".strip() in sumario
        assert f" {indice + 1} " in sumario + " "
    assert "contrato.pdf · folha 2 de 2" in paginas[primeiras["Anexo I —"] + 1]


def test_pdf_final_sem_marca_de_minuta_e_com_a_aprovacao(db, caso_em_revisao, analista, cofre):
    entrega = producao.aprovar(db, caso_em_revisao, analista, senha="senha-de-teste-123", chance="alta", observacao=None, cofre=cofre, hoje=apoio.HOJE)
    with zipfile.ZipFile(io.BytesIO(producao.abrir_pacote(db, entrega, cofre, analista))) as z:
        dossie_pdf, resumo_pdf = z.read(pacote.NOME_DOSSIE), z.read(pacote.NOME_RESUMO)
        planilha, requerimento = z.read(pacote.NOME_PLANILHA), z.read(pacote.NOME_REQUERIMENTO)
    paginas = _paginas(dossie_pdf)
    assert all("MINUTA" not in p for p in paginas)
    tudo = " ".join(paginas)
    assert analista.nome in tudo and "CRC-AP 001234/O" in tudo
    resumo = _paginas(resumo_pdf)
    assert len(resumo) == 1 and "R$ 3.043,20" in resumo[0] and "27/02/2027" in resumo[0] and "Alta" in resumo[0] and "MINUTA" not in resumo[0]
    assert load_workbook(io.BytesIO(planilha)).sheetnames[0] == "Resumo"
    assert "MINUTA" not in "\n".join(p.text for s in Document(io.BytesIO(requerimento)).sections for p in s.header.paragraphs)


def test_resumo_da_diretoria_cabe_em_uma_pagina(dossie):
    conteudo = pdf.gerar_resumo(dossie)
    paginas = _paginas(conteudo)
    assert len(paginas) == 1 and "MINUTA" in paginas[0] and "A definir" in paginas[0]
    for trecho in ("R$ 3.043,20", "R$ 36.518,40", "27/02/2027", "012/2026-SESA"):
        assert trecho in paginas[0], trecho


def test_anexo_protegido_por_senha_ou_ilegivel_barra_o_dossie(dossie):
    escritor = PdfWriter(clone_from=PdfReader(FIXTURES / "contrato.pdf"))
    escritor.encrypt("segredo")
    protegido = io.BytesIO()
    escritor.write(protegido)
    dossie.anexos = [Anexo("Anexo I — Contrato", "contrato.pdf", "pdf", protegido.getvalue())]
    with pytest.raises(ErroDeEntregavel, match="protegido por senha"):
        pdf.gerar_dossie(dossie)
    dossie.anexos = [Anexo("Anexo I — Contrato", "contrato.pdf", "pdf", b"isto nao e um pdf")]
    with pytest.raises(ErroDeEntregavel, match="não pôde ser lido"):
        pdf.gerar_dossie(dossie)


def test_anexo_em_imagem_entra_como_folha(dossie):
    from PIL import Image

    imagem = io.BytesIO()
    Image.new("RGB", (1600, 900), "white").save(imagem, "PNG")
    dossie.anexos = [Anexo("Anexo I — Contrato", "contrato.png", "png", imagem.getvalue())]
    paginas = _paginas(pdf.gerar_dossie(dossie))
    assert "Anexo I — Contrato" in paginas[-1] and f"Página {len(paginas)} de {len(paginas)}" in paginas[-1]


def test_markdown_dos_textos_nao_vira_html_nem_link():
    html = str(pdf.markdown_para_html("## Título\n\n<script>alert(1)</script> **forte** [link](https://exemplo.invalid) ![img](x.png)"))
    assert "<h2>" in html and "<strong>forte</strong>" in html
    assert "<script>" not in html and "<a " not in html and "<img" not in html


# ------------------------------------------------------------------ zip


def test_zip_tem_os_quatro_arquivos_e_o_leia_me(dossie):
    arquivos = pacote.gerar_arquivos(dossie)
    assert list(arquivos) == [pacote.NOME_DOSSIE, pacote.NOME_PLANILHA, pacote.NOME_REQUERIMENTO, pacote.NOME_RESUMO]
    assert arquivos[pacote.NOME_DOSSIE].startswith(b"%PDF") and arquivos[pacote.NOME_RESUMO].startswith(b"%PDF")
    assert arquivos[pacote.NOME_PLANILHA].startswith(b"PK") and arquivos[pacote.NOME_REQUERIMENTO].startswith(b"PK")
    with zipfile.ZipFile(io.BytesIO(pacote.montar_zip(dossie, arquivos))) as z:
        assert z.namelist() == [*arquivos, pacote.NOME_LEIA_ME] and z.testzip() is None
        leia_me = z.read(pacote.NOME_LEIA_ME).decode("utf-8")
    assert "MINUTA — NÃO PROTOCOLAR" in leia_me and "Protocole até 27/02/2027" in leia_me and "ANTES de assinar a prorrogação" in leia_me
    inventario = pacote.inventario(arquivos)
    assert [i["nome"] for i in inventario] == list(arquivos) and all(i["tamanho"] == len(arquivos[i["nome"]]) for i in inventario)
