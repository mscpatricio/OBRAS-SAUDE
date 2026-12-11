"""Planilha do dossiê de revisão 6x1 (P3): o dimensionamento dos postos, com fórmulas vivas.

Uma linha por grupo de postos. Entradas em azul e destravadas (jornada, postos, trabalhadores,
cobertura, custo por empregado e, onde o analista pediu a comparação, os parâmetros das horas
extras); o resto é fórmula e repete as contas de `motor/dimensionamento_6x1.py`.
"""

from __future__ import annotations

from decimal import Decimal

from openpyxl import Workbook

from app.entregaveis.dossie import Dossie
from app.entregaveis.xlsx import DESTAQUE, NEGRITO, PCT, REAIS, TITULO, Esperados, _Aba, _fechar, _ref, abrir_resumo, cabecalho
from app.motor.dimensionamento_6x1 import ESCALAS_DIMENSIONADAS

ABA = "Dimensionamento"
QTD = "0.00##"
PRIMEIRA = 12
TITULOS = [
    "Grupo", "Função", "Escala atual", "Postos", "Trabalhadores por posto", "Cobertura (h/semana)", "Cobertura (dias/semana)",
    "Custo mensal por empregado", "Trabalhadores atuais", "Custo mensal atual", "Necessários por posto",
    "Acréscimo por contratação (trabalhadores)", "Custo da contratação", "Hora normal", "Adicional de hora extra",
    "Semanas por mês", "Fator de custo da hora extra", "Limite de horas extras (h/semana por trabalhador)",
    "Horas extras por posto (h/semana)", "Horas extras por trabalhador (h/semana)", "Custo das horas extras",
    "Horas extras respeitam a nova jornada (1 = sim)", "Cenário adotado", "Acréscimo mensal", "Custo mensal novo",
    "Trabalhadores necessários", "Origem do custo por empregado",
]  # fmt: skip
LARGURAS = (8, 34, 9, 8, 13, 11, 11, 15, 13, 15, 12, 15, 15, 11, 11, 10, 11, 14, 13, 13, 15, 14, 14, 15, 15, 14, 90)
COLUNAS = ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "L", "M", "N", "O", "P", "Q", "R", "S", "T", "U", "V", "W", "X", "Y", "Z", "AA"]  # fmt: skip


def montar(dossie: Dossie) -> tuple[Workbook, Esperados]:
    r = dossie.resultado
    entrada = dossie.entrada
    memoria = {linha.codigo: linha.valor for linha in r.memoria}
    esperados: Esperados = {}
    wb = Workbook()
    wb.active.title = "Resumo"
    ws = wb.create_sheet(ABA)
    a = _Aba(ws, esperados)

    a.texto("A1", "Dimensionamento dos postos — antes × depois da nova jornada", TITULO)
    a.texto("A2", dossie.contrato_rotulo, NEGRITO)
    a.texto("A3", "Células em azul são entradas (documento, base curada ou premissa); a origem de cada uma está na aba Memória de Cálculo. As demais são fórmulas, protegidas.")

    faixa = entrada["parametros"].faixa_em(r.data_referencia)
    a.texto("A5", "Data de referência do dimensionamento")
    a.entrada("B5", r.data_referencia, "DD/MM/YYYY")
    a.texto("C5", entrada["data_referencia"].origem.descrever())
    a.texto("A6", "Jornada máxima semanal (horas)")
    a.entrada("B6", faixa.jornada_maxima_semanal.valor, QTD)
    a.texto("C6", faixa.jornada_maxima_semanal.origem.descrever())
    a.texto("A7", "Dias de trabalho por semana")
    a.entrada("B7", faixa.dias_trabalho_semana.valor, QTD)
    a.texto("C7", faixa.dias_trabalho_semana.origem.descrever())
    a.texto("A8", "Nova jornada exigível para o contrato desde")
    a.texto("A9", "Exigível na data de referência (1 = sim, 0 = não)")
    if r.exigivel_desde is not None:
        a.entrada("B8", r.exigivel_desde, "DD/MM/YYYY")
        a.texto("C8", "promulgação + prazo de adaptação dos terceirizados — memória de cálculo: EXIGIVEL_DESDE")
        a.formula("B9", "IF(B5>=B8,1,0)", Decimal(1 if r.data_referencia >= r.exigivel_desde else 0), "0")
    else:
        a.texto("B8", "—")
        a.texto("C8", "a base curada não tem prazo de adaptação cadastrado: vale a faixa de jornada da data de referência")
        a.formula("B9", "1", Decimal(1), "0")

    cabecalho(ws, PRIMEIRA - 1, TITULOS, altura=58)
    for n, (posto, linha) in enumerate(zip(entrada["postos"], r.linhas, strict=True), start=PRIMEIRA):
        p = f"{posto.identificador}/"
        atuais = posto.trabalhadores_por_posto.valor
        a.texto(f"A{n}", posto.identificador)
        a.texto(f"B{n}", posto.funcao)
        a.entrada(f"C{n}", posto.escala.value)
        a.entrada(f"D{n}", int(posto.quantidade_postos.valor), "0")
        a.entrada(f"E{n}", atuais, QTD)
        a.entrada(f"F{n}", posto.horas_cobertura_semana.valor, QTD)
        a.entrada(f"G{n}", posto.dias_cobertura_semana.valor, QTD)
        a.entrada(f"H{n}", posto.custo_mensal_por_empregado.valor, REAIS)
        a.formula(f"I{n}", f"D{n}*E{n}", linha.trabalhadores_antes, QTD)
        a.formula(f"J{n}", f"ROUND(I{n}*H{n},2)", linha.custo_antes)
        necessarios = linha.necessarios_por_posto if linha.necessarios_por_posto is not None else atuais
        alcancada = ",".join(f'C{n}="{escala.value}"' for escala in ESCALAS_DIMENSIONADAS)
        a.formula(f"K{n}", f"IF(AND(OR({alcancada}),$B$9=1),MAX(F{n}/$B$6,G{n}/$B$7),E{n})", necessarios, QTD)
        a.formula(f"L{n}", f"MAX(0,(K{n}-E{n})*D{n})", memoria.get(f"{p}ACRESCIMO_TRABALHADORES", Decimal(0)), QTD)
        a.formula(f"M{n}", f"ROUND(L{n}*H{n},2)", linha.custo_contratacao)
        he = posto.horas_extras
        if he is None:
            a.formula(f"W{n}", f'IF(L{n}=0,"—","contratação")', None, "General")
            a.formula(f"X{n}", f"M{n}", linha.acrescimo_mensal)
            a.formula(f"Z{n}", f"I{n}+L{n}", linha.trabalhadores_depois, QTD)
        else:
            a.entrada(f"N{n}", he.valor_hora_normal.valor, REAIS)
            a.entrada(f"O{n}", he.adicional_percentual.valor / 100, PCT)
            a.entrada(f"P{n}", he.semanas_por_mes.valor, QTD)
            a.entrada(f"Q{n}", he.fator_de_custo.valor, QTD)
            a.entrada(f"R{n}", he.limite_semanal_por_trabalhador.valor, QTD)
            cenario = linha.cenario_horas_extras  # None quando o posto não tem impacto
            a.formula(f"S{n}", f"MAX(0,F{n}-$B$6*E{n})", cenario.horas_extras_semana_por_posto if cenario else None, QTD)
            a.formula(f"T{n}", f"S{n}/E{n}", cenario.horas_extras_semana_por_trabalhador if cenario else None, QTD)
            a.formula(f"U{n}", f"ROUND(S{n}*D{n}*P{n}*N{n}*(1+O{n})*Q{n},2)", cenario.custo_mensal if cenario else None)
            a.formula(f"V{n}", f"IF(AND(G{n}/$B$7<=E{n},T{n}<=R{n}),1,0)", Decimal(1 if cenario.respeita_nova_jornada else 0) if cenario else None, "0")
            por_horas_extras = f"AND(L{n}>0,V{n}=1,U{n}<M{n})"
            a.formula(f"W{n}", f'IF(L{n}=0,"—",IF({por_horas_extras},"horas extras","contratação"))', None, "General")
            a.formula(f"X{n}", f"IF(L{n}=0,0,IF({por_horas_extras},U{n},M{n}))", linha.acrescimo_mensal)
            a.formula(f"Z{n}", f"I{n}+IF({por_horas_extras},0,L{n})", linha.trabalhadores_depois, QTD)
        a.formula(f"Y{n}", f"J{n}+X{n}", linha.custo_depois)
        a.texto(f"AA{n}", posto.custo_mensal_por_empregado.origem.descrever())

    fim = PRIMEIRA + len(r.linhas) - 1
    total = fim + 1
    a.texto(f"B{total}", "TOTAL DO CONTRATO", NEGRITO, DESTAQUE)
    for coluna, esperado, formato in (
        ("I", r.trabalhadores_antes, QTD),
        ("J", r.custo_mensal_antes, REAIS),
        ("X", r.acrescimo_mensal, REAIS),
        ("Y", r.custo_mensal_depois, REAIS),
        ("Z", r.trabalhadores_depois, QTD),
    ):
        a.formula(f"{coluna}{total}", f"SUM({coluna}{PRIMEIRA}:{coluna}{fim})", esperado, formato, fonte=NEGRITO).fill = DESTAQUE
    for coluna, largura in zip(COLUNAS, LARGURAS, strict=True):
        ws.column_dimensions[coluna].width = largura
    ws.column_dimensions["A"].width = 46  # os parâmetros do alto da aba
    ws.freeze_panes = f"C{PRIMEIRA}"
    ws.protection.sheet = True

    s = abrir_resumo(wb, dossie, esperados, f"Todos os valores desta aba são fórmulas sobre a aba {ABA}.")
    linhas = [
        ("Custo mensal atual dos postos", _ref(ABA, f"J{total}"), r.custo_mensal_antes, REAIS),
        ("Custo mensal com o redimensionamento", _ref(ABA, f"Y{total}"), r.custo_mensal_depois, REAIS),
        ("Acréscimo mensal", "B6-B5", r.acrescimo_mensal, REAIS),
        ("Acréscimo anual", "B7*12", r.acrescimo_anual, REAIS),
        ("Percentual sobre o custo mensal atual", "B7/B5", r.percentual / 100, PCT),
        ("Trabalhadores atuais nos postos", _ref(ABA, f"I{total}"), r.trabalhadores_antes, QTD),
        ("Trabalhadores necessários com a nova jornada", _ref(ABA, f"Z{total}"), r.trabalhadores_depois, QTD),
        ("Acréscimo de trabalhadores", "B11-B10", r.acrescimo_trabalhadores, QTD),
    ]
    for n, (rotulo, formula, esperado, formato) in enumerate(linhas, start=5):
        s.texto(f"A{n}", rotulo, NEGRITO if "Acréscimo" in rotulo else None)
        s.formula(f"B{n}", formula, esperado, formato, fonte=NEGRITO if "Acréscimo" in rotulo else None)
    return _fechar(wb, dossie, esperados)
