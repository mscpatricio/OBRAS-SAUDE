"""Central de Relatórios, Boletins e Mapas (.docx).
Padrão de documento oficial: capa institucional, texto justificado, tabelas e gráficos com fonte
e data, marca "MINUTA – REVISAR". Os números vêm do motor de indicadores (regra 4)."""
from __future__ import annotations

import io
from datetime import date

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt, RGBColor

from app import config
from etl import reais as R
from inteligencia import indicadores as I
from inteligencia import previsao as P

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
except Exception:  # gráficos são opcionais
    plt = None

HOJE = date.fromisoformat(config.DATA_REFERENCIA)
TINTA = RGBColor(0x1F, 0x2A, 0x22)
VERDE = RGBColor(0x15, 0x7A, 0x28)  # verde da marca da Prefeitura
CINZA = RGBColor(0x5B, 0x64, 0x70)
VERMELHO = RGBColor(0x9F, 0x1D, 0x1D)

CATALOGO = {
    "resumo_gestor": {"nome": "Resumo do Gestor", "periodicidade": "Semanal", "modulos": ["BASE"], "descricao": "Uma página com os alertas da semana e os números-chave."},
    "boletim_epidemiologico": {"nome": "Boletim Epidemiológico", "periodicidade": "Mensal", "modulos": ["M1"], "descricao": "Nascimentos, óbitos, vacinação, agravos e malária regional."},
    "prestacao_contas": {"nome": "Minuta – Situação da Prestação de Contas (base do RDQA)", "periodicidade": "Quadrimestral", "modulos": ["M6"], "descricao": "Aplicação mínima, repasses federais e instrumentos vencidos."},
    "financiamento_aps": {"nome": "Relatório do Financiamento da APS", "periodicidade": "Quadrimestral", "modulos": ["M2"], "descricao": "Indicadores de qualidade, classificação e repasses da APS."},
    "compras": {"nome": "Plano de Compras Antecipadas e Preços de Referência", "periodicidade": "Mensal", "modulos": ["M3", "M9"], "descricao": "Itens a comprar, valores pela mediana regional e preços acima da referência."},
}


def _fmt(v, casas=0):
    if v is None:
        return "–"
    return f"{v:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _doc(titulo: str, subtitulo: str) -> Document:
    d = Document()
    st = d.styles["Normal"]
    st.font.name = "Calibri"
    st.font.size = Pt(11)
    st.font.color.rgb = TINTA
    for nome in ("Title", "Heading 1", "Heading 2"):
        d.styles[nome].font.color.rgb = VERDE
    for s in d.sections:
        s.left_margin = s.right_margin = Cm(2.5)
        s.top_margin = s.bottom_margin = Cm(2)
        h = s.header.paragraphs[0]
        h.text = "MINUTA – REVISAR  ·  SIIS Cutias 360  ·  " + ("DEMONSTRAÇÃO" if config.MODO_DEMO else "")
        h.runs[0].font.size = Pt(8)
        h.runs[0].font.color.rgb = VERMELHO
        f = s.footer.paragraphs[0]
        f.text = f"Gerado em {HOJE.strftime('%d/%m/%Y')} pelo SIIS Cutias 360. Números com fonte e data de extração; revisão humana obrigatória antes de divulgar."
        f.runs[0].font.size = Pt(8)
        f.runs[0].font.color.rgb = CINZA
    p = d.add_paragraph()
    r = p.add_run("PREFEITURA MUNICIPAL DE CUTIAS – AP\nSecretaria Municipal de Saúde")
    r.bold = True
    r.font.size = Pt(12)
    p = d.add_paragraph()
    r = p.add_run(titulo)
    r.bold = True
    r.font.size = Pt(20)
    p = d.add_paragraph()
    r = p.add_run(subtitulo)
    r.font.color.rgb = CINZA
    return d


def _par(d, texto, negrito=False):
    p = d.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    r = p.add_run(texto)
    r.bold = negrito
    return p


def _titulo(d, texto):
    p = d.add_paragraph()
    r = p.add_run(texto)
    r.bold = True
    r.font.size = Pt(13)


def _tabela(d, cab, linhas, fonte=None):
    t = d.add_table(rows=1, cols=len(cab))
    t.style = "Light Grid Accent 1"
    for i, c in enumerate(cab):
        t.rows[0].cells[i].text = c
    for ln in linhas:
        cells = t.add_row().cells
        for i, v in enumerate(ln):
            cells[i].text = str(v)
    if fonte:
        _fonte(d, fonte)


def _fonte(d, f):
    p = d.add_paragraph()
    r = p.add_run(f"Fonte: {f['orgao']} ({f['arquivo']}), extraído em {f['data_extracao']}. {f.get('observacao', '')}")
    r.italic = True
    r.font.size = Pt(8)
    r.font.color.rgb = CINZA


def _grafico(d, series: dict[str, list[tuple]], titulo: str, meta=None, sufixo=""):
    if plt is None:
        return
    fig, ax = plt.subplots(figsize=(6.4, 2.6), dpi=150)
    cores = ["#157a28", "#017cbf", "#9a7a1c", "#6b6f66"]  # paleta de Cutias (docs/identidade_visual.md)
    for (nome, pts), c in zip(series.items(), cores):
        ax.plot([p[0] for p in pts], [p[1] for p in pts], marker="o", ms=3, lw=1.6, color=c, label=nome)
    if meta is not None:
        ax.axhline(meta, color="#9f1d1d", lw=1, ls="--", label=f"Meta {meta}{sufixo}")
    ax.set_title(titulo, fontsize=9, loc="left")
    ax.tick_params(labelsize=7)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", lw=0.4, alpha=0.5)
    if len(series) > 1 or meta is not None:
        ax.legend(fontsize=7, frameon=False)
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    plt.close(fig)
    buf.seek(0)
    d.add_picture(buf, width=Cm(16))


def _salvar(d) -> bytes:
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


# ------------------------------------------------------------------ relatórios
def resumo_gestor(ctx) -> bytes:
    d = _doc("Resumo do Gestor", f"Semana de {HOJE.strftime('%d/%m/%Y')}")
    _par(d, ctx["resumo"]["texto"])
    _titulo(d, "Alertas prioritários")
    _tabela(d, ["Prioridade", "Alerta", "Recomendação"],
            [[{1: "Alta", 2: "Média", 3: "Baixa"}[a["prioridade"]], a["titulo"],
              a["recomendacao"]["opcoes"][a["recomendacao"]["recomendada"]]["titulo"]] for a in ctx["alertas"][:6]])
    _titulo(d, "Números-chave")
    linhas = []
    for c in ["POP_CENSO2022", "APS_COBERTURA", "COFIN_QUALIDADE", "FIN_ASPS", "FNS_TOTAL", "PLAN_PENDENTES"]:
        i = ctx["indicadores"].get(c)
        if i:
            v = i["atual"]["valor"]
            linhas.append([i["nome"], _fmt(v, 2 if isinstance(v, float) and v < 100 else 0) if not isinstance(v, str) else v,
                           i["unidade"], i["atual"]["periodo"], i["fonte"]["orgao"]])
    _tabela(d, ["Indicador", "Valor", "Unidade", "Período", "Fonte"], linhas)
    return _salvar(d)


def boletim_epidemiologico(ctx) -> bytes:
    d = _doc("Boletim Epidemiológico", f"Cutias – AP · dados públicos extraídos em {R.DATA_EXTRACAO}")
    nv = I.calcular("NV_7CONS")
    _titulo(d, "1. Nascimentos")
    tot = R.nascidos_ano()
    _par(d, f"Em {max(a for a in tot if a < HOJE.year)} nasceram {_fmt(tot[max(a for a in tot if a < HOJE.year)])} bebês de mães residentes. "
            f"{_fmt(nv['atual']['valor'], 1)}% tiveram 7 ou mais consultas de pré-natal e "
            f"{_fmt(I.calcular('NV_MAE_ADOLESC')['atual']['valor'], 1)}% eram filhos de mães adolescentes. Os dados de {HOJE.year} são preliminares.")
    _grafico(d, {"Nascidos vivos": [(str(a), v) for a, v in tot.items()]}, "Nascidos vivos de mães residentes")
    _fonte(d, R.fonte("sinasc/nascidos_vivos_total_ano.csv", "2026 preliminar"))
    _titulo(d, "2. Óbitos")
    ob = R.obitos_resumo()
    linhas = [[a, _fmt(ob["obitos_totais_residentes"].get(a)), _fmt(ob["obitos_infantis_menores_1_ano"].get(a))]
              for a in sorted(ob["obitos_totais_residentes"]) if a >= 2019]
    _tabela(d, ["Ano", "Óbitos de residentes", "Óbitos infantis"], linhas, R.fonte("sim/obitos_resumo_anual.csv", "2026 preliminar"))
    _titulo(d, "3. Vacinação")
    vac = {c: I.calcular(c) for c in ("VAC_PENTA", "VAC_POLIO", "VAC_BCG", "VAC_TRIPLICE")}
    _grafico(d, {v["nome"].split("– ")[-1]: [(p["periodo"], p["valor"]) for p in v["serie"]] for v in vac.values()},
             "Cobertura vacinal (%) – último ano publicado no TabNet: 2022", meta=95, sufixo="%")
    _par(d, "As coberturas caíram fortemente de 2021 para 2022 e ficaram muito abaixo da meta de 95%. "
            "Os dados de 2023 em diante estão apenas no painel do Ministério da Saúde e devem ser conferidos.")
    _fonte(d, vac["VAC_PENTA"]["fonte"])
    _titulo(d, "4. Agravos notificados")
    pec = R.sinan_ano("acidentes_animais_peconhentos_por_tipo.csv")
    den = R.sinan_ano("dengue_casos_provaveis_por_classificacao.csv")
    _tabela(d, ["Ano", "Acidentes por animais peçonhentos", "Dengue (casos prováveis)"],
            [[a, _fmt(pec.get(a)), _fmt(den.get(a))] for a in range(2019, HOJE.year + 1)], R.fonte("sinan/acidentes_animais_peconhentos_por_tipo.csv"))
    _titulo(d, "5. Malária – situação regional")
    am = R.malaria_amapa(2024)[:6]
    _par(d, "Cutias não aparece na lista de áreas de risco de 2024, o que indica ausência de casos autóctones em 2022–2024. "
            "Os municípios do Amapá com mais casos em 2024 estão abaixo. A vigilância deve manter diagnóstico rápido para casos importados.")
    _tabela(d, ["Município (local provável de infecção)", "Casos autóctones 2024"], [[m["municipio"], _fmt(m["casos"])] for m in am],
            R.fonte("malaria/malaria_amapa_casos_autoctones_por_municipio_infeccao.csv"))
    return _salvar(d)


def prestacao_contas(ctx) -> bytes:
    d = _doc("Situação da Prestação de Contas", "Minuta de apoio ao RDQA – Lei Complementar 141/2012")
    asps = I.calcular("FIN_ASPS")
    p = P.aplicacao_saude()
    _titulo(d, "1. Aplicação de recursos próprios em saúde")
    _par(d, f"Até o 5º bimestre de {HOJE.year}, o município aplicou {_fmt(asps['atual']['valor'], 2)}% da receita própria em ações e serviços públicos de saúde "
            f"(mínimo legal 15%). Projeção de fechamento: {_fmt(p['projecao'], 1)}% (faixa {_fmt(p['min'], 1)}% a {_fmt(p['max'], 1)}%), "
            f"pelo método: {p['metodo'].lower()}.")
    _grafico(d, {"% aplicado": [(x["periodo"], x["valor"]) for x in asps["serie"]]}, "% da receita própria aplicada em saúde (SIOPS 3.2)", meta=15, sufixo="%")
    _fonte(d, asps["fonte"])
    _titulo(d, "2. Repasses federais (Fundo Nacional de Saúde)")
    grupos: dict[str, dict[int, float]] = {}
    for r in R.fns_por_grupo():
        if r["ano"] >= 2023:
            grupos.setdefault(r["grupo"], {})[r["ano"]] = grupos.get(r["grupo"], {}).get(r["ano"], 0) + r["valor"]
    anos = list(range(2023, HOJE.year + 1))
    _tabela(d, ["Grupo"] + [str(a) for a in anos], [[g] + [_fmt(v.get(a)) for a in anos] for g, v in sorted(grupos.items())],
            R.fonte("fns/fns_repasses_cutias_anual_por_bloco_grupo.csv", f"{HOJE.year} até {R.DATA_EXTRACAO}"))
    _titulo(d, "3. Instrumentos de planejamento com prazo vencido")
    v = I.instrumentos_vencidos()
    _tabela(d, ["Instrumento", "Exercício", "Situação no DigiSUS", "Prazo legal"],
            [[x["instrumento"], x["exercicio"], x["situacao"], date.fromisoformat(x["prazo"]).strftime("%d/%m/%Y")] for x in v],
            R.fonte("siops/digisus_instrumentos_planejamento_cutias.csv", "Prazos conforme LC 141/2012, art. 36 – conferir"))
    _par(d, "Encaminhamento sugerido: lançar os RDQA pendentes de 2026, refazer o RAG 2025 com as correções do Conselho e pactuar cronograma do passivo de 2024.")
    return _salvar(d)


def financiamento_aps(ctx) -> bytes:
    d = _doc("Financiamento da Atenção Primária", "Indicadores de qualidade e repasses")
    cof = I.calcular("COFIN_QUALIDADE")
    _par(d, f"Classificação de qualidade na última parcela ({cof['atual']['periodo']}): {cof['atual']['valor']}. "
            "As metas e faixas do novo cofinanciamento (Portaria GM/MS 3.493/2024) devem ser conferidas com a norma vigente; o histórico abaixo é do Previne Brasil, publicado no SISAB.")
    linhas = []
    for c in ["PREV_PRENATAL", "PREV_SIFILIS_HIV", "PREV_ODONTO_GEST", "PREV_CITOPATOLOGICO", "PREV_VACINA", "PREV_HIPERTENSAO", "PREV_DIABETES"]:
        i = I.calcular(c)
        linhas.append([i["nome"], f"{_fmt(i['atual']['valor'])}%", f"{_fmt(i['meta']['valor'])}%", i["atual"]["periodo"]])
    _tabela(d, ["Indicador", "Resultado", "Meta publicada", "Quadrimestre"], linhas, I.calcular("PREV_PRENATAL")["fonte"])
    fns = I.calcular("FNS_APS")
    _grafico(d, {"Atenção Primária (R$)": [(p["periodo"], p["valor"]) for p in fns["serie"]]}, "Repasses federais para a Atenção Primária (R$)")
    _fonte(d, fns["fonte"])
    return _salvar(d)


def compras(ctx) -> bytes:
    d = _doc("Plano de Compras Antecipadas", "Consumo previsto × estoque × prazo de compra, com preço de referência real")
    _par(d, "Os saldos de estoque desta minuta são DEMONSTRATIVOS (o sistema de estoque municipal ainda não está conectado). "
            "Os preços de referência são reais: mediana de compras públicas da região Norte (Compras.gov.br).")
    _tabela(d, ["Item", "Situação", "Cobertura (dias)", "Sugestão 6 meses", "Valor estimado (R$)"],
            [[e["item"], e["situacao"], _fmt(e["cobertura_dias"]), _fmt(e["sugestao_compra"][6]), _fmt(e["valor_sugestao_6m"], 2)]
             for e in ctx["compras"]], R.fonte("compras/precos_referencia_medicamentos.csv", "Saldos fictícios"))
    _titulo(d, "Itens homologados acima da referência (indício para análise)")
    _tabela(d, ["Item", "Preço pago", "Mediana nacional", "Diferença"],
            [[i["item"], _fmt(i["preco_pago"], 2), _fmt(i["referencia"], 2), f"+{_fmt(i['diferenca_pct'])}%"] for i in R.compras_precos_equipamentos()],
            R.fonte("compras/precos_praticado_vs_referencia_equipamentos.csv", "Especificações podem diferir"))
    return _salvar(d)


FUNCOES = {"resumo_gestor": resumo_gestor, "boletim_epidemiologico": boletim_epidemiologico, "prestacao_contas": prestacao_contas,
           "financiamento_aps": financiamento_aps, "compras": compras}


def ata(decisoes: list[dict], pauta: list[str]) -> bytes:
    d = _doc("Ata da Reunião da Sala de Inteligência", HOJE.strftime("%d/%m/%Y"))
    _titulo(d, "Pauta")
    for p in pauta:
        d.add_paragraph(p, style="List Bullet")
    _titulo(d, "Decisões")
    _tabela(d, ["Data", "Decisão", "Responsável"], [[x["data"], x["texto"], x["responsavel"]] for x in decisoes] or [["–", "Nenhuma decisão registrada", "–"]])
    return _salvar(d)
