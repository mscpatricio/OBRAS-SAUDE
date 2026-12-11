"""02_Planilha_Custos.xlsx — a planilha nova, com fórmulas vivas (M5).

Este arquivo tem o que é comum aos produtos e a planilha da repactuação (P2); a do 6x1 está
em `xlsx_6x1.py` e a da revisão tributária em `xlsx_tributario.py`. Na repactuação:

- Uma aba por posto, no desenho da IN SEGES/MP nº 5/2017: proposta e repactuado lado a lado.
- Entradas (o que veio de documento ou é premissa) em azul e destravadas; fórmulas em preto
  e protegidas. Quem abre a planilha muda uma entrada e vê o resultado mudar.
- Abas Resumo, Comparativo e Memória de Cálculo (cada linha com a sua origem).

As fórmulas repetem, célula a célula, as contas do motor. `montar` devolve também o valor que
o motor calculou para cada célula de fórmula: os testes recalculam a planilha num programa de
planilhas e comparam.
"""

from __future__ import annotations

import io
import re
from datetime import date
from decimal import Decimal

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Protection, Side
from openpyxl.worksheet.worksheet import Worksheet

from app.entregaveis.dossie import IDENTIDADE, Dossie
from app.motor.base import LinhaMemoria, Unidade, Valor
from app.motor.planilha_in05 import AGREGADOS, GRUPOS, NOMES, Item, PostoPlanilha, ResultadoPosto
from app.motor.repactuacao import Classificacao, PostoRepactuado

AZUL = Font(color="0000FF")
NEGRITO = Font(bold=True)
TITULO = Font(bold=True, size=13)
CABECALHO = PatternFill("solid", fgColor="D9E2F3")
MODULO = PatternFill("solid", fgColor="F2F2F2")
DESTAQUE = PatternFill("solid", fgColor="FFF2CC")
BORDA = Border(*(Side(style="thin", color="BFBFBF"),) * 4)
DESTRAVADA = Protection(locked=False)
REAIS = '#,##0.00'
PCT = '0.00%'
ROTULOS_CLASSIFICACAO = {
    Classificacao.ALTERADO_CCT: "Alterado pela CCT",
    Classificacao.INCLUIDO_CCT: "Incluído pela CCT",
    Classificacao.REFLEXO: "Reflexo",
    Classificacao.INALTERADO: "Inalterado",
}
# Quais agregados fecham depois de cada grupo (ordem de exibição)
AGREGADOS_APOS = {
    "1": ("M1",), "2.1": ("M2.1",), "2.2": ("M2.2",), "2.3": ("M2.3", "M2"), "3": ("M3",),
    "4.1": ("M4.1",), "4.2": ("M4.2", "M4"), "5": ("M5",), "6": ("M6.CL",),
}  # fmt: skip
COLUNAS = {"antes": ("C", "D", "E", "F"), "depois": ("G", "H", "I", "J")}  # %, unitário, quantidade, valor

Esperados = dict[tuple[str, str], Decimal]


def nome_da_aba(posto: PostoPlanilha) -> str:
    limpo = re.sub(r"[\[\]:*?/\\']", " ", f"{posto.identificador} {posto.funcao}")
    return " ".join(limpo.split())[:31]


def _ref(aba: str, celula: str) -> str:
    return f"'{aba}'!{celula}"


class _Aba:
    """Pequena ajuda para escrever células com estilo e registrar o valor esperado."""

    def __init__(self, ws: Worksheet, esperados: Esperados):
        self.ws, self.esperados = ws, esperados

    def texto(self, celula: str, valor, fonte: Font | None = None, fundo: PatternFill | None = None, quebra: bool = False):
        c = self.ws[celula]
        c.value = valor
        if fonte:
            c.font = fonte
        if fundo:
            c.fill = fundo
        if quebra:
            c.alignment = Alignment(wrap_text=True, vertical="top")
        return c

    def entrada(self, celula: str, valor: Decimal | date | int, formato: str | None = None):
        """Dado de documento ou premissa: azul, destravado."""
        c = self.ws[celula]
        c.value = float(valor) if isinstance(valor, Decimal) else valor
        c.font = AZUL
        c.protection = DESTRAVADA
        c.border = BORDA
        if formato:
            c.number_format = formato
        return c

    def formula(self, celula: str, formula: str, esperado: Decimal | None, formato: str = REAIS, fonte: Font | None = None):
        c = self.ws[celula]
        c.value = formula if formula.startswith("=") else f"={formula}"
        c.number_format = formato
        c.border = BORDA
        if fonte:
            c.font = fonte
        if esperado is not None:
            self.esperados[(self.ws.title, celula)] = esperado
        return c


def _origem(valor: Valor | None) -> str:
    return valor.origem.descrever() if valor is not None else ""


def _aba_do_posto(
    wb: Workbook,
    dossie: Dossie,
    antes: PostoPlanilha,
    depois: PostoPlanilha,
    calc_antes: ResultadoPosto,
    calc_depois: ResultadoPosto,
    comparado: PostoRepactuado,
    esperados: Esperados,
) -> dict[str, str]:
    """Escreve a aba e devolve as células que as outras abas referenciam."""
    ws = wb.create_sheet(nome_da_aba(antes))
    a = _Aba(ws, esperados)
    a.texto("A1", "Planilha de custos e formação de preços — módulos da IN SEGES/MP nº 5/2017", TITULO)
    a.texto("A2", f"{dossie.contrato_rotulo} — {antes.funcao} ({antes.identificador})", NEGRITO)
    a.texto("A3", "Células em azul são entradas (documento ou premissa). As demais são fórmulas, protegidas.")
    cabecalhos = [
        "Item", "Rubrica",
        "% (proposta)", "Valor unitário (proposta)", "Qtd/mês (proposta)", "Valor (proposta)",
        "% (repactuado)", "Valor unitário (repactuado)", "Qtd/mês (repactuado)", "Valor (repactuado)",
        "Diferença", "Situação", "Base de incidência", "Origem (proposta)", "Origem (repactuado)",
    ]  # fmt: skip
    for i, titulo in enumerate(cabecalhos, start=1):
        c = ws.cell(row=5, column=i, value=titulo)
        c.font, c.fill, c.border = NEGRITO, CABECALHO, BORDA
        c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
    ws.row_dimensions[5].height = 32

    linha = 6
    onde: dict[str, int] = {}  # código do item ou do agregado → linha
    classificacoes = {i.codigo: i.classificacao for i in comparado.itens}
    valores = {"antes": {i.codigo: i.valor for i in calc_antes.itens}, "depois": {i.codigo: i.valor for i in calc_depois.itens}}
    itens_antes = {i.codigo: i for i in antes.itens}

    def escrever_item(lado: str, item: Item, referencia: Item | None, n: int) -> None:
        """`referencia` é o item da proposta: no lado "repactuado", o que não mudou aponta
        para a célula da proposta em vez de repetir a entrada."""
        col_pct, col_unit, col_qtd, col_valor = COLUNAS[lado]
        termos = []
        if item.valor is not None:
            mudou = referencia is None or item.valor != referencia.valor or item.multiplicador != referencia.multiplicador
            if mudou:
                a.entrada(f"{col_unit}{n}", item.valor.valor, REAIS)
                a.entrada(f"{col_qtd}{n}", item.multiplicador.valor if item.multiplicador else 1, "0.##")
            else:
                a.formula(f"{col_unit}{n}", f"D{n}", None)
                a.formula(f"{col_qtd}{n}", f"E{n}", None, "0.##")
            termos.append(f"{col_unit}{n}*{col_qtd}{n}")
        if item.percentual is not None:
            if referencia is None or item.percentual != referencia.percentual:
                a.entrada(f"{col_pct}{n}", item.percentual.valor / 100, PCT)
            else:
                a.formula(f"{col_pct}{n}", f"C{n}", None, PCT)
            bases = "+".join(f"{col_valor}{onde[b]}" for b in item.base)
            termos.append(f"{col_pct}{n}*({bases})")
        corpo = "+".join(termos)
        a.formula(f"{col_valor}{n}", f"MAX(0,{corpo})" if item.piso_zero else corpo, valores[lado][item.codigo])

    for grupo in GRUPOS:
        # A planilha repactuada tem todos os itens da proposta e, se a CCT incluiu algum, mais esses.
        for novo in (i for i in depois.itens if i.grupo == grupo):
            item = itens_antes.get(novo.codigo)
            onde[novo.codigo] = linha
            a.texto(f"A{linha}", novo.codigo).border = BORDA
            a.texto(f"B{linha}", novo.descricao).border = BORDA
            if item is None:  # item que a CCT nova criou: não existia na proposta
                a.formula(f"F{linha}", "0", Decimal(0))
            else:
                escrever_item("antes", item, None, linha)
            escrever_item("depois", novo, item, linha)
            valor_antes = valores["antes"].get(novo.codigo, Decimal(0))
            a.formula(f"K{linha}", f"J{linha}-F{linha}", valores["depois"][novo.codigo] - valor_antes)
            a.texto(f"L{linha}", ROTULOS_CLASSIFICACAO[classificacoes[novo.codigo]])
            a.texto(f"M{linha}", " + ".join(novo.base))
            if item is not None:
                a.texto(f"N{linha}", "; ".join(t for t in (_origem(item.valor), _origem(item.multiplicador), _origem(item.percentual)) if t))
            mudancas = [
                _origem(v)
                for v, w in (
                    (novo.valor, item.valor if item else None),
                    (novo.multiplicador, item.multiplicador if item else None),
                    (novo.percentual, item.percentual if item else None),
                )
                if v is not None and v != w
            ]
            a.texto(f"O{linha}", "; ".join(mudancas) or "como na proposta")
            linha += 1
        for agregado in AGREGADOS_APOS[grupo]:
            onde[agregado] = linha
            partes = [onde[i.codigo] for g in AGREGADOS[agregado] for i in depois.itens if i.grupo == g]
            a.texto(f"A{linha}", agregado, NEGRITO, MODULO)
            a.texto(f"B{linha}", NOMES[agregado], NEGRITO, MODULO)
            for lado, calc in (("antes", calc_antes), ("depois", calc_depois)):
                col = COLUNAS[lado][3]
                soma = "SUM(" + ",".join(f"{col}{p}" for p in partes) + ")" if partes else "0"
                a.formula(f"{col}{linha}", soma, calc.modulos[agregado], fonte=NEGRITO).fill = MODULO
            a.formula(f"K{linha}", f"J{linha}-F{linha}", calc_depois.modulos[agregado] - calc_antes.modulos[agregado]).fill = MODULO
            linha += 1

    linha += 1
    sub = linha
    a.texto(f"B{sub}", "Custo por empregado antes dos tributos", NEGRITO)
    for lado, calc in (("antes", calc_antes), ("depois", calc_depois)):
        col = COLUNAS[lado][3]
        a.formula(f"{col}{sub}", "+".join(f"{col}{onde[m]}" for m in ("M1", "M2", "M3", "M4", "M5", "M6.CL")), calc.custo_sem_tributos, fonte=NEGRITO)
    linha += 1
    primeira_aliquota = linha
    for tributo in antes.tributos:
        a.texto(f"A{linha}", "Tributo")
        a.texto(f"B{linha}", f"{tributo.nome} — alíquota sobre o faturamento")
        a.entrada(f"C{linha}", tributo.aliquota.valor / 100, PCT)
        a.formula(f"G{linha}", f"C{linha}", None, PCT)
        a.texto(f"N{linha}", _origem(tributo.aliquota))
        linha += 1
    soma_aliq = linha
    a.texto(f"B{soma_aliq}", "Soma das alíquotas")
    faixa = f"C{primeira_aliquota}:C{soma_aliq - 1}" if antes.tributos else None
    total_aliq = sum((t.aliquota.valor for t in antes.tributos), Decimal(0)) / 100
    a.formula(f"C{soma_aliq}", f"SUM({faixa})" if faixa else "0", total_aliq, PCT)
    a.formula(f"G{soma_aliq}", f"C{soma_aliq}", total_aliq, PCT)
    preco = linha + 1
    a.texto(f"B{preco}", "Preço por empregado, com os tributos por dentro (valor exato)")
    a.formula(f"F{preco}", f"F{sub}/(1-C{soma_aliq})", calc_antes.preco_exato)
    a.formula(f"J{preco}", f"J{sub}/(1-G{soma_aliq})", calc_depois.preco_exato)
    linha = preco + 1
    for n, tributo in enumerate(antes.tributos):
        a.texto(f"B{linha}", f"{tributo.nome} — valor")
        a.formula(f"F{linha}", f"F{preco}*C{primeira_aliquota + n}", calc_antes.tributos[n].valor)
        a.formula(f"J{linha}", f"J{preco}*G{primeira_aliquota + n}", calc_depois.tributos[n].valor)
        a.formula(f"K{linha}", f"J{linha}-F{linha}", calc_depois.tributos[n].valor - calc_antes.tributos[n].valor)
        linha += 1
    unit = linha
    a.texto(f"B{unit}", "CUSTO MENSAL POR EMPREGADO (2 casas)", NEGRITO, DESTAQUE)
    a.formula(f"F{unit}", f"ROUND(F{preco},2)", calc_antes.custo_por_empregado, fonte=NEGRITO).fill = DESTAQUE
    a.formula(f"J{unit}", f"ROUND(J{preco},2)", calc_depois.custo_por_empregado, fonte=NEGRITO).fill = DESTAQUE
    a.formula(f"K{unit}", f"J{unit}-F{unit}", comparado.acrescimo_por_empregado, fonte=NEGRITO).fill = DESTAQUE
    qtd = unit + 1
    a.texto(f"B{qtd}", "Quantidade de empregados")
    a.entrada(f"F{qtd}", int(antes.quantidade.valor), "0")
    a.formula(f"J{qtd}", f"F{qtd}", Decimal(comparado.quantidade), "0")
    a.texto(f"N{qtd}", _origem(antes.quantidade))
    posto = qtd + 1
    a.texto(f"B{posto}", "CUSTO MENSAL DO POSTO", NEGRITO, DESTAQUE)
    a.formula(f"F{posto}", f"F{unit}*F{qtd}", calc_antes.custo_mensal, fonte=NEGRITO).fill = DESTAQUE
    a.formula(f"J{posto}", f"J{unit}*J{qtd}", calc_depois.custo_mensal, fonte=NEGRITO).fill = DESTAQUE
    a.formula(f"K{posto}", f"J{posto}-F{posto}", comparado.acrescimo_mensal, fonte=NEGRITO).fill = DESTAQUE

    for coluna, largura in zip("ABCDEFGHIJKLMNO", (9, 46, 11, 14, 10, 15, 11, 14, 10, 15, 13, 18, 26, 60, 60), strict=True):
        ws.column_dimensions[coluna].width = largura
    ws.freeze_panes = "C6"
    ws.protection.sheet = True  # sem senha: protege contra alteração acidental das fórmulas
    return {
        "funcao": antes.funcao,
        "qtd": _ref(ws.title, f"F{qtd}"),
        "unit_antes": _ref(ws.title, f"F{unit}"),
        "unit_depois": _ref(ws.title, f"J{unit}"),
        "posto_antes": _ref(ws.title, f"F{posto}"),
        "posto_depois": _ref(ws.title, f"J{posto}"),
    }


def _valor_da_memoria(linha: LinhaMemoria):
    if isinstance(linha.valor, date):
        return linha.valor, "DD/MM/YYYY"
    if linha.unidade is Unidade.REAIS:
        return float(linha.valor), '#,##0.00####'
    if linha.unidade is Unidade.PERCENTUAL:
        return float(linha.valor), '0.00####"%"'
    return float(linha.valor), "General"


def _montar_repactuacao(dossie: Dossie) -> tuple[Workbook, Esperados]:
    r = dossie.resultado
    esperados: Esperados = {}
    wb = Workbook()
    resumo = wb.active
    resumo.title = "Resumo"

    refs = [
        _aba_do_posto(wb, dossie, antes, depois, calc_antes, calc_depois, comparado, esperados)
        for antes, depois, calc_antes, calc_depois, comparado in zip(
            dossie.entrada["postos"], dossie.postos_depois, r.planilha_antes.postos, r.planilha_depois.postos, r.postos, strict=True
        )
    ]

    # ---- Comparativo proposta × nova
    comp = wb.create_sheet("Comparativo")
    c = _Aba(comp, esperados)
    c.texto("A1", "Comparativo: planilha da proposta × planilha repactuada", TITULO)
    titulos = ["Posto", "Função", "Qtd", "Por empregado (proposta)", "Por empregado (repactuado)", "Acréscimo por empregado",
               "Mensal (proposta)", "Mensal (repactuado)", "Acréscimo mensal"]  # fmt: skip
    for i, titulo in enumerate(titulos, start=1):
        celula = comp.cell(row=3, column=i, value=titulo)
        celula.font, celula.fill, celula.border = NEGRITO, CABECALHO, BORDA
        celula.alignment = Alignment(wrap_text=True, horizontal="center")
    for n, (ref, posto) in enumerate(zip(refs, r.postos, strict=True), start=4):
        c.texto(f"A{n}", posto.identificador)
        c.texto(f"B{n}", posto.funcao)
        c.formula(f"C{n}", ref["qtd"], Decimal(posto.quantidade), "0")
        c.formula(f"D{n}", ref["unit_antes"], posto.custo_por_empregado_antes)
        c.formula(f"E{n}", ref["unit_depois"], posto.custo_por_empregado_depois)
        c.formula(f"F{n}", f"E{n}-D{n}", posto.acrescimo_por_empregado)
        c.formula(f"G{n}", ref["posto_antes"], posto.custo_por_empregado_antes * posto.quantidade)
        c.formula(f"H{n}", ref["posto_depois"], posto.custo_por_empregado_depois * posto.quantidade)
        c.formula(f"I{n}", f"H{n}-G{n}", posto.acrescimo_mensal)
    fim = 3 + len(refs)
    total = fim + 1
    c.texto(f"B{total}", "TOTAL DO CONTRATO", NEGRITO, DESTAQUE)
    for coluna, esperado in (("G", r.planilha_antes.total_mensal), ("H", r.planilha_depois.total_mensal), ("I", r.acrescimo_mensal)):
        c.formula(f"{coluna}{total}", f"SUM({coluna}4:{coluna}{fim})", esperado, fonte=NEGRITO).fill = DESTAQUE
    for coluna, largura in zip("ABCDEFGHI", (8, 40, 7, 18, 18, 18, 18, 18, 18), strict=True):
        comp.column_dimensions[coluna].width = largura
    comp.protection.sheet = True

    # ---- Resumo
    s = abrir_resumo(wb, dossie, esperados, "Todos os valores desta aba são fórmulas sobre as abas dos postos.")
    linhas = [
        ("Valor mensal vigente", _ref("Comparativo", f"G{total}"), r.planilha_antes.total_mensal, REAIS),
        ("Valor mensal repactuado", _ref("Comparativo", f"H{total}"), r.planilha_depois.total_mensal, REAIS),
        ("Acréscimo mensal", "B6-B5", r.acrescimo_mensal, REAIS),
        ("Acréscimo anual", "B7*12", r.acrescimo_anual, REAIS),
        ("Percentual de repactuação", "B7/B5", r.percentual / 100, PCT),
    ]
    for n, (rotulo, formula, esperado, formato) in enumerate(linhas, start=5):
        s.texto(f"A{n}", rotulo, NEGRITO if "Acréscimo" in rotulo else None)
        s.formula(f"B{n}", formula, esperado, formato, fonte=NEGRITO if "Acréscimo" in rotulo else None)
    s.texto("A10", "Data-base da CCT nova (início dos efeitos)")
    s.entrada("B10", r.data_base_cct, "DD/MM/YYYY")
    s.texto("C10", dossie.entrada["data_base_cct"].origem.descrever())
    s.texto("A11", "Data provável do aditivo")
    s.entrada("B11", r.data_provavel_aditivo, "DD/MM/YYYY")
    s.texto("C11", dossie.entrada["data_provavel_aditivo"].origem.descrever())
    s.texto("A12", "Meses retroativos (meses completos + dias ÷ 30)")
    s.entrada("B12", r.meses_retroativos, "0.00##")
    s.texto("C12", "calculado pelo motor a partir das duas datas acima — memória de cálculo: RETRO_MESES")
    s.texto("A13", "Retroativo", NEGRITO)
    s.formula("B13", "ROUND(B7*B12,2)", r.retroativo, fonte=NEGRITO)
    return _fechar(wb, dossie, esperados)


def cabecalho(ws: Worksheet, linha: int, titulos: list[str], altura: int | None = 32) -> None:
    for i, titulo in enumerate(titulos, start=1):
        celula = ws.cell(row=linha, column=i, value=titulo)
        celula.font, celula.fill, celula.border = NEGRITO, CABECALHO, BORDA
        celula.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
    if altura:
        ws.row_dimensions[linha].height = altura


def _fechar(wb: Workbook, dossie: Dossie, esperados: Esperados) -> tuple[Workbook, Esperados]:
    """A aba de memória (valores do motor, cada linha com a origem), a ordem das abas e as
    propriedades do arquivo: igual em todos os produtos."""
    mem = wb.create_sheet("Memória de Cálculo")
    for i, titulo in enumerate(["Código", "Descrição", "Valor", "Unidade", "Origem"], start=1):
        celula = mem.cell(row=1, column=i, value=titulo)
        celula.font, celula.fill = NEGRITO, CABECALHO
    for n, linha in enumerate(dossie.resultado.memoria, start=2):
        valor, formato = _valor_da_memoria(linha)
        mem.cell(row=n, column=1, value=linha.codigo)
        mem.cell(row=n, column=2, value=linha.descricao)
        celula = mem.cell(row=n, column=3, value=valor)
        celula.number_format = formato
        mem.cell(row=n, column=4, value=linha.unidade.value)
        mem.cell(row=n, column=5, value=linha.origem.descrever())
    for coluna, largura in zip("ABCDE", (30, 62, 18, 10, 110), strict=True):
        mem.column_dimensions[coluna].width = largura
    mem.freeze_panes = "A2"
    mem.protection.sheet = True

    wb.move_sheet("Resumo", offset=-len(wb.sheetnames))
    wb.properties.creator = IDENTIDADE
    wb.properties.title = f"{dossie.titulo} — {dossie.contrato_rotulo}"
    return wb, esperados


def abrir_resumo(wb: Workbook, dossie: Dossie, esperados: Esperados, nota: str) -> _Aba:
    """A aba Resumo começa igual em todos os produtos: título, cliente e de onde vêm os valores."""
    resumo = wb["Resumo"]
    s = _Aba(resumo, esperados)
    s.texto("A1", f"{dossie.titulo} — {dossie.contrato_rotulo}", TITULO)
    s.texto("A2", f"{dossie.caso.cliente.razao_social} · elaborado por {IDENTIDADE}" + (" · MINUTA, sem aprovação" if dossie.minuta else ""))
    s.texto("A3", nota)
    resumo.column_dimensions["A"].width = 48
    resumo.column_dimensions["B"].width = 20
    resumo.column_dimensions["C"].width = 90
    resumo.protection.sheet = True
    return s


def montar(dossie: Dossie) -> tuple[Workbook, Esperados]:
    """A planilha do produto do caso e, para cada célula de fórmula, o valor do motor."""
    if dossie.modulo.sufixo == "6x1":
        from app.entregaveis import xlsx_6x1

        return xlsx_6x1.montar(dossie)
    if dossie.modulo.sufixo == "tributario":
        from app.entregaveis import xlsx_tributario

        return xlsx_tributario.montar(dossie)
    if dossie.modulo.sufixo == "reajuste":
        from app.entregaveis import xlsx_reajuste

        return xlsx_reajuste.montar(dossie)
    return _montar_repactuacao(dossie)


def gerar(dossie: Dossie) -> bytes:
    wb, _ = montar(dossie)
    saida = io.BytesIO()
    wb.save(saida)
    return saida.getvalue()
