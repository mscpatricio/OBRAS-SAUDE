"""Diagrama de controle dos agravos notificados (dados reais do SINAN e do SIVEP-Malária).

Para cada ano, a base são os N anos anteriores com dado disponível: limite superior = média + k × desvio-padrão
(desvio-padrão amostral). O ano corrente aparece como parcial e não é avaliado.
Parâmetros em parametros/vigilancia.yaml.
"""
from __future__ import annotations

import statistics

import yaml

from app import config
from etl import reais as R

AGRAVOS = [
    ("Dengue (prováveis)", "dengue_casos_provaveis_por_classificacao.csv"),
    ("Animais peçonhentos", "acidentes_animais_peconhentos_por_tipo.csv"),
    ("Tuberculose", "tuberculose_casos_por_tipo_entrada.csv"),
    ("Violência", "violencia_interpessoal_autoprovocada_notificacoes_por_sexo.csv"),
    ("Sífilis em gestante", "sifilis_em_gestante_casos.csv"),
    ("Sífilis congênita", "sifilis_congenita_casos.csv"),
]


def parametros() -> dict:
    return yaml.safe_load((config.PARAMETROS / "vigilancia.yaml").read_text(encoding="utf-8"))["diagrama"]


def diagrama(serie: dict[int, float | None], ano_fechado: int, p: dict | None = None) -> dict:
    p = p or parametros()
    anos = sorted(serie)
    pontos, fora = [], []
    for a in anos:
        v = serie[a]
        base = [serie[b] for b in range(a - p["anos_base"], a) if serie.get(b) is not None]
        pt = {"ano": a, "valor": v, "parcial": a > ano_fechado, "media": None, "limite": None, "fora": None, "anos_na_base": len(base)}
        if len(base) >= p["minimo_anos"] and v is not None:
            m = statistics.mean(base)
            dp = statistics.stdev(base) if len(base) > 1 else 0.0
            lim = max(m + p["desvios"] * dp, p["limite_minimo_casos"])
            pt.update(media=round(m, 2), limite=round(lim, 2))
            if a <= ano_fechado:
                pt["fora"] = v > lim
                if pt["fora"]:
                    fora.append({"ano": a, "valor": v, "limite": round(lim, 2)})
        pontos.append(pt)
    # último ano fechado com dado (a malária, por exemplo, só tem série pública até 2024)
    ultimo = next((x for x in reversed(pontos) if x["ano"] <= ano_fechado and x["valor"] is not None), None)
    if not ultimo:
        situacao = "sem dado"
    elif ultimo["fora"] is None:
        situacao = "sem base"
    else:
        situacao = "acima do esperado" if ultimo["fora"] else "dentro do esperado"
    return {"pontos": pontos, "ultimo": ultimo, "situacao": situacao, "anos_fora": fora}


def agravos(ano_ref: int) -> dict:
    p = parametros()
    ano_fechado = ano_ref - p["ano_fechado_defasagem"]
    saida = []
    for nome, arq in AGRAVOS:
        s = {a: v for a, v in R.sinan_ano(arq).items() if a >= 2010}
        saida.append({"agravo": nome, "fonte": R.fonte(f"sinan/{arq}"), **diagrama(s, ano_fechado, p)})
    mal = {r["ano"]: r["casos"] for r in R.malaria_cutias()}
    if mal:
        serie = {a: mal.get(a) for a in range(min(mal), max(mal) + 1)}
        d = diagrama(serie, ano_fechado, p)
        saida.append({"agravo": "Malária (autóctone)", "fonte": R.fonte("malaria/malaria_cutias_casos_autoctones_anual.csv",
                      "Série incompleta: 2020–2021 sem dado público; 2022–2024 inferidos como zero"), **d,
                      "nota": ("2020 e 2021 sem dado público. Os zeros de 2022 a 2024 são inferidos: Cutias não aparece na lista de "
                               "municípios em área de risco para malária do Ministério (referência 2024). O diagrama só avalia anos com base suficiente.")})
    return {"ano_avaliado": ano_fechado, "parametros": p, "agravos": saida,
            "metodo": (f"Cada ano é comparado com os {p['anos_base']} anos anteriores: fora do padrão quando passa da média "
                       f"mais {p['desvios']} desvios-padrão (mínimo de {p['limite_minimo_casos']} casos). "
                       f"Precisa de pelo menos {p['minimo_anos']} anos com dado na base.")}
