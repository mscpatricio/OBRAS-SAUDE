"""Planilha do dossiê de reajuste (P5): o cálculo pelo índice, com fórmulas vivas.

Entradas em azul e destravadas (valor mensal vigente, números-índice inicial e final, datas e
meses retroativos); o resto é fórmula e repete as contas de `motor/reajuste.py`.
"""

from __future__ import annotations

from openpyxl import Workbook

from app.entregaveis.dossie import Dossie
from app.entregaveis.xlsx import DESTAQUE, NEGRITO, REAIS, TITULO, Esperados, _Aba, _fechar, _ref, abrir_resumo

ABA = "Reajuste"
PCT4 = "0.00##%"
INDICE = "#,##0.00########"
FATOR = "0.000000######"
DATA = "DD/MM/YYYY"


def montar(dossie: Dossie) -> tuple[Workbook, Esperados]:
    r = dossie.resultado
    entrada = dossie.entrada
    inicial, final = entrada["indice_inicial"], entrada["indice_final"]
    nome = r.indice.value
    esperados: Esperados = {}
    wb = Workbook()
    wb.active.title = "Resumo"
    ws = wb.create_sheet(ABA)
    a = _Aba(ws, esperados)

    a.texto("A1", f"Reajuste pelo {nome} — {r.competencia_inicial:%m/%Y} a {r.competencia_final:%m/%Y}", TITULO)
    a.texto("A2", dossie.contrato_rotulo, NEGRITO)
    a.texto("A3", "Células em azul são entradas (documento, base curada ou premissa). As demais são fórmulas, protegidas.")

    a.texto("A5", "Valor mensal vigente")
    a.entrada("B5", entrada["valor_atual"].valor, REAIS)
    a.texto("D5", entrada["valor_atual"].origem.descrever())
    a.texto("A6", f"{nome} de {r.competencia_inicial:%m/%Y} (número-índice inicial)")
    a.entrada("B6", inicial.numero.valor, INDICE)
    a.texto("D6", inicial.numero.origem.descrever())
    a.texto("A7", f"{nome} de {r.competencia_final:%m/%Y} (número-índice final)")
    a.entrada("B7", final.numero.valor, INDICE)
    a.texto("D7", final.numero.origem.descrever())
    a.texto("A8", "Fator de reajuste (índice final ÷ índice inicial)")
    a.formula("B8", "B7/B6", r.fator, FATOR)
    a.texto("A9", f"Variação do {nome} no período")
    a.formula("B9", "B8-1", r.variacao_percentual / 100, PCT4)
    a.texto("A10", "Valor mensal reajustado")
    a.formula("B10", "ROUND(B5*B8,2)", r.valor_novo)
    a.texto("A11", "Acréscimo mensal do reajuste", NEGRITO, DESTAQUE)
    a.formula("B11", "B10-B5", r.acrescimo_mensal, fonte=NEGRITO).fill = DESTAQUE
    a.texto("A12", "Acréscimo anual do reajuste")
    a.formula("B12", "B11*12", r.acrescimo_anual)

    a.texto("A14", "Data-base do reajuste")
    a.entrada("B14", r.data_base, DATA)
    a.texto("D14", entrada["data_base"].origem.descrever())
    a.texto("A15", "Data a partir da qual o reajuste pode produzir efeitos (data-base + 12 meses)")
    a.formula("B15", "EDATE(B14,12)", None, DATA)
    a.texto("A16", "Início dos efeitos financeiros do reajuste")
    a.entrada("B16", r.inicio_dos_efeitos, DATA)
    a.texto("D16", entrada["inicio_dos_efeitos"].origem.descrever())
    a.texto("A17", "Data provável do apostilamento")
    a.entrada("B17", r.data_provavel_aditivo, DATA)
    a.texto("D17", entrada["data_provavel_aditivo"].origem.descrever())
    a.texto("A18", "Meses retroativos (meses completos + dias ÷ 30)")
    a.entrada("B18", r.meses_retroativos, "0.00##")
    a.texto("D18", "calculado pelo motor a partir das duas datas acima — memória de cálculo: RETRO_MESES")
    a.texto("A19", "Retroativo", NEGRITO)
    a.formula("B19", "ROUND(B11*B18,2)", r.retroativo, fonte=NEGRITO)
    for coluna, largura in zip("ABCD", (62, 20, 4, 110), strict=True):
        ws.column_dimensions[coluna].width = largura
    ws.protection.sheet = True

    s = abrir_resumo(wb, dossie, esperados, f"Todos os valores desta aba são fórmulas sobre a aba {ABA}.")
    linhas = [
        ("Valor mensal vigente", _ref(ABA, "B5"), r.valor_atual, REAIS),
        ("Valor mensal reajustado", _ref(ABA, "B10"), r.valor_novo, REAIS),
        ("Acréscimo mensal", _ref(ABA, "B11"), r.acrescimo_mensal, REAIS),
        ("Acréscimo anual", _ref(ABA, "B12"), r.acrescimo_anual, REAIS),
        (f"Variação do {nome} no período", _ref(ABA, "B9"), r.variacao_percentual / 100, PCT4),
        ("Retroativo", _ref(ABA, "B19"), r.retroativo, REAIS),
    ]
    for n, (rotulo, formula, esperado, formato) in enumerate(linhas, start=5):
        s.texto(f"A{n}", rotulo, NEGRITO if "Acréscimo" in rotulo else None)
        s.formula(f"B{n}", formula, esperado, formato, fonte=NEGRITO if "Acréscimo" in rotulo else None)
    return _fechar(wb, dossie, esperados)
