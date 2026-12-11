"""O pacote de entrega: os quatro arquivos e um LEIA-ME, num zip (M5).

Nomes fixos, na ordem em que o cliente usa: o PDF que vai ao protocolo, a planilha, o
requerimento editável e o resumo para a diretoria. O reajuste (P5) leva um quinto arquivo: a
minuta do termo de apostilamento, editável, para o órgão adaptar.
"""

from __future__ import annotations

import hashlib
import io
import zipfile
from datetime import datetime

from app.dominio.enums import TipoTexto
from app.entregaveis import docx, pdf, xlsx
from app.entregaveis.dossie import IDENTIDADE, IDENTIDADE_DESCRICAO, IDENTIDADE_ENDERECO, Dossie

NOME_DOSSIE = "01_Dossie_Protocolo.pdf"
NOME_PLANILHA = "02_Planilha_Custos.xlsx"
NOME_REQUERIMENTO = "03_Requerimento.docx"
NOME_RESUMO = "04_Resumo_Diretoria.pdf"
NOME_APOSTILAMENTO = "05_Minuta_Apostilamento.docx"
NOME_LEIA_ME = "LEIA-ME.txt"
TIPOS_MIME = {
    NOME_DOSSIE: "application/pdf",
    NOME_PLANILHA: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    NOME_REQUERIMENTO: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    NOME_RESUMO: "application/pdf",
    NOME_APOSTILAMENTO: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}
GERADORES = {
    NOME_DOSSIE: lambda d, fuso: pdf.gerar_dossie(d, fuso),
    NOME_PLANILHA: lambda d, fuso: xlsx.gerar(d),
    NOME_REQUERIMENTO: lambda d, fuso: docx.gerar(d),
    NOME_RESUMO: lambda d, fuso: pdf.gerar_resumo(d, fuso),
    NOME_APOSTILAMENTO: lambda d, fuso: docx.gerar_apostilamento(d),
}
# O arquivo que só existe quando o produto leva o texto correspondente
SO_COM_O_TEXTO = {NOME_APOSTILAMENTO: TipoTexto.APOSTILAMENTO}


def nomes_dos_tipos(tipos) -> list[str]:
    """Os arquivos do pacote de um produto que leva os textos `tipos`, na ordem."""
    return [nome for nome in GERADORES if nome not in SO_COM_O_TEXTO or SO_COM_O_TEXTO[nome] in tipos]


def nomes(dossie: Dossie) -> list[str]:
    return nomes_dos_tipos(dossie.modulo.tipos_de_texto)


def gerar_arquivo(dossie: Dossie, nome: str, fuso: str = "America/Belem") -> bytes:
    if nome not in nomes(dossie):
        raise KeyError(nome)
    return GERADORES[nome](dossie, fuso)


def gerar_arquivos(dossie: Dossie, fuso: str = "America/Belem") -> dict[str, bytes]:
    return {nome: gerar_arquivo(dossie, nome, fuso) for nome in nomes(dossie)}


def leia_me(dossie: Dossie) -> str:
    limite = dossie.caso.data_limite_protocolo
    situacao = "MINUTA — NÃO PROTOCOLAR. Falta a aprovação do analista responsável." if dossie.minuta else (
        f"Aprovado por {dossie.aprovacao.analista.nome} — {dossie.aprovacao.registro_profissional}."
        if dossie.aprovacao
        else "Aprovado."
    )
    linhas = [
        f"{dossie.titulo.upper()} — {dossie.contrato_rotulo}",
        dossie.caso.cliente.razao_social,
        "",
        situacao,
        "",
        "ARQUIVOS",
        f"  {NOME_DOSSIE}      É o que vai ao protocolo do órgão: requerimento, nota técnica,",
        "                               tabelas, memória de cálculo e anexos, com páginas numeradas.",
        f"  {NOME_PLANILHA}      {dossie.modulo.descricao_planilha}",
        f"  {NOME_REQUERIMENTO}       Requerimento editável: complete local, data e quem assina.",
        f"  {NOME_RESUMO}     Uma página para a diretoria.",
        *(
            [
                f"  {NOME_APOSTILAMENTO}  Minuta do termo de apostilamento: sugestão para o órgão adaptar.",
                "                               Entregue junto com o pedido; quem assina é a autoridade do órgão.",
            ]
            if NOME_APOSTILAMENTO in nomes(dossie)
            else []
        ),
        "",
        "PRAZO",
        (
            f"  Protocole até {limite:%d/%m/%Y}, durante a vigência do contrato e ANTES de assinar a prorrogação."
            if limite
            else "  Protocole durante a vigência do contrato e ANTES de assinar a prorrogação."
        ),
        "  Guarde o comprovante de protocolo, com data e número.",
        "",
        "ANTES DE PROTOCOLAR",
        "  O requerimento deve ser assinado pelo representante legal da empresa.",
        "  Confira se os anexos do PDF são os documentos vigentes do contrato.",
        "",
        f"{IDENTIDADE} — {IDENTIDADE_DESCRICAO}",
        IDENTIDADE_ENDERECO,
        "",
    ]
    return "\r\n".join(linhas)


def montar_zip(dossie: Dossie, arquivos: dict[str, bytes], momento: datetime | None = None) -> bytes:
    """Zip com os arquivos do produto e o LEIA-ME. A data dos arquivos é a da geração do dossiê."""
    quando = (momento or dossie.gerado_em).timetuple()[:6]
    saida = io.BytesIO()
    with zipfile.ZipFile(saida, "w", zipfile.ZIP_DEFLATED) as pacote:
        for nome in nomes(dossie):
            pacote.writestr(zipfile.ZipInfo(nome, quando), arquivos[nome], zipfile.ZIP_DEFLATED)
        pacote.writestr(zipfile.ZipInfo(NOME_LEIA_ME, quando), leia_me(dossie).encode("utf-8"), zipfile.ZIP_DEFLATED)
    return saida.getvalue()


def inventario(arquivos: dict[str, bytes]) -> list[dict[str, str | int]]:
    """Nome, tamanho e hash de cada arquivo — é o que fica em `entregas.arquivos_json`."""
    return [
        {"nome": nome, "tamanho": len(conteudo), "sha256": hashlib.sha256(conteudo).hexdigest()}
        for nome, conteudo in arquivos.items()
    ]
