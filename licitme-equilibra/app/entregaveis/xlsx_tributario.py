"""Planilha do dossiê de revisão tributária (P4): a carga antes × depois, com fórmulas vivas.

Entradas em azul e destravadas (valor mensal, alíquotas da proposta e do ano de referência,
rubricas de custo e a natureza de cada uma); o resto é fórmula e repete as contas de
`motor/tributario.py`. Trocar a natureza de uma rubrica muda a base do crédito.
"""

from __future__ import annotations

from openpyxl import Workbook

from app.dominio.enums import Tributo
from app.entregaveis.dossie import Dossie
from app.entregaveis.xlsx import DESTAQUE, NEGRITO, REAIS, TITULO, Esperados, _Aba, _fechar, _ref, abrir_resumo, cabecalho
from app.motor.tributario import TRIBUTOS_NOVOS, Natureza

ABA = "Carga tributária"
ROTULOS_NATUREZA = {Natureza.FOLHA: "Folha", Natureza.INSUMO_TRIBUTADO: "Insumo tributado", Natureza.OUTRO: "Outro custo"}
PCT4 = "0.00##%"


def montar(dossie: Dossie) -> tuple[Workbook, Esperados]:
    r = dossie.resultado
    entrada = dossie.entrada
    # O motor só arredonda o ajuste; as parcelas ficam exatas na memória, e é com elas que as
    # fórmulas (também sem arredondar) têm de bater.
    exato = {linha.codigo: linha.valor for linha in r.memoria}
    esperados: Esperados = {}
    wb = Workbook()
    wb.active.title = "Resumo"
    ws = wb.create_sheet(ABA)
    a = _Aba(ws, esperados)

    a.texto("A1", f"Carga tributária — proposta × {r.ano_referencia}", TITULO)
    a.texto("A2", dossie.contrato_rotulo, NEGRITO)
    a.texto("A3", "Células em azul são entradas (documento, base curada ou premissa). As demais são fórmulas, protegidas.")
    a.texto("A5", "Valor mensal vigente (base do cálculo)")
    a.entrada("B5", entrada["base"].valor, REAIS)
    a.texto("D5", entrada["base"].origem.descrever())
    a.texto("A6", "Ano de referência das alíquotas")
    a.entrada("B6", r.ano_referencia, "0")
    a.texto("D6", "premissa do analista")

    # ---- alíquotas: proposta × ano de referência
    cabecalho(ws, 8, ["Tributo", "Planilha da proposta", f"Em {r.ano_referencia} (base curada)", "Origem (proposta)", "Origem (ano de referência)"])
    da_proposta = {x.tributo: x.aliquota for x in entrada["aliquotas_da_planilha"]}
    do_ano = {x.tributo: x.aliquota for x in entrada["tabela"] if x.ano == r.ano_referencia}
    onde: dict[Tributo, int] = {}
    n = 9
    for tributo in Tributo:
        onde[tributo] = n
        a.texto(f"A{n}", tributo.value)
        if tributo in da_proposta:
            a.entrada(f"B{n}", da_proposta[tributo].valor / 100, PCT4)
            a.texto(f"D{n}", da_proposta[tributo].origem.descrever())
        a.entrada(f"C{n}", do_ano[tributo].valor / 100, PCT4)
        a.texto(f"E{n}", do_ano[tributo].origem.descrever())
        n += 1
    soma = n
    a.texto(f"A{soma}", "Soma das alíquotas", NEGRITO)
    a.formula(f"B{soma}", f"SUM(B9:B{soma - 1})", r.aliquota_antes / 100, PCT4, fonte=NEGRITO)
    a.formula(f"C{soma}", f"SUM(C9:C{soma - 1})", r.aliquota_depois / 100, PCT4, fonte=NEGRITO)
    do_credito = soma + 1
    a.texto(f"A{do_credito}", "Alíquota do crédito (" + " + ".join(t.value for t in TRIBUTOS_NOVOS) + ")")
    a.formula(f"C{do_credito}", "+".join(f"C{onde[t]}" for t in TRIBUTOS_NOVOS), r.aliquota_de_credito / 100, PCT4)

    # ---- composição dos custos
    topo = do_credito + 2
    cabecalho(ws, topo, ["Rubrica", "Natureza", "Por empregado", "Empregados", "Valor mensal", "Origem"])
    primeira = topo + 1
    n = primeira
    for componente, calculado in zip(entrada["componentes"], r.componentes, strict=True):
        a.texto(f"A{n}", componente.descricao)
        a.entrada(f"B{n}", ROTULOS_NATUREZA[componente.natureza])
        if componente.quantidade is None:
            a.entrada(f"E{n}", componente.valor.valor, REAIS)
        else:
            a.entrada(f"C{n}", componente.valor.valor, REAIS)
            a.entrada(f"D{n}", componente.quantidade.valor, "0.##")
            a.formula(f"E{n}", f"C{n}*D{n}", calculado.valor)
        a.texto(f"F{n}", componente.valor.origem.descrever())
        n += 1
    ultima = max(n - 1, primeira)
    base_credito = n
    a.texto(f"A{base_credito}", "Insumos tributados (base do crédito)", NEGRITO)
    insumo = ROTULOS_NATUREZA[Natureza.INSUMO_TRIBUTADO]
    a.formula(f"E{base_credito}", f'SUMIF(B{primeira}:B{ultima},"{insumo}",E{primeira}:E{ultima})', exato["DEPOIS/BASE_DE_CREDITO"], fonte=NEGRITO)

    # ---- apuração
    topo = base_credito + 2
    cabecalho(ws, topo, ["Apuração", "Proposta", f"Em {r.ano_referencia}"], altura=None)
    t = topo + 1
    a.texto(f"A{t}", "Tributos sobre o valor mensal")
    a.formula(f"B{t}", f"$B$5*B{soma}", exato["ANTES/CARGA"])
    a.formula(f"C{t}", f"$B$5*C{soma}", exato["DEPOIS/DEBITO"])
    a.texto(f"A{t + 1}", "Crédito sobre os insumos tributados")
    a.formula(f"C{t + 1}", f"E{base_credito}*C{do_credito}", exato["DEPOIS/CREDITO"])
    a.texto(f"A{t + 2}", "Carga tributária mensal", NEGRITO)
    a.formula(f"B{t + 2}", f"B{t}", exato["ANTES/CARGA"], fonte=NEGRITO)
    a.formula(f"C{t + 2}", f"C{t}-C{t + 1}", exato["DEPOIS/CARGA"], fonte=NEGRITO)
    a.texto(f"A{t + 3}", "Carga efetiva sobre o valor mensal")
    a.formula(f"B{t + 3}", f"B{t + 2}/$B$5", r.carga_efetiva_antes / 100, PCT4)
    a.formula(f"C{t + 3}", f"C{t + 2}/$B$5", r.carga_efetiva_depois / 100, PCT4)
    a.texto(f"A{t + 4}", "Ajuste mensal do preço", NEGRITO, DESTAQUE)
    a.formula(f"C{t + 4}", f"ROUND(C{t + 2}-B{t + 2},2)", r.ajuste_mensal, fonte=NEGRITO).fill = DESTAQUE
    a.texto(f"A{t + 5}", "Ajuste anual do preço")
    a.formula(f"C{t + 5}", f"C{t + 4}*12", r.ajuste_anual)
    a.texto(f"A{t + 6}", "Valor mensal com o ajuste")
    a.formula(f"C{t + 6}", f"$B$5+C{t + 4}", r.base_ajustada)
    a.texto(f"A{t + 7}", "Ajuste em relação ao valor mensal vigente")
    a.formula(f"C{t + 7}", f"C{t + 4}/$B$5", r.percentual / 100, PCT4)
    for coluna, largura in zip("ABCDEF", (46, 20, 22, 18, 20, 100), strict=True):
        ws.column_dimensions[coluna].width = largura
    ws.protection.sheet = True

    s = abrir_resumo(wb, dossie, esperados, f"Todos os valores desta aba são fórmulas sobre a aba {ABA}.")
    linhas = [
        ("Valor mensal vigente", _ref(ABA, "B5"), r.base, REAIS),
        ("Valor mensal com a revisão", _ref(ABA, f"C{t + 6}"), r.base_ajustada, REAIS),
        ("Acréscimo mensal", _ref(ABA, f"C{t + 4}"), r.ajuste_mensal, REAIS),
        ("Acréscimo anual", _ref(ABA, f"C{t + 5}"), r.ajuste_anual, REAIS),
        ("Percentual sobre o valor mensal vigente", _ref(ABA, f"C{t + 7}"), r.percentual / 100, PCT4),
        ("Carga tributária efetiva da proposta", _ref(ABA, f"B{t + 3}"), r.carga_efetiva_antes / 100, PCT4),
        (f"Carga tributária efetiva em {r.ano_referencia}", _ref(ABA, f"C{t + 3}"), r.carga_efetiva_depois / 100, PCT4),
    ]
    for n, (rotulo, formula, esperado, formato) in enumerate(linhas, start=5):
        s.texto(f"A{n}", rotulo, NEGRITO if "Acréscimo" in rotulo else None)
        s.formula(f"B{n}", formula, esperado, formato, fonte=NEGRITO if "Acréscimo" in rotulo else None)
    return _fechar(wb, dossie, esperados)
