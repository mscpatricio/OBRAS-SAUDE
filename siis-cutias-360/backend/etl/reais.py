"""Conector de ARQUIVOS PÚBLICOS já baixados (dados/reais/).

Só lê. Cada função devolve dados agregados + a fonte (arquivo, órgão, data de extração),
para que todo número na tela possa mostrar de onde veio (regra 5)."""
from __future__ import annotations

import csv
import json
from functools import lru_cache
from pathlib import Path

from app import config

REAIS = config.DADOS / "reais"
DATA_EXTRACAO = "2026-12-17"

ORGAO = {
    "ibge": "IBGE – Censo 2022 / SIDRA",
    "cnes": "CNES – DATASUS",
    "sinasc": "SINASC – DATASUS/TabNet",
    "sim": "SIM – DATASUS/TabNet",
    "sinan": "SINAN – DATASUS/TabNet",
    "malaria": "Ministério da Saúde – Lista de áreas de risco de malária (Sivep-Malária)",
    "vacinacao": "SI-PNI – DATASUS/TabNet",
    "sih_sia": "SIH/SIA – DATASUS/TabNet",
    "aps": "SISAB / e-Gestor AB – Ministério da Saúde",
    "fns": "Fundo Nacional de Saúde – Consulta de repasses",
    "siops": "SIOPS / DigiSUS Gestor – Ministério da Saúde",
    "compras": "PNCP e Compras.gov.br (dados abertos)",
}



_SIGLAS = {"Ubs": "UBS", "Esb": "ESB", "Nasf": "NASF", "Esf": "ESF", "Ii": "II", "Iii": "III", "Iv": "IV", "Sus": "SUS", "Ltda": "Ltda",
           "Me": "ME", "Epp": "EPP", "Ps": "PS", "Caf": "CAF", "Em": "em", "Na": "na", "No": "no", "Da": "da", "De": "de", "Do": "do", "Dos": "dos", "Das": "das", "E": "e"}


def titulo(txt: str) -> str:
    """Title case em português, preservando siglas e algarismos romanos."""
    palavras = (txt or "").strip().title().split(" ")
    return " ".join(_SIGLAS.get(w, w) if k else _SIGLAS.get(w, w).capitalize() if w in ("Da", "De", "Do", "Dos", "Das", "E") else _SIGLAS.get(w, w)
                    for k, w in enumerate(palavras))

def fonte(arquivo: str, obs: str = "") -> dict:
    pasta = arquivo.split("/")[0]
    return {"tipo": "real", "orgao": ORGAO.get(pasta, pasta), "arquivo": f"dados/reais/{arquivo}",
            "data_extracao": DATA_EXTRACAO, "observacao": obs}


def _num(v):
    if v is None:
        return None
    s = str(v).strip().replace("%", "")
    if s in ("", "-", "..."):
        return None
    if "," in s and "." not in s:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


@lru_cache(maxsize=None)
def ler(arquivo: str, sep: str = ",") -> tuple:
    caminho = REAIS / arquivo
    if not caminho.exists():
        return tuple()
    with caminho.open(encoding="utf-8-sig", newline="") as f:
        return tuple(dict(r) for r in csv.DictReader(f, delimiter=sep))


def tidy(arquivo: str, **filtros) -> list[dict]:
    """Arquivos no formato cod_ibge,municipio,ano,mes,variavel,categoria,valor,unidade."""
    out = []
    for r in ler(arquivo):
        if all(str(r.get(k, "")).strip() == str(v) for k, v in filtros.items()):
            out.append({"ano": int(r["ano"]) if r["ano"].isdigit() else r["ano"],
                        "mes": int(r["mes"]) if r.get("mes", "").isdigit() else None,
                        "categoria": r["categoria"].strip(), "valor": _num(r["valor"])})
    return out


def por_ano(linhas: list[dict], categoria: str | None = None) -> dict[int, float]:
    d: dict[int, float] = {}
    for r in linhas:
        if categoria is None or r["categoria"] == categoria:
            if isinstance(r["ano"], int) and r["valor"] is not None:
                d[r["ano"]] = d.get(r["ano"], 0) + r["valor"]
    return dict(sorted(d.items()))


# ---------------------------------------------------------------- território
@lru_cache(maxsize=None)
def municipio() -> dict:
    return json.loads((REAIS / "ibge/municipio_resumo.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=None)
def limite_geojson() -> dict:
    return json.loads((REAIS / "ibge/cutias_limite_municipal.geojson").read_text(encoding="utf-8"))


def populacao_estimada() -> dict[int, int]:
    return {int(r["ano"]): int(float(r["populacao_estimada"])) for r in ler("ibge/estimativas_populacao_2001_2026.csv")}


def piramide() -> list[dict]:
    return [{"faixa": r["faixa_etaria"], "homens": int(r["homens"]), "mulheres": int(r["mulheres"])}
            for r in ler("ibge/censo2022_piramide_etaria.csv") if r["faixa_etaria"] != "Total"]


def estabelecimentos() -> list[dict]:
    out = []
    for r in ler("cnes/estabelecimentos_cutias.csv"):
        out.append({"cnes": r["cnes"], "nome": titulo(r["nome_fantasia"].replace("PM CUT ", "")),
                    "tipo": titulo(r["tipo_unidade"]), "bairro": titulo(r["bairro"]),
                    "lat": _num(r["latitude"]), "lon": _num(r["longitude"]),
                    "ativo": r.get("situacao") == "ATIVO", "atualizado_em": r.get("dt_atualizacao")})
    return out


def equipes() -> list[dict]:
    return [{"ine": r["ine"], "tipo": r["tipo"].split(" - ")[0], "nome": titulo(r["nome_equipe"]),
             "unidade": titulo(r["estabelecimento"].replace("PM CUT ", "")),
             "profissionais": int(r["n_profissionais"] or 0), "acs": int(r["n_acs"] or 0),
             "composicao": r["composicao"]} for r in ler("cnes/equipes_cutias.csv")]


def profissionais_por_cbo() -> list[dict]:
    return [{"ocupacao": r["ocupacao"].title(), "cbo": r["cbo"], "vinculos": int(r["vinculos"])}
            for r in ler("cnes/profissionais_por_cbo_total.csv")]


# ---------------------------------------------------------------- APS
def cobertura_aps() -> list[dict]:
    out = []
    for r in ler("aps/egestor_cobertura_aps_cutias.csv"):
        vals = list(r.values())
        out.append({"competencia": r["competencia"], "populacao": _num(r["qtPopulacao"]),
                    "esf": _num(r["qtEsf"]), "cobertura": _num(vals[-1])})
    return out


def cadastro_individual() -> list[dict]:
    return [{"competencia": r["competencia"], "cadastros": _num(r["qt_cadastros"])}
            for r in ler("aps/sisab_cadastro_individual_municipio_cutias.csv")]


def cadastro_por_equipe() -> list[dict]:
    return [{"ine": r["ine"], "competencia": r["competencia"], "cadastros": _num(r["qt_cadastros"])}
            for r in ler("aps/sisab_cadastro_individual_por_equipe_cutias.csv")]


PREVINE_NOMES = {"10": "Pré-natal (6+ consultas, 1ª até 12ª semana)", "20": "Gestantes com exame de sífilis e HIV",
                 "30": "Gestantes com atendimento odontológico", "40": "Citopatológico (mulheres 25–64)",
                 "50": "Vacinação polio e penta (1 ano)", "60": "Hipertensos com PA aferida no semestre",
                 "70": "Diabéticos com hemoglobina glicada"}


def previne() -> list[dict]:
    return [{"codigo": r["co_indicador"], "indicador": PREVINE_NOMES.get(r["co_indicador"], r["indicador"]),
             "quadrimestre": r["quadrimestre"], "valor": _num(r["valor_pct"])}
            for r in ler("aps/sisab_indicadores_previne_cutias.csv")]


def previne_metas() -> dict[str, float]:
    metas = {}
    # o arquivo ISF traz a meta por indicador (texto completo); casamos pela ordem dos códigos
    ordem = list(PREVINE_NOMES)
    vistos = []
    for r in ler("aps/sisab_isf_previne_cutias.csv"):
        if r["indicador"] not in vistos:
            vistos.append(r["indicador"])
            metas[ordem[len(vistos) - 1]] = _num(r["meta_pct"])
    return metas


def isf() -> list[dict]:
    d = {}
    for r in ler("aps/sisab_isf_previne_cutias.csv"):
        d[r["quadrimestre"]] = _num(r["isf_final"])
    return [{"quadrimestre": k, "isf": v} for k, v in d.items()]


def cofinanciamento_classificacao() -> list[dict]:
    out = []
    for r in ler("aps/egestor_financiamento_aps_detalhe_componentes_cutias.csv"):
        vals = list(r.values())
        out.append({"parcela": vals[-2], "competencia": vals[-1],
                    "vinculo": r.get("dsClassificacaoVinculoEsfEap"), "qualidade": r.get("dsClassificacaoQualidadeEsfEap")})
    return out


def pagamentos_aps() -> list[dict]:
    d: dict[tuple, float] = {}
    for r in ler("aps/egestor_financiamento_aps_por_plano_orcamentario_cutias.csv"):
        k = (r["parcela"], r["dsPlanoOrcamentario"])
        d[k] = d.get(k, 0) + (_num(r["vlEfetivoRepasse"]) or 0) + (_num(r["vlTotalImplantacao"]) or 0)
    return [{"parcela": k[0], "plano": k[1], "valor": v} for k, v in sorted(d.items())]


def producao_aps() -> list[dict]:
    return [{"competencia": r["competencia"], "tipo": r["tipo_producao"], "quantidade": _num(r["quantidade"])}
            for r in ler("aps/sisab_producao_mensal_por_tipo_cutias.csv")]


# ---------------------------------------------------------------- financiamento
def fns_total() -> dict[int, float]:
    return {int(r["ano"]): _num(r["valor_total_ano"]) for r in ler("fns/fns_repasses_cutias_total_anual.csv")}


def fns_por_grupo() -> list[dict]:
    return [{"ano": int(r["ano"]), "bloco": r["bloco"], "grupo": r["grupo"].title(), "valor": _num(r["valor_total"])}
            for r in ler("fns/fns_repasses_cutias_anual_por_bloco_grupo.csv")]


def fns_mensal() -> dict[str, float]:
    d: dict[str, float] = {}
    for r in ler("fns/fns_repasses_cutias_mensal_long.csv"):
        d[r["competencia"]] = d.get(r["competencia"], 0) + (_num(r["valor"]) or 0)
    return dict(sorted(d.items()))


def siops_aplicacao() -> list[dict]:
    """Indicador 3.2 do SIOPS – % da receita própria aplicada em saúde (LC 141/2012)."""
    d = {}
    for r in ler("siops/siops_indicadores_cutias.csv"):
        if r["codigo"] == "3.2":
            ano = int(r["ano"])
            v = _num(r["valor"])
            if not v:
                continue
            # 6º bimestre (anual) tem prioridade; senão, o último disponível
            if r["periodo"].startswith("6") or ano not in d:
                d[ano] = {"ano": ano, "valor": v, "periodo": r["periodo"]}
    return [d[a] for a in sorted(d)]


def digisus() -> list[dict]:
    return [{"instrumento": r["TIPO_INSTRUMENTO"], "exercicio": r["EXERCICIO"], "fase": r["FASE"], "situacao": r["SITUACAO"]}
            for r in ler("siops/digisus_instrumentos_planejamento_cutias.csv", sep=";")]


# ---------------------------------------------------------------- vigilância
def nascidos_ano() -> dict[int, float]:
    return por_ano(tidy("sinasc/nascidos_vivos_total_ano.csv"))


def nascidos_por(arquivo: str) -> list[dict]:
    return tidy(f"sinasc/{arquivo}")


def obitos_resumo() -> dict[str, dict[int, float]]:
    out: dict[str, dict[int, float]] = {}
    for r in tidy("sim/obitos_resumo_anual.csv"):
        out.setdefault(r["categoria"], {})[r["ano"]] = r["valor"]
    return out


def obitos_capitulo() -> list[dict]:
    return tidy("sim/obitos_por_capitulo_cid10.csv")


def cobertura_vacinal() -> list[dict]:
    return tidy("vacinacao/cobertura_vacinal_por_imunobiologico.csv")


def malaria_cutias() -> list[dict]:
    return [{"ano": int(r["ano"]), "casos": _num(r["valor"]), "observacao": r.get("observacao", "")}
            for r in ler("malaria/malaria_cutias_casos_autoctones_anual.csv")
            if r["variavel"] == "casos_autoctones" and _num(r["valor"]) is not None]


def malaria_amapa(ano: int = 2024) -> list[dict]:
    out = []
    for r in ler("malaria/malaria_amapa_casos_autoctones_por_municipio_infeccao.csv"):
        if r["ano"] == str(ano):
            out.append({"municipio": r["municipio_provavel_infeccao"], "casos": _num(r["casos_autoctones"])})
    return sorted(out, key=lambda x: -(x["casos"] or 0))


def sinan_ano(arquivo: str, categoria: str | None = None) -> dict[int, float]:
    return por_ano(tidy(f"sinan/{arquivo}"), categoria)


def internacoes() -> list[dict]:
    return tidy("sih_sia/sih_internacoes_por_capitulo_cid10.csv")


def internacoes_total() -> dict[int, float]:
    return por_ano(tidy("sih_sia/sih_internacoes_valor_permanencia_obitos.csv"), "Internações")


def sia_producao() -> dict[int, float]:
    return por_ano(tidy("sih_sia/sia_producao_ambulatorial_qtd_valor.csv"), "Qtd.aprovada")


# ---------------------------------------------------------------- compras
def compras_precos_equipamentos() -> list[dict]:
    out = []
    for r in ler("compras/precos_praticado_vs_referencia_equipamentos.csv"):
        pago, ref = _num(r["preco_unit_cutias_homologado"]), _num(r["preco_ref_mediana_brasil"])
        out.append({"item": r["item"], "compra": r["compra_cutias"], "quantidade": _num(r["quantidade_cutias"]),
                    "preco_pago": pago, "referencia": ref, "fornecedor": titulo(r["fornecedor_cutias"]),
                    "n_referencias": _num(r["n_ref_brasil_sem_outliers"]),
                    "diferenca_pct": round((pago / ref - 1) * 100, 1) if pago and ref else None})
    return out


def compras_referencia_medicamentos() -> list[dict]:
    out = []
    for r in ler("compras/precos_referencia_medicamentos.csv"):
        out.append({"item": r["item_cutias"].title(), "unidade": r["unidade"].title(), "quantidade_planejada": _num(r["quantidade_cutias"]),
                    "mediana_norte": _num(r["preco_ref_mediana_norte"]), "p25": _num(r["preco_ref_p25_norte"]),
                    "p75": _num(r["preco_ref_p75_norte"]), "n": _num(r["n_apos_outliers"])})
    for o in out:
        if o["quantidade_planejada"] and o["mediana_norte"]:
            o["valor_esperado"] = round(o["quantidade_planejada"] * o["mediana_norte"], 2)
    return out


def compras_contratacoes() -> list[dict]:
    return [{"numero": r["numero_controle_pncp"], "ano": int(r["ano"]), "modalidade": r["modalidade"], "situacao": r["situacao"],
             "objeto": r["objeto"].replace("[LICITANET] - ", "")[:180], "valor_homologado": _num(r["valor_total_homologado"]),
             "data": r["data_publicacao_pncp"]} for r in ler("compras/contratacoes_cutias_pncp.csv")]


def compras_fornecedores() -> list[dict]:
    return [{"cnpj": r["fornecedor_ni"], "nome": titulo(r["fornecedor_nome"]), "porte": r["porte"],
             "compras": int(r["n_compras"]), "itens": int(r["n_itens_vencidos"]), "valor": _num(r["valor_total_homologado"]),
             "valor_saude": _num(r["valor_em_compras_saude"])} for r in ler("compras/fornecedores_resumo_cutias.csv")]
