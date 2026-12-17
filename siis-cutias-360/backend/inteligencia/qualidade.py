"""Índice mestre do cidadão + Qualidade dos Dados (Base).
Ligação: CNS igual → CPF (hash) igual → nome normalizado + nascimento + mãe (similaridade).
Pares abaixo do limiar NUNCA são fundidos automaticamente: vão para revisão humana."""
from __future__ import annotations

import unicodedata
from datetime import date
from difflib import SequenceMatcher

import yaml

from app import config, db
from etl import reais as R
from sintetico.gerar import cns_ok

PARAM = yaml.safe_load((config.PARAMETROS / "municipio.yaml").read_text(encoding="utf-8"))
HOJE = date.fromisoformat(config.DATA_REFERENCIA)


def normalizar(nome: str) -> str:
    s = unicodedata.normalize("NFKD", nome or "").encode("ascii", "ignore").decode().upper()
    return " ".join(p for p in s.replace(".", " ").split() if p not in {"DA", "DE", "DO", "DOS", "DAS", "E"})


def similaridade(a: dict, b: dict) -> float:
    if a["data_nasc"] != b["data_nasc"]:
        return 0.0
    na, nb = normalizar(a["nome"]), normalizar(b["nome"])
    s_nome = SequenceMatcher(None, na, nb).ratio()
    # abreviação: iniciais compatíveis contam como semelhantes
    pa, pb = na.split(), nb.split()
    if pa and pb and pa[0] == pb[0] and pa[-1] == pb[-1]:
        s_nome = max(s_nome, 0.9)
    s_mae = SequenceMatcher(None, normalizar(a["nome_mae"]), normalizar(b["nome_mae"])).ratio()
    return round(0.65 * s_nome + 0.35 * s_mae, 3)


def ligar_registros(con) -> dict:
    cid = db.linhas(con, "SELECT id, cns, cpf_hash, nome, data_nasc, nome_mae, microarea_id, equipe_ine, ultima_atualizacao FROM demo_cidadao")
    lim, lim_rev = PARAM["limiar_ligacao_registros"], PARAM["limiar_revisao_humana"]
    por_nasc: dict[str, list] = {}
    for c in cid:
        por_nasc.setdefault(c["data_nasc"], []).append(c)
    automaticos, revisao = [], []
    for grupo in por_nasc.values():
        for i in range(len(grupo)):
            for j in range(i + 1, len(grupo)):
                a, b = grupo[i], grupo[j]
                if a["cns"] == b["cns"]:
                    automaticos.append((a, b, 1.0, "CNS igual"))
                    continue
                if a["cpf_hash"] == b["cpf_hash"]:
                    automaticos.append((a, b, 1.0, "CPF igual"))
                    continue
                s = similaridade(a, b)
                if s >= lim:
                    automaticos.append((a, b, s, "Nome, nascimento e mãe"))
                elif s >= lim_rev:
                    revisao.append((a, b, s, "Semelhança parcial"))
    return {"automaticos": automaticos, "revisao": revisao}


def relatorio(con) -> dict:
    lig = ligar_registros(con)
    cid = db.linhas(con, "SELECT id, cns, microarea_id, equipe_ine, ultima_atualizacao FROM demo_cidadao")
    meses = PARAM["cadastro_desatualizado_meses"]
    invalidos = [c for c in cid if not cns_ok(c["cns"])]
    sem_micro = [c for c in cid if c["microarea_id"] is None]
    desatual = [c for c in cid if (HOJE - date.fromisoformat(c["ultima_atualizacao"])).days > meses * 30.4]
    total = len(cid)
    por_equipe = {}
    for ine, nome in [("0000033774", "eSF Equipe I"), ("0000033782", "eSF Equipe II")]:
        sub = [c for c in cid if c["equipe_ine"] == ine]
        dups = sum(1 for a, b, *_ in lig["automaticos"] if a["equipe_ine"] == ine or b["equipe_ine"] == ine)
        n = len(sub) or 1
        prob = (sum(1 for c in sub if not cns_ok(c["cns"])) + sum(1 for c in sub if c["microarea_id"] is None)
                + sum(1 for c in sub if c in desatual) + dups)
        por_equipe[ine] = {"equipe": nome, "cadastros": len(sub), "nota": max(0, round(100 - prob / n * 400))}

    # achados REAIS (fontes públicas)
    equipes = R.equipes()
    emulti = [e for e in equipes if e["tipo"].startswith("EMULTI") and e["profissionais"] <= 1]
    sia = R.sia_producao()
    lacunas = [a for a in range(min(sia), max(sia) + 1) if a not in sia]
    cad = R.cadastro_individual()[-1]
    pop = R.populacao_estimada().get(int(cad["competencia"][:4]))
    reais = [
        {"codigo": "Q_CADASTRO_POP", "titulo": "Mais cadastros na APS do que moradores",
         "texto": f"{int(cad['cadastros']):,} cadastros individuais ({cad['competencia']}) para {pop:,} habitantes estimados pelo IBGE ({cad['cadastros']/pop*100:.0f}%). Indica duplicidades ou pessoas que se mudaram.".replace(",", "."),
         "fonte": R.fonte("aps/sisab_cadastro_individual_municipio_cutias.csv")},
        {"codigo": "Q_SIA_LACUNA", "titulo": "Anos sem registro de produção ambulatorial",
         "texto": f"O SIA não tem nenhum procedimento aprovado de unidades de Cutias em {', '.join(map(str, lacunas))}. É falta de envio, não falta de atendimento.",
         "fonte": R.fonte("sih_sia/sia_producao_ambulatorial_qtd_valor.csv")},
        {"codigo": "Q_CNES_EMULTI", "titulo": "Equipes eMulti com composição incompleta no CNES",
         "texto": f"{len(emulti)} equipes eMulti aparecem com apenas 1 profissional cadastrado (atendente de farmácia). Conferir o CNES: a composição registrada pode afetar o repasse.",
         "fonte": R.fonte("cnes/equipes_cutias.csv")},
    ]
    return {
        "demonstracao": {"total_registros": total, "cns_invalidos": len(invalidos), "sem_microarea": len(sem_micro),
                         "desatualizados": len(desatual), "duplicidades_automaticas": len(lig["automaticos"]),
                         "pares_para_revisao": len(lig["revisao"]), "nota_por_equipe": list(por_equipe.values()),
                         "limiar": PARAM["limiar_ligacao_registros"], "prazo_meses": meses},
        "pares": [{"a": a["id"], "b": b["id"], "nome_a": a["nome"], "nome_b": b["nome"], "nascimento": a["data_nasc"],
                   "similaridade": s, "motivo": m, "acao": "ligar" if s >= PARAM["limiar_ligacao_registros"] else "revisar"}
                  for a, b, s, m in (lig["automaticos"] + lig["revisao"])],
        "reais": reais,
    }
