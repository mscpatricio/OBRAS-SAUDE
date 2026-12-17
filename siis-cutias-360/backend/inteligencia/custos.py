"""M4 Pessoas e Produtividade e M5 Custos, Frota e TFD.

O que é REAL: despesa liquidada em saúde (Siconfi/RREO), atendimentos registrados no SISAB,
vínculos do CNES. O que é FICTÍCIO (demonstração): consumo da frota, viagens de TFD, custo
da folha. Os parâmetros ficam em parametros/custos.yaml (regra 11)."""
from __future__ import annotations

import statistics
from collections import defaultdict

import yaml

from app import config, db
from etl import reais as R


def parametros() -> dict:
    return yaml.safe_load((config.PARAMETROS / "custos.yaml").read_text(encoding="utf-8"))


# ------------------------------------------------------------------ M5: gasto real
def gasto_saude_real() -> dict | None:
    """Despesa liquidada no 6º bimestre (ano fechado): a função Saúde ÷ habitantes e a subfunção
    Atenção Básica ÷ atendimentos registrados na APS no mesmo ano."""
    desp, ab = {}, {}
    for r in R.ler("siops/siconfi_rreo_anexo02_funcao_saude_cutias.csv"):
        if r["coluna"].startswith("DESPESAS LIQUIDADAS") and r["bimestre"] == "6":
            if r["conta"] == "Saúde":
                desp[int(r["exercicio"])] = (float(r["valor"]), int(r["populacao_siconfi"]))
            elif r["conta"] == "Atenção Básica":
                ab[int(r["exercicio"])] = float(r["valor"])
    if not desp:
        return None
    ano = max(desp)
    valor, pop = desp[ano]
    prod = defaultdict(int)
    meses = set()
    for r in R.ler("aps/sisab_producao_mensal_por_tipo_cutias.csv"):
        if r["competencia"].startswith(str(ano)):
            prod[r["tipo_producao"]] += int(r["quantidade"])
            meses.add(r["competencia"])
    atend = prod.get("Atendimento Individual", 0) + prod.get("Atendimento Odontológico", 0)
    aten_basica = ab.get(ano)
    return {"ano": ano, "despesa_liquidada": valor, "populacao_siconfi": pop, "despesa_atencao_basica": aten_basica,
            "por_habitante": round(valor / pop, 2) if pop else None,
            "atendimentos_aps": atend, "meses_producao": len(meses),
            "por_atendimento_aps": round(aten_basica / atend, 2) if atend and aten_basica else None,
            "producao": dict(prod),
            "nota": ("O valor por habitante usa toda a função Saúde. O valor por atendimento usa só a subfunção Atenção Básica, "
                     "que também paga visitas, vacinação e ações coletivas; por isso é uma ordem de grandeza, não o custo de uma consulta."),
            "fontes": [R.fonte("siops/siconfi_rreo_anexo02_funcao_saude_cutias.csv", f"RREO, Anexo 2, função Saúde e subfunção Atenção Básica, {ano}, 6º bimestre"),
                       R.fonte("aps/sisab_producao_mensal_por_tipo_cutias.csv", "Atendimentos individuais + odontológicos")]}


# ------------------------------------------------------------------ M5: frota (fictícia)
def frota(con) -> dict:
    p = parametros()["frota"]
    veic = db.linhas(con, "SELECT * FROM demo_frota_veiculo ORDER BY id")
    out = []
    for v in veic:
        meses = db.linhas(con, "SELECT competencia, litros, uso FROM demo_frota_mes WHERE veiculo_id=? ORDER BY competencia", (v["id"],))
        for m in meses:
            m["taxa"] = round(m["litros"] / m["uso"], 4) if m["uso"] else None
        base = [m["taxa"] for m in meses[-(p["meses_base"] + 1):-1] if m["taxa"]]
        media = statistics.mean(base)
        dp = statistics.stdev(base)
        lim = media + p["desvios"] * dp
        for m in meses:
            m["fora"] = bool(m["taxa"] and m["taxa"] > lim)
        ult = meses[-1]
        preco = p["preco_litro"][v["combustivel"]]
        excesso_l = max(0.0, ult["litros"] - media * ult["uso"]) if ult["fora"] else 0.0
        out.append({**v, "meses": meses, "media": round(media, 4), "desvio": round(dp, 4), "limite": round(lim, 4),
                    "ultimo": ult, "fora_do_padrao": ult["fora"],
                    "variacao_pct": round((ult["taxa"] / media - 1) * 100, 1),
                    "excesso_litros": round(excesso_l, 1), "excesso_reais": round(excesso_l * preco, 2),
                    "gasto_12m": round(sum(m["litros"] for m in meses[-12:]) * preco, 2)})
    return {"veiculos": out, "parametros": p, "demonstracao": True,
            "metodo": f"Diagrama de controle: média e desvio-padrão do consumo nos {p['meses_base']} meses anteriores; "
                      f"fora do padrão acima de média + {p['desvios']} desvios-padrão."}


# ------------------------------------------------------------------ M5: TFD (fictício)
def tfd(con) -> dict:
    p = parametros()["tfd"]
    linhas = db.linhas(con, "SELECT * FROM demo_tfd_mes ORDER BY competencia")
    meses = sorted({l["competencia"] for l in linhas})
    ult12 = set(meses[-12:])
    por_esp: dict[str, dict] = defaultdict(lambda: {"viagens": 0, "custo": 0.0})
    por_mes: dict[str, dict] = defaultdict(lambda: {"viagens": 0, "custo": 0.0})
    for l in linhas:
        c = l["viagens"] * p["custo_viagem"][l["destino"]]
        por_mes[l["competencia"]]["viagens"] += l["viagens"]
        por_mes[l["competencia"]]["custo"] += c
        if l["competencia"] in ult12:
            por_esp[l["especialidade"]]["viagens"] += l["viagens"]
            por_esp[l["especialidade"]]["custo"] += c
    total_v = sum(x["viagens"] for x in por_esp.values())
    total_c = sum(x["custo"] for x in por_esp.values())
    esp = sorted(({"especialidade": k, "viagens": v["viagens"], "custo": round(v["custo"], 2),
                   "fracao": round(v["viagens"] / total_v, 3)} for k, v in por_esp.items()), key=lambda x: -x["viagens"])
    return {"especialidades": esp, "total_viagens_12m": total_v, "total_custo_12m": round(total_c, 2),
            "serie": [{"periodo": m, "viagens": por_mes[m]["viagens"], "custo": round(por_mes[m]["custo"], 2)} for m in meses],
            "concentrada": [e for e in esp if e["fracao"] > p["limite_concentracao"]],
            "parametros": p, "demonstracao": True}


# ------------------------------------------------------------------ M4: pessoas (real × real, folha fictícia)
CBO_CATEGORIA = {  # CBO do CNES → categoria do SISAB
    "225142": "Médico", "225125": "Médico", "225170": "Médico",
    "223505": "Enfermeiro", "223565": "Enfermeiro",
    "223293": "Cirurgião-dentista", "223208": "Cirurgião-dentista",
}


def pessoas(con=None) -> dict:
    p = parametros()["pessoas"]
    vinc = defaultdict(int)
    for r in R.ler("cnes/profissionais_por_cbo_total.csv"):
        cat = CBO_CATEGORIA.get(r["cbo"])
        if cat:
            vinc[cat] += int(r["vinculos"])
    # produção: atendimentos individuais por categoria (SISAB) e odontológicos (dentistas)
    anos = sorted({r["competencia"][:4] for r in R.ler("aps/sisab_atend_individual_mensal_por_categoria_cutias.csv")})
    ano = max(a for a in anos if a < str(config.DATA_REFERENCIA[:4]))
    prod = defaultdict(int)
    meses = set()
    for r in R.ler("aps/sisab_atend_individual_mensal_por_categoria_cutias.csv"):
        if r["competencia"].startswith(ano):
            meses.add(r["competencia"])
            if r["categoria_profissional"] in ("Médico", "Enfermeiro"):
                prod[r["categoria_profissional"]] += int(r["quantidade"] or 0)
    for r in R.ler("aps/sisab_producao_mensal_por_tipo_cutias.csv"):
        if r["competencia"].startswith(ano) and r["tipo_producao"] == "Atendimento Odontológico":
            prod["Cirurgião-dentista"] += int(r["quantidade"])
    nm = len(meses) or 12
    cats = []
    for cat in ("Médico", "Enfermeiro", "Cirurgião-dentista"):
        v = vinc.get(cat, 0)
        por_mes = round(prod[cat] / v / nm, 1) if v else None
        custo_mes = p["custo_mensal"].get(cat)
        cats.append({"categoria": cat, "vinculos_cnes": v, "atendimentos_ano": prod[cat],
                     "por_vinculo_mes": por_mes,
                     "possivel_sub_registro": por_mes is not None and por_mes < p["gatilho_sub_registro_mes"],
                     "custo_mensal_demo": custo_mes,
                     "custo_por_atendimento_demo": round(custo_mes * v * nm / prod[cat], 2) if prod[cat] and custo_mes else None})
    return {"ano": ano, "meses": nm, "categorias": cats, "parametros": p,
            "nota": ("Vínculos são cadastros no CNES de hoje (uma pessoa pode ter mais de um vínculo); a produção é a do ano "
                     f"{ano} no SISAB. Atendimento individual do SISAB conta só médicos e enfermeiros; dentistas aparecem no atendimento odontológico. "
                     "Técnicos e ACS registram procedimentos e visitas, que não entram nesta conta."),
            "fontes": [R.fonte("cnes/profissionais_por_cbo_total.csv", "Vínculos por ocupação (CBO)"),
                       R.fonte("aps/sisab_atend_individual_mensal_por_categoria_cutias.csv"),
                       R.fonte("aps/sisab_producao_mensal_por_tipo_cutias.csv", "Atendimento odontológico")]}
