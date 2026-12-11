"""One-pager do Raio-X (M6, uso comercial) e relatório mensal da Gestão Contínua (P6).

Os dois são montados só com o que está gravado: a estimativa (entrada e resultado do motor)
e a fotografia mensal da carteira. Nenhum número é calculado aqui, e nenhuma norma é citada
fora da base curada: a referência legal só aparece se a norma estiver conferida e em vigor.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Estimativa, Norma, RelatorioMensal
from app.dominio.validadores import formatar_brl, formatar_cnpj
from app.entregaveis.dossie import IDENTIDADE, IDENTIDADE_DESCRICAO, IDENTIDADE_ENDERECO, ErroDeEntregavel
from app.entregaveis.pdf import _ambiente, _para_pdf
from app.motor.estimativa_raiox import Instrumento

MESES = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro")  # fmt: skip
NOMES_DE_INSTRUMENTO = {
    Instrumento.REPACTUACAO.value: "Repactuação (convenção coletiva nova)",
    Instrumento.REVISAO_6X1.value: "Revisão pelo fim da escala 6x1",
    Instrumento.REAJUSTE.value: "Reajuste por índice",
}
# Norma da base curada que fundamenta cada instrumento e o prazo. Só entra se estiver utilizável.
NORMAS_DO_INSTRUMENTO = {
    Instrumento.REPACTUACAO.value: ("L14133-ART-135",),
    Instrumento.REVISAO_6X1.value: ("L14133-ART-124-II-D",),
    Instrumento.REAJUSTE.value: ("L14133-ART-25-P7", "L14133-ART-92-V"),
}
NORMA_DO_PRAZO = "L14133-ART-131-PU"
ESCALAS = {"6x1": "6x1", "5x2": "5x2", "12x36": "12x36", "outra": "outra"}


def mes_por_extenso(dia: date) -> str:
    return f"{MESES[dia.month - 1]} de {dia.year}"


def _numero(texto: str) -> str:
    """Decimal em texto → padrão brasileiro, sem zeros sobrando (8.50 → 8,5)."""
    valor = Decimal(texto)
    limpo = f"{valor.normalize():f}" if valor % 1 else f"{valor:.0f}"
    return limpo.replace(".", ",")


def _dinheiro(texto: str | None) -> str:
    return formatar_brl(Decimal(texto)) if texto is not None else "—"


def _dia(texto: str | None) -> str:
    return f"{date.fromisoformat(texto):%d/%m/%Y}" if texto else "—"


def _normas_utilizaveis(db: Session, codigos: set[str], hoje: date) -> dict[str, Norma]:
    if not codigos:
        return {}
    return {n.codigo: n for n in db.scalars(select(Norma).where(Norma.codigo.in_(codigos))) if n.utilizavel_em(hoje)}


def _ambiente_da_carteira():
    ambiente = _ambiente()
    ambiente.filters.update(dinheiro=_dinheiro, dia=_dia, num=_numero, cnpj=formatar_cnpj)
    return ambiente


def nome_do_one_pager(estimativa: Estimativa) -> str:
    return f"Raio-X_{estimativa.entrada_json['fornecedor']['cnpj']}_{estimativa.id:04d}.pdf"


def gerar_one_pager(db: Session, estimativa: Estimativa, hoje: date) -> bytes:
    """Uma página para o prospect: quanto o contrato pode render, por instrumento, e até quando
    pedir. Sempre rotulado como ESTIMATIVA (regra 2.8)."""
    entrada, saida = estimativa.entrada_json, estimativa.saida_json
    cabiveis = [i for i in saida["instrumentos"] if i["cabivel"]]
    nao_estimados = [i for i in saida["instrumentos"] if not i["cabivel"]]
    codigos = {NORMA_DO_PRAZO} | {c for i in cabiveis for c in NORMAS_DO_INSTRUMENTO.get(i["instrumento"], ())}
    normas = _normas_utilizaveis(db, codigos, hoje)
    linhas = [
        {
            "nome": NOMES_DE_INSTRUMENTO.get(i["instrumento"], i["instrumento"]),
            "observacao": i["observacao"],
            "mensal": i["mensal"],
            "anual": i["anual"],
            "normas": [normas[c].dispositivo for c in NORMAS_DO_INSTRUMENTO.get(i["instrumento"], ()) if c in normas],
        }
        for i in cabiveis
    ]
    html = _ambiente_da_carteira().get_template("raiox.html").render(
        e=entrada,
        s=saida,
        linhas=linhas,
        nao_estimados=[{"nome": NOMES_DE_INSTRUMENTO.get(i["instrumento"], i["instrumento"]), "observacao": i["observacao"]} for i in nao_estimados],
        norma_do_prazo=normas[NORMA_DO_PRAZO].dispositivo if NORMA_DO_PRAZO in normas else None,
        escalas=ESCALAS,
        numero=f"{estimativa.id:04d}",
        versao_motor=estimativa.versao_motor,
        identidade=IDENTIDADE,
        identidade_descricao=IDENTIDADE_DESCRICAO,
        identidade_endereco=IDENTIDADE_ENDERECO,
    )  # fmt: skip
    documento = _para_pdf(html)
    if len(documento.pages) != 1:
        raise ErroDeEntregavel("O one-pager do Raio-X não coube em uma página: reduza os grupos de postos informados.")
    return documento.write_pdf(pdf_identifier=None)


def nome_do_relatorio(relatorio: RelatorioMensal) -> str:
    return f"Relatorio_{relatorio.dados_json['cliente']['cnpj']}_{relatorio.competencia:%Y-%m}.pdf"


def gerar_relatorio_mensal(relatorio: RelatorioMensal) -> bytes:
    """Relatório mensal do cliente em Gestão Contínua, a partir da fotografia gravada."""
    dados: dict[str, Any] = relatorio.dados_json
    html = _ambiente_da_carteira().get_template("relatorio_mensal.html").render(
        r=dados,
        competencia=mes_por_extenso(relatorio.competencia),
        identidade=IDENTIDADE,
        identidade_descricao=IDENTIDADE_DESCRICAO,
        identidade_endereco=IDENTIDADE_ENDERECO,
    )
    return _para_pdf(html).write_pdf(pdf_identifier=None)
