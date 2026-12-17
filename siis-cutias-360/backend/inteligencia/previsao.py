"""Inteligência preditiva simples e explicável. Toda previsão sai como FAIXA, com o erro medido
em back-test (previsões passadas comparadas com o que aconteceu)."""
from __future__ import annotations

import json
import statistics as st
from datetime import date, timedelta

import yaml

from app import config
from etl import reais as R

HOJE = date.fromisoformat(config.DATA_REFERENCIA)


def _prever(valores: list[float], h: int) -> list[tuple[float, float, float]]:
    """Média dos últimos 6 meses ajustada pela tendência dos últimos 12; faixa = ±1,64 DP dos resíduos (~90%)."""
    base = valores[-12:]
    nivel = st.mean(valores[-6:])
    tend = (st.mean(base[-6:]) - st.mean(base[:6])) / 6 if len(base) >= 12 else 0
    resid = [v - st.mean(base) for v in base]
    dp = st.pstdev(resid) if len(resid) > 1 else nivel * 0.2
    return [(max(0, nivel + tend * (i + 1)), max(0, nivel + tend * (i + 1) - 1.64 * dp), nivel + tend * (i + 1) + 1.64 * dp) for i in range(h)]


def backtest(valores: list[float], janelas: int = 6) -> float | None:
    erros = []
    for k in range(janelas, 0, -1):
        hist, real = valores[:-k], valores[-k]
        if len(hist) < 12 or not real:
            continue
        prev = _prever(hist, 1)[0][0]
        erros.append(abs(prev - real) / real)
    return round(st.mean(erros) * 100, 1) if erros else None


def _proximos(comp: str, h: int) -> list[str]:
    a, m = map(int, comp.split("-"))
    out = []
    for _ in range(h):
        m += 1
        if m > 12:
            a, m = a + 1, 1
        out.append(f"{a}-{m:02d}")
    return out


def serie_prevista(pontos: list[dict], h: int = 6) -> dict:
    valores = [p["valor"] for p in pontos]
    prev = _prever(valores, h)
    comps = _proximos(pontos[-1]["periodo"], h)
    return {"historico": pontos, "previsao": [{"periodo": c, "valor": round(v), "min": round(lo), "max": round(hi)}
                                             for c, (v, lo, hi) in zip(comps, prev)],
            "erro_medio_pct": backtest(valores), "metodo": "Média móvel de 6 meses + tendência de 12 meses; faixa de ~90%"}


def atendimentos() -> dict:
    pts = [{"periodo": r["competencia"], "valor": r["quantidade"]} for r in R.producao_aps() if r["tipo"] == "Atendimento Individual"]
    out = serie_prevista(pts[-36:])
    out["fonte"] = R.fonte("aps/sisab_producao_mensal_por_tipo_cutias.csv")
    return out


def repasses_fns() -> dict:
    m = R.fns_mensal()
    pts = [{"periodo": k, "valor": v} for k, v in m.items() if k < HOJE.strftime("%Y-%m")]
    out = serie_prevista(pts[-36:])
    out["fonte"] = R.fonte("fns/fns_repasses_cutias_mensal_long.csv")
    return out


def aplicacao_saude() -> dict:
    """Projeta o fechamento do ano a partir do 5º bimestre, usando a razão histórica 6º/5º bimestre do próprio município."""
    por = {}
    for r in R.ler("siops/siops_indicadores_cutias.csv"):
        if r["codigo"] == "3.2":
            v = R._num(r["valor"])
            if v:
                por.setdefault(int(r["ano"]), {})[r["periodo"][:1]] = v
    razoes = [d["6"] / d["5"] for a, d in por.items() if "5" in d and "6" in d and a < HOJE.year]
    atual = por.get(HOJE.year, {}).get("5")
    if not atual:
        return {}
    if razoes:
        r_med, r_min, r_max = st.median(razoes), min(razoes), max(razoes)
    else:
        r_med = r_min = r_max = 1.0
    return {"ano": HOJE.year, "acumulado_5bim": atual, "projecao": round(atual * r_med, 2),
            "min": round(atual * r_min, 2), "max": round(atual * r_max, 2), "minimo_legal": 15.0,
            "anos_usados": len(razoes), "anos_queda": sum(1 for x in razoes if x < 1),
            "metodo": "Valor do 5º bimestre × razão histórica (6º ÷ 5º bimestre) de Cutias",
            "fonte": R.fonte("siops/siops_indicadores_cutias.csv")}


def nascimentos_proximo_ano() -> dict:
    nv = R.nascidos_ano()
    ult = [v for a, v in nv.items() if a < HOJE.year][-5:]
    m, dp = st.mean(ult), st.pstdev(ult)
    return {"ano": HOJE.year + 1, "valor": round(m), "min": round(m - 1.64 * dp), "max": round(m + 1.64 * dp),
            "metodo": "Média e variação dos últimos 5 anos fechados", "fonte": R.fonte("sinasc/nascidos_vivos_total_ano.csv")}


def compras_antecipadas(con) -> list[dict]:
    """Ponto de pedido = consumo diário × (prazo da modalidade + estoque de segurança). Dados de estoque: DEMONSTRAÇÃO."""
    par = yaml.safe_load((config.PARAMETROS / "compras.yaml").read_text(encoding="utf-8"))
    prazo = par["prazo_por_modalidade_dias"]["pregao_eletronico"]
    seg = par["estoque_seguranca_dias"]
    out = []
    for e in con.execute("SELECT * FROM demo_estoque").fetchall():
        e = dict(e)
        serie = json.loads(e["consumo_mensal"])
        prev = _prever(serie, 6)
        mensal = prev[0][0] or 0.0001
        diario = mensal / 30
        cobertura = round(e["saldo"] / diario) if diario else None
        ponto = round(diario * (prazo + seg))
        dias_validade = (date.fromisoformat(e["validade_lote_proximo"]) - HOJE).days
        perda = max(0, round(e["qtd_lote_proximo"] - diario * dias_validade)) if dias_validade < 120 else 0
        sug = {n: max(0, round(mensal * n - e["saldo"] + ponto)) for n in par["horizonte_compra_meses"]}
        situacao = "ruptura iminente" if cobertura is not None and cobertura < 30 else (
            "pedir agora" if e["saldo"] <= ponto else ("risco de vencimento" if perda else "ok"))
        out.append({"item": e["item"], "unidade": e["unidade"], "saldo": e["saldo"], "consumo_mensal_previsto": round(mensal),
                    "faixa_consumo": [round(prev[0][1]), round(prev[0][2])], "cobertura_dias": cobertura, "ponto_pedido": ponto,
                    "validade_lote": e["validade_lote_proximo"], "dias_para_vencer": dias_validade, "perda_estimada": perda,
                    "sugestao_compra": sug, "preco_ref": e["preco_ref_mediana"], "origem": e["origem"],
                    "valor_sugestao_6m": round(sug[6] * e["preco_ref_mediana"], 2) if e["preco_ref_mediana"] else None,
                    "situacao": situacao, "prazo_modalidade_dias": prazo})
    ordem = {"ruptura iminente": 0, "pedir agora": 1, "risco de vencimento": 2, "ok": 3}
    return sorted(out, key=lambda x: ordem[x["situacao"]])
