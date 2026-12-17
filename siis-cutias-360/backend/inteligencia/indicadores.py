"""Camada semântica: cada indicador nasce de uma ficha YAML (parametros/indicadores/*.yaml).
Regra 4 – "um número, uma fórmula": as telas só exibem o que este motor calcula.
A ficha diz fonte, fórmula (em texto), meta, polaridade e explicação simples; o campo
`extrator` aponta para a função abaixo que aplica a fórmula sobre os dados de origem."""
from __future__ import annotations

from datetime import date
from functools import lru_cache

import yaml

from app import config
from etl import reais as R

PASTA = config.PARAMETROS / "indicadores"
HOJE = date.fromisoformat(config.DATA_REFERENCIA)


def _serie(d: dict, fmt=lambda k: str(k)) -> list[dict]:
    return [{"periodo": fmt(k), "valor": round(v, 2) if isinstance(v, float) else v} for k, v in d.items() if v is not None]


# ------------------------------------------------------------------ extratores
def ext_pop_censo(f):
    return {"serie": _serie(R.populacao_estimada()), "atual": {"periodo": "Censo 2022", "valor": R.municipio()["censo2022"]["populacao"]},
            "fonte": R.fonte("ibge/censo2022_populacao_sexo_faixa_etaria.csv", "Série = estimativas IBGE; 2011–2021 superestimadas")}


def ext_cobertura_aps(f):
    s = [{"periodo": r["competencia"], "valor": r["cobertura"]} for r in R.cobertura_aps() if r["cobertura"] is not None]
    return {"serie": s[-24:], "fonte": R.fonte("aps/egestor_cobertura_aps_cutias.csv")}


def ext_cadastro_pop(f):
    pop = R.populacao_estimada()
    s = []
    for r in R.cadastro_individual():
        ano = int(r["competencia"][:4])
        p = pop.get(ano) or pop.get(max(pop))
        if r["cadastros"]:
            s.append({"periodo": r["competencia"], "valor": round(r["cadastros"] / p * 100, 1),
                      "numerador": r["cadastros"], "denominador": p})
    return {"serie": s, "fonte": R.fonte("aps/sisab_cadastro_individual_municipio_cutias.csv", "Denominador: estimativa IBGE do ano")}


def _producao(tipo):
    s = [{"periodo": r["competencia"], "valor": r["quantidade"]} for r in R.producao_aps() if r["tipo"] == tipo]
    return s[-24:]


def ext_atend_individual(f):
    return {"serie": _producao("Atendimento Individual"), "fonte": R.fonte("aps/sisab_producao_mensal_por_tipo_cutias.csv")}


def ext_visitas(f):
    return {"serie": _producao("Visita Domiciliar"), "fonte": R.fonte("aps/sisab_producao_mensal_por_tipo_cutias.csv")}


def ext_previne(f):
    cod = str(f["parametro"])
    s = [{"periodo": r["quadrimestre"], "valor": r["valor"]} for r in R.previne() if r["codigo"] == cod]
    meta = R.previne_metas().get(cod)
    return {"serie": s, "meta_dados": meta,
            "fonte": R.fonte("aps/sisab_indicadores_previne_cutias.csv", "Previne Brasil – 2024-Q2 em diante marcado como descontinuado no SISAB")}


def ext_cofin_classificacao(f):
    s = [{"periodo": r["parcela"], "valor": r["qualidade"]} for r in R.cofinanciamento_classificacao() if r["qualidade"] not in (None, "-")]
    return {"serie": s, "fonte": R.fonte("aps/egestor_financiamento_aps_detalhe_componentes_cutias.csv")}


def ext_fns_grupo(f):
    alvo = f["parametro"].lower()
    d: dict[int, float] = {}
    for r in R.fns_por_grupo():
        if r["grupo"].lower() == alvo:
            d[r["ano"]] = d.get(r["ano"], 0) + r["valor"]
    return {"serie": _serie(d), "fonte": R.fonte("fns/fns_repasses_cutias_anual_por_bloco_grupo.csv", "2026 até 17/12")}


def ext_fns_total(f):
    return {"serie": _serie(R.fns_total()), "fonte": R.fonte("fns/fns_repasses_cutias_total_anual.csv", "2026 até 17/12")}


def ext_vacina(f):
    s = [{"periodo": str(r["ano"]), "valor": round(r["valor"], 1)} for r in R.cobertura_vacinal() if r["categoria"] == f["parametro"]]
    return {"serie": s, "fonte": R.fonte("vacinacao/cobertura_vacinal_por_imunobiologico.csv", "TabNet publica até 2022; 2023+ só no painel do MS")}


def _pct_nv(arquivo, categorias):
    tot = R.nascidos_ano()
    num: dict[int, float] = {}
    for r in R.nascidos_por(arquivo):
        if r["categoria"] in categorias:
            num[r["ano"]] = num.get(r["ano"], 0) + r["valor"]
    return [{"periodo": str(a), "valor": round(num.get(a, 0) / t * 100, 1), "numerador": num.get(a, 0), "denominador": t}
            for a, t in tot.items() if t]


def ext_nv_7cons(f):
    return {"serie": _pct_nv("nascidos_vivos_por_consultas_prenatal.csv", {"7 ou mais consultas"}),
            "fonte": R.fonte("sinasc/nascidos_vivos_por_consultas_prenatal.csv", "2026 preliminar")}


def ext_nv_adolesc(f):
    return {"serie": _pct_nv("nascidos_vivos_por_idade_mae.csv", {"10 a 14 anos", "15 a 19 anos"}),
            "fonte": R.fonte("sinasc/nascidos_vivos_por_idade_mae.csv", "2026 preliminar")}


def ext_nv_baixo_peso(f):
    cats = {"Menos de 500g", "500 a 999g", "1000 a 1499 g", "1000 a 1499g", "1500 a 2499 g", "1500 a 2499g"}
    return {"serie": _pct_nv("nascidos_vivos_por_peso_ao_nascer.csv", cats),
            "fonte": R.fonte("sinasc/nascidos_vivos_por_peso_ao_nascer.csv", "2026 preliminar")}


def ext_obitos(f):
    d = R.obitos_resumo().get(f["parametro"], {})
    return {"serie": _serie(d), "fonte": R.fonte("sim/obitos_resumo_anual.csv", "2026 preliminar")}


def ext_obitos_externas(f):
    d = {r["ano"]: r["valor"] for r in R.obitos_capitulo() if r["categoria"].startswith("XX.")}
    return {"serie": _serie(d), "fonte": R.fonte("sim/obitos_por_capitulo_cid10.csv", "Capítulo XX – causas externas")}


def ext_peconhentos(f):
    d = R.sinan_ano("acidentes_animais_peconhentos_por_tipo.csv")
    pop = R.populacao_estimada()
    s = []
    for a, v in d.items():
        anos = [x for x in pop if x <= a]  # ano sem estimativa usa a mais recente publicada
        if not anos:
            continue
        den = pop[max(anos)]
        s.append({"periodo": str(a), "valor": round(v / den * 100000, 1), "numerador": v, "denominador": den})
    return {"serie": s, "fonte": R.fonte("sinan/acidentes_animais_peconhentos_por_tipo.csv", "Taxa por 100 mil hab. (estimativa IBGE)")}


def ext_malaria(f):
    s = [{"periodo": str(r["ano"]), "valor": r["casos"], "observacao": r["observacao"]} for r in R.malaria_cutias()]
    return {"serie": s, "fonte": R.fonte("malaria/malaria_cutias_casos_autoctones_anual.csv", "Zero em 2022–2024 inferido da ausência na lista de risco")}


def ext_asps(f):
    s = [{"periodo": str(r["ano"]), "valor": r["valor"], "observacao": r["periodo"]} for r in R.siops_aplicacao()]
    return {"serie": s, "fonte": R.fonte("siops/siops_indicadores_cutias.csv", "Indicador 3.2 do SIOPS; 2026 até o 5º bimestre")}


PRAZOS = {"1º RDQA": (5, 31, 0), "2º RDQA": (9, 30, 0), "3º RDQA": (2, 28, 1), "RAG": (3, 30, 1)}


def instrumentos_vencidos() -> list[dict]:
    out = []
    for r in R.digisus():
        if r["instrumento"] in PRAZOS and r["exercicio"].isdigit():
            m, d, add = PRAZOS[r["instrumento"]]
            limite = date(int(r["exercicio"]) + add, m, d)
            ok = r["situacao"] in ("Avaliado", "Aprovado")
            if limite < HOJE and not ok and int(r["exercicio"]) >= 2022:
                out.append({**r, "prazo": limite.isoformat()})
    return out


def ext_instrumentos(f):
    v = instrumentos_vencidos()
    return {"serie": [], "atual": {"periodo": HOJE.isoformat(), "valor": len(v)}, "detalhe": v,
            "fonte": R.fonte("siops/digisus_instrumentos_planejamento_cutias.csv", "Prazos: LC 141/2012, art. 36 (conferir)")}


def ext_sih(f):
    return {"serie": _serie(R.internacoes_total()), "fonte": R.fonte("sih_sia/sih_internacoes_valor_permanencia_obitos.csv", "Ano de processamento")}


def ext_sia(f):
    return {"serie": _serie(R.sia_producao()), "fonte": R.fonte("sih_sia/sia_producao_ambulatorial_qtd_valor.csv", "Sem registros em 2018–2020")}


def ext_compras_acima(f):
    lim = yaml.safe_load((config.PARAMETROS / "fornecedor_score.yaml").read_text())["limite_sobrepreco"] * 100
    itens = [i for i in R.compras_precos_equipamentos() if (i["diferenca_pct"] or 0) > lim]
    return {"serie": [], "atual": {"periodo": "PE 10/2026", "valor": len(itens)}, "detalhe": itens,
            "fonte": R.fonte("compras/precos_praticado_vs_referencia_equipamentos.csv", "Indício para análise: especificações podem diferir")}


def ext_contratos_pncp(f):
    return {"serie": [], "atual": {"periodo": "2023–2026", "valor": 0},
            "fonte": R.fonte("compras/contratacoes_cutias_pncp.csv", "Consulta /v1/contratos para os CNPJs da Prefeitura e do FMS retornou vazio")}


def ext_gasto_atend(f):
    from .custos import gasto_saude_real
    g = gasto_saude_real()
    s = [{"periodo": str(g["ano"]), "valor": g["por_atendimento_aps"], "numerador": g["despesa_atencao_basica"], "denominador": g["atendimentos_aps"]}] if g and g["por_atendimento_aps"] else []
    return {"serie": s, "fonte": g["fontes"][0] if g else R.fonte("siops/siconfi_rreo_anexo02_funcao_saude_cutias.csv")}


def ext_prod_enfermagem(f):
    from .custos import pessoas
    p = pessoas()
    c = next(x for x in p["categorias"] if x["categoria"] == "Enfermeiro")
    s = [{"periodo": p["ano"], "valor": c["por_vinculo_mes"], "numerador": c["atendimentos_ano"],
          "denominador": c["vinculos_cnes"] * p["meses"],
          "observacao": f'{c["vinculos_cnes"]} vínculos × {p["meses"]} meses'}]
    return {"serie": s, "fonte": p["fontes"][1]}


EXTRATORES = {k[4:]: v for k, v in globals().items() if k.startswith("ext_")}


# ------------------------------------------------------------------ motor
@lru_cache(maxsize=None)
def fichas() -> dict[str, dict]:
    out = {}
    for arq in sorted(PASTA.glob("*.yaml")):
        f = yaml.safe_load(arq.read_text(encoding="utf-8"))
        f["arquivo_ficha"] = f"parametros/indicadores/{arq.name}"
        out[f["codigo"]] = f
    return out


def _semaforo(valor, meta, polaridade):
    if valor is None or isinstance(valor, str):
        if isinstance(valor, str):
            return {"ÓTIMO": "verde", "BOM": "verde", "SUFICIENTE": "amarelo", "REGULAR": "vermelho"}.get(valor.upper(), "cinza")
        return "cinza"
    if polaridade == "faixa" and isinstance(meta, list):
        lo, hi = meta
        if lo <= valor <= hi:
            return "verde"
        return "amarelo" if (lo * 0.9 <= valor <= hi * 1.1) else "vermelho"
    if meta is None:
        return "cinza"
    if polaridade == "menor_melhor":
        return "verde" if valor <= meta else ("amarelo" if valor <= meta * 1.25 else "vermelho")
    return "verde" if valor >= meta else ("amarelo" if valor >= meta * 0.8 else "vermelho")


def calcular(codigo: str) -> dict:
    f = fichas()[codigo]
    r = EXTRATORES[f["extrator"]](f)
    serie = r.get("serie", [])
    ano_ref = str(HOJE.year)
    for p in serie:
        if p["periodo"] == ano_ref:
            p["parcial"] = True
    base = serie
    # Ano corrente é parcial: o valor de referência é o último ano fechado, salvo se a ficha disser o contrário
    if serie and serie[-1]["periodo"] == ano_ref and not f.get("usar_ano_corrente"):
        base = serie[:-1]
    atual = r.get("atual") or (base[-1] if base else {"periodo": None, "valor": None})
    serie_ref = base
    meta = f.get("meta") or {}
    meta_valor = meta.get("valor")
    if meta_valor is None and r.get("meta_dados") is not None:
        meta_valor = r["meta_dados"]
    anterior = serie_ref[-2]["valor"] if len(serie_ref) >= 2 else None
    tend = None
    if isinstance(anterior, (int, float)) and isinstance(atual.get("valor"), (int, float)) and anterior:
        tend = round((atual["valor"] - anterior) / abs(anterior) * 100, 1)
    return {
        "codigo": codigo, "nome": f["nome"], "dimensao": f["dimensao"], "modulo": f["modulo"],
        "unidade": f.get("unidade", ""), "atual": atual, "serie": serie, "variacao_pct": tend,
        "meta": {**meta, "valor": meta_valor}, "polaridade": f.get("polaridade", "maior_melhor"),
        "semaforo": _semaforo(atual.get("valor"), meta_valor, f.get("polaridade")),
        "explicacao": f.get("explicacao_simples", ""), "formula": f.get("formula", ""),
        "fonte": r["fonte"], "ficha": f["arquivo_ficha"], "detalhe": r.get("detalhe"),
    }


def calcular_todos(modulos_ativos: set[str] | None = None) -> list[dict]:
    out = []
    for cod, f in fichas().items():
        if modulos_ativos is None or f["modulo"] in modulos_ativos:
            out.append(calcular(cod))
    return out
