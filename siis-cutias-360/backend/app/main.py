"""API do SIIS Cutias 360 (FastAPI). Documentação automática em /docs."""
from __future__ import annotations

from datetime import date, datetime

import yaml
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from etl import importar as IMP
from etl import reais as R
from inteligencia import alertas as A
from inteligencia import indicadores as I
from inteligencia import previsao as P
from inteligencia import qualidade as Q
from inteligencia import textos as T
from inteligencia import vigilancia as VIG
from inteligencia import planos as PL
from relatorios import gerador as G

from . import config, db, modulos as MOD, seguranca as S

app = FastAPI(title="SIIS Cutias 360", version="0.1.0",
              description="Sistema Integrado de Inteligência em Saúde – Secretaria Municipal de Saúde de Cutias (AP)")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
api = APIRouter(prefix="/api")
HOJE = date.fromisoformat(config.DATA_REFERENCIA)
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


@app.middleware("http")
async def bloqueio_modulo(request: Request, call_next):
    """Módulo inativo = rotas respondem 403 'Módulo não contratado' (Parte D, regra 3)."""
    partes = request.url.path.split("/")
    if len(partes) > 3 and partes[1] == "api" and partes[2] == "m":
        cod = partes[3].upper()
        if cod not in MOD.ativos():
            return JSONResponse({"detail": "Módulo não contratado"}, status_code=403)
    return await call_next(request)


def con_dep():
    c = db.conectar()
    try:
        yield c
    finally:
        c.close()


def ctx_ativos():
    return MOD.ativos()


# ------------------------------------------------------------------ básicos
@api.get("/saude")
def saude():
    return {"status": "ok", "modo_demo": config.MODO_DEMO}


class Entrar(BaseModel):
    login: str
    senha: str


@api.post("/auth/entrar")
def entrar(dados: Entrar, con=Depends(con_dep)):
    u = db.um(con, "SELECT * FROM governanca_usuario WHERE login=?", (dados.login,))
    if not u or u["senha_hash"] != S.hash_senha(dados.senha):
        raise HTTPException(401, "Usuário ou senha incorretos. Na demonstração, a senha é demo.")
    return {"token": S.criar_token(u), "usuario": {k: u[k] for k in ("login", "nome", "perfil", "equipe_ine")}}


@api.get("/usuarios-demo")
def usuarios_demo(con=Depends(con_dep)):
    if not config.MODO_DEMO:
        raise HTTPException(404)
    return db.linhas(con, "SELECT login, nome, perfil FROM governanca_usuario ORDER BY id")


@api.get("/meta")
def meta(u=Depends(S.usuario_atual)):
    ativos = MOD.ativos()
    man = MOD.manifestos()
    return {"municipio": {k: v for k, v in R.municipio().items() if k in ("nome", "uf", "codigo_ibge", "area_km2")},
            "modo_demo": config.MODO_DEMO, "data_referencia": config.DATA_REFERENCIA, "data_extracao": R.DATA_EXTRACAO,
            "ativos": sorted(ativos, key=MOD.ORDEM.index),
            "telas": sorted({t for m in ativos for t in man[m]["telas"]}),
            "usuario": u, "nominal": S.pode_ver_nominal(u)}


# ------------------------------------------------------------------ módulos (vitrine)
@api.get("/modulos")
def listar_modulos(u=Depends(S.usuario_atual)):
    ativos = MOD.ativos()
    return [{**m, "ativo": c in ativos} for c, m in MOD.manifestos().items()]


class Ativar(BaseModel):
    ativo: bool


@api.post("/modulos/{codigo}")
def ativar_modulo(codigo: str, dados: Ativar, u=Depends(S.exigir_perfis("admin_ti", "gestor")), con=Depends(con_dep)):
    if not config.MODO_DEMO:
        raise HTTPException(403, "Fora do modo demonstração, a ativação vem do arquivo de licença assinado pelo fornecedor.")
    return {"ativos": sorted(MOD.definir(codigo.upper(), dados.ativo, con), key=MOD.ORDEM.index)}


# ------------------------------------------------------------------ indicadores, painel, alertas
def _ind_dict(ativos):
    return {i["codigo"]: i for i in I.calcular_todos(ativos)}


@api.get("/indicadores")
def indicadores(u=Depends(S.usuario_atual)):
    return I.calcular_todos(MOD.ativos())


@api.get("/indicadores/{codigo}")
def indicador(codigo: str, u=Depends(S.usuario_atual)):
    f = I.fichas().get(codigo)
    if not f or f["modulo"] not in MOD.ativos():
        raise HTTPException(404, "Indicador não encontrado ou módulo não contratado")
    return {**I.calcular(codigo), "ficha_completa": f}


@api.get("/alertas")
def alertas(u=Depends(S.usuario_atual), con=Depends(con_dep)):
    return A.gerar_alertas(MOD.ativos(), con)


CARTOES = {  # cartões do Painel 360 por módulo (vêm do módulo ativo – Parte D, regra 7)
    "BASE": ["POP_CENSO2022", "APS_COBERTURA", "APS_CADASTRO_POP", "APS_ATEND_INDIVIDUAL"],
    "M1": ["VAC_PENTA", "NV_7CONS", "OBITOS_TOTAL"],
    "M2": ["COFIN_QUALIDADE", "PREV_PRENATAL"],
    "M6": ["FIN_ASPS", "PLAN_PENDENTES", "FNS_TOTAL"],
    "M4": ["PROD_ENFERMAGEM_MES"],
    "M5": ["GASTO_SAUDE_ATEND"],
    "M7": ["SIH_INTERNACOES"],
    "M9": ["COMPRAS_ACIMA_REF"],
}


@api.get("/painel")
def painel(u=Depends(S.usuario_atual), con=Depends(con_dep)):
    ativos = MOD.ativos()
    ind = _ind_dict(ativos)
    al = A.gerar_alertas(ativos, con)
    cartoes = [{"modulo": m, **ind[c]} for m in MOD.ORDEM if m in ativos for c in CARTOES.get(m, []) if c in ind]
    return {"cartoes": cartoes, "alertas": al[:5], "total_alertas": len(al), "resumo": T.resumo_semana(al, ind),
            "previsao_atendimentos": P.atendimentos()}


@api.get("/territorio")
def territorio(u=Depends(S.usuario_atual), con=Depends(con_dep)):
    micro = db.linhas(con, """SELECT m.*, (SELECT COUNT(*) FROM demo_cidadao c WHERE c.microarea_id=m.id) cadastros,
        (SELECT COUNT(DISTINCT v.cidadao_id) FROM demo_vacina_crianca v JOIN demo_cidadao c ON c.id=v.cidadao_id
         WHERE c.microarea_id=m.id AND v.data_aplicada IS NULL) criancas_atrasadas,
        (SELECT COUNT(*) FROM demo_gestante g JOIN demo_cidadao c ON c.id=g.cidadao_id WHERE c.microarea_id=m.id) gestantes
        FROM demo_microarea m""")
    if not S.pode_ver_nominal(u):
        for m in micro:
            m["acs"] = None
    return {"limite": R.limite_geojson(), "unidades": [e for e in R.estabelecimentos() if e["lat"]],
            "equipes": R.equipes(), "microareas": micro, "piramide": R.piramide(),
            "censo": R.municipio()["censo2022"],
            "fontes": [R.fonte("ibge/cutias_limite_municipal.geojson"), R.fonte("cnes/estabelecimentos_cutias.csv", "Coordenadas declaradas no CNES")]}


@api.get("/rede")
def rede(u=Depends(S.usuario_atual)):
    """Rede de saúde no mapa: só dados públicos e agregados (CNES, IBGE). Não tem dado de pessoa."""
    return R.rede()


# ------------------------------------------------------------------ cuidado (listas nominais – LGPD)
def _lista_nominal(u, recurso, motivo, linhas):
    if not S.pode_ver_nominal(u):
        S.registrar_acesso(u, recurso, motivo or "consulta agregada", False)
        return {"nominal": False, "total": len(linhas), "itens": [], "aviso": "Seu perfil vê apenas totais. Listas com nomes são restritas às equipes e à coordenação."}
    if u["perfil"] == "equipe":
        linhas = [x for x in linhas if x["equipe_ine"] == u.get("equipe")]
    S.registrar_acesso(u, recurso, motivo or "não informado", True)
    return {"nominal": True, "total": len(linhas), "itens": linhas}


@api.get("/cuidado/gestantes")
def gestantes(motivo: str = "", u=Depends(S.usuario_atual), con=Depends(con_dep)):
    rows = db.linhas(con, """SELECT g.*, c.nome, c.cns, c.data_nasc, c.equipe_ine, m.nome microarea FROM demo_gestante g
        JOIN demo_cidadao c ON c.id=g.cidadao_id LEFT JOIN demo_microarea m ON m.id=c.microarea_id""")
    for r in rows:
        r["semanas"] = (HOJE - date.fromisoformat(r["dum"])).days // 7
        r["idade"] = (HOJE - date.fromisoformat(r["data_nasc"])).days // 365
        r["dias_sem_consulta"] = (HOJE - date.fromisoformat(r["ultima_consulta"])).days if r["ultima_consulta"] else None
        risco = (3 if r["consultas"] == 0 else 0) + (2 if (r["dias_sem_consulta"] or 0) > 30 else 0) + (2 if r["alto_risco"] else 0) \
            + (1 if not r["exames_sifilis_hiv"] else 0) + (1 if (r["us_obstetrica_fila_dias"] or 0) > 30 else 0)
        r["pontos_risco"] = risco
    rows.sort(key=lambda r: -r["pontos_risco"])
    return _lista_nominal(u, "gestantes", motivo, rows)


@api.get("/cuidado/criancas")
def criancas(motivo: str = "", u=Depends(S.usuario_atual), con=Depends(con_dep)):
    rows = db.linhas(con, """SELECT c.id, c.nome, c.cns, c.data_nasc, c.equipe_ine, m.nome microarea,
        GROUP_CONCAT(v.vacina || ' ' || v.dose, ', ') pendentes, MIN(v.data_prevista) desde
        FROM demo_vacina_crianca v JOIN demo_cidadao c ON c.id=v.cidadao_id LEFT JOIN demo_microarea m ON m.id=c.microarea_id
        WHERE v.data_aplicada IS NULL GROUP BY c.id ORDER BY desde""")
    for r in rows:
        r["dias_atraso"] = (HOJE - date.fromisoformat(r["desde"])).days
    return _lista_nominal(u, "criancas_vacina", motivo, rows)


@api.get("/cuidado/cronicos")
def cronicos(motivo: str = "", u=Depends(S.usuario_atual), con=Depends(con_dep)):
    rows = db.linhas(con, """SELECT k.*, c.nome, c.cns, c.equipe_ine, m.nome microarea FROM demo_cronico k
        JOIN demo_cidadao c ON c.id=k.cidadao_id LEFT JOIN demo_microarea m ON m.id=c.microarea_id""")
    for r in rows:
        # estratificação simples e explicável
        pts = (2 if r["idade"] >= 60 else 0) + (2 if not r["pa_controlada"] else 0) + (1 if r["fumante"] else 0) \
            + (2 if (r["condicao"] == "Hipertensão" and not r["ultima_pa"]) or (r["condicao"] == "Diabetes" and not r["ultima_hba1c"]) else 0)
        r["pontos_risco"] = pts
        r["risco"] = "alto" if pts >= 5 else ("médio" if pts >= 3 else "baixo")
    rows.sort(key=lambda r: -r["pontos_risco"])
    return _lista_nominal(u, "cronicos", motivo, rows)


@api.get("/qualidade")
def qualidade(u=Depends(S.usuario_atual), con=Depends(con_dep)):
    q = Q.relatorio(con)
    if not S.pode_ver_nominal(u):
        q["pares"] = [{**p, "nome_a": S.mascarar_nome(p["nome_a"]), "nome_b": S.mascarar_nome(p["nome_b"])} for p in q["pares"]]
    q["etl"] = db.linhas(con, "SELECT * FROM governanca_execucao_etl ORDER BY id")
    return q


# ------------------------------------------------------------------ planos de ação
class Plano(BaseModel):
    alerta_codigo: str
    titulo: str
    acao: str
    responsavel: str
    prazo: str
    indicador_codigo: str | None = None


@api.get("/planos")
def planos(u=Depends(S.usuario_atual), con=Depends(con_dep)):
    out = db.linhas(con, "SELECT * FROM governanca_plano_acao ORDER BY id DESC")
    for p in out:
        acomp = PL.verificar(p, HOJE.isoformat())
        if acomp:
            p["acompanhamento"] = acomp
            p["valor_atual"] = acomp["valor_atual"]
            p["verificacao"] = acomp["resultado"]
        p["vencido"] = p["prazo"] < HOJE.isoformat() and p["situacao"] != "concluído"
    return out


@api.post("/planos")
def criar_plano(p: Plano, u=Depends(S.exigir_perfis("gestor", "coord_aps", "vigilancia", "farmacia", "planejamento")), con=Depends(con_dep)):
    inicial = periodo = None
    if p.indicador_codigo in I.fichas():
        atual = I.calcular(p.indicador_codigo)["atual"] or {}
        if isinstance(atual.get("valor"), (int, float)):
            inicial, periodo = atual["valor"], atual["periodo"]
    cur = con.execute("INSERT INTO governanca_plano_acao (alerta_codigo,titulo,acao,responsavel,prazo,situacao,indicador_codigo,valor_inicial,criado_em,periodo_inicial) VALUES (?,?,?,?,?,?,?,?,?,?)",
                      (p.alerta_codigo, p.titulo, p.acao, p.responsavel, p.prazo, "a iniciar", p.indicador_codigo, inicial, HOJE.isoformat(), periodo))
    con.commit()
    return {"id": cur.lastrowid}


class Situacao(BaseModel):
    situacao: str


@api.patch("/planos/{pid}")
def atualizar_plano(pid: int, s: Situacao, u=Depends(S.exigir_perfis("gestor", "coord_aps", "vigilancia", "farmacia", "planejamento")), con=Depends(con_dep)):
    con.execute("UPDATE governanca_plano_acao SET situacao=? WHERE id=?", (s.situacao, pid))
    con.commit()
    return {"ok": True}


# ------------------------------------------------------------------ módulos
@api.get("/m/m1/vigilancia")
def vigilancia(u=Depends(S.usuario_atual)):
    ind = _ind_dict(MOD.ativos())
    pec = R.tidy("sinan/acidentes_animais_peconhentos_por_tipo.csv")
    tipos: dict[str, float] = {}
    for r in pec:
        if r["ano"] >= HOJE.year - 5 and r["categoria"] not in ("Ign/Branco",):
            tipos[r["categoria"]] = tipos.get(r["categoria"], 0) + (r["valor"] or 0)
    agravos = {"Dengue (prováveis)": R.sinan_ano("dengue_casos_provaveis_por_classificacao.csv"),
               "Animais peçonhentos": R.sinan_ano("acidentes_animais_peconhentos_por_tipo.csv"),
               "Tuberculose": R.sinan_ano("tuberculose_casos_por_tipo_entrada.csv"),
               "Violência": R.sinan_ano("violencia_interpessoal_autoprovocada_notificacoes_por_sexo.csv"),
               "Sífilis em gestante": R.sinan_ano("sifilis_em_gestante_casos.csv"),
               "Sífilis congênita": R.sinan_ano("sifilis_congenita_casos.csv")}
    return {"indicadores": [ind[c] for c in ("VAC_PENTA", "VAC_POLIO", "VAC_BCG", "VAC_TRIPLICE", "NV_7CONS", "NV_MAE_ADOLESC",
                                             "NV_BAIXO_PESO", "OBITOS_TOTAL", "OBITOS_INFANTIS", "OBITOS_EXTERNAS", "PECONHENTOS_TAXA", "MALARIA_AUTOCTONE") if c in ind],
            "agravos": [{"agravo": k, "serie": [{"ano": a, "valor": v} for a, v in s.items() if a >= 2015]} for k, s in agravos.items()],
            "diagrama": VIG.agravos(HOJE.year),
            "peconhentos_por_tipo": [{"tipo": k, "total": v} for k, v in sorted(tipos.items(), key=lambda x: -x[1])],
            "malaria_amapa": R.malaria_amapa(2024), "nascimentos_previsao": P.nascimentos_proximo_ano(),
            "fontes": [R.fonte("sinan/acidentes_animais_peconhentos_por_tipo.csv"), R.fonte("malaria/malaria_amapa_casos_autoctones_por_municipio_infeccao.csv")]}


@api.get("/m/m2/financiamento")
def financiamento(u=Depends(S.usuario_atual)):
    ind = _ind_dict(MOD.ativos())
    cofin = yaml.safe_load((config.PARAMETROS / "cofinanciamento_aps.yaml").read_text(encoding="utf-8"))
    pag: dict[str, float] = {}
    for p in R.pagamentos_aps():
        pag[p["parcela"]] = pag.get(p["parcela"], 0) + p["valor"]
    return {"indicadores": [ind[c] for c in ("PREV_PRENATAL", "PREV_SIFILIS_HIV", "PREV_ODONTO_GEST", "PREV_CITOPATOLOGICO",
                                             "PREV_VACINA", "PREV_HIPERTENSAO", "PREV_DIABETES") if c in ind],
            "classificacao": ind.get("COFIN_QUALIDADE"), "isf": R.isf(), "fns_aps": ind.get("FNS_APS"),
            "pagamentos_parcela": [{"parcela": k, "valor": round(v, 2)} for k, v in sorted(pag.items())],
            "equipes": [e for e in R.equipes()], "cadastro_equipes": R.cadastro_por_equipe()[-2:],
            "parametros": cofin, "fonte_pagamentos": R.fonte("aps/egestor_financiamento_aps_por_plano_orcamentario_cutias.csv")}


@api.get("/m/m3/farmacia")
def farmacia(u=Depends(S.usuario_atual), con=Depends(con_dep)):
    par = yaml.safe_load((config.PARAMETROS / "compras.yaml").read_text(encoding="utf-8"))
    return {"itens": P.compras_antecipadas(con), "parametros": par, "referencia": R.compras_referencia_medicamentos(),
            "fonte_referencia": R.fonte("compras/precos_referencia_medicamentos.csv")}


@api.get("/m/m4/pessoas")
def m4_pessoas(u=Depends(S.usuario_atual), con=Depends(con_dep)):
    from inteligencia import custos as C
    ativos = MOD.ativos()
    return {"indicadores": [I.calcular("PROD_ENFERMAGEM_MES")], "pessoas": C.pessoas(con),
            "alertas": [a for a in A.gerar_alertas(ativos, con) if "M4" in a["modulos"]]}


@api.get("/m/m5/custos")
def m5_custos(u=Depends(S.usuario_atual), con=Depends(con_dep)):
    from inteligencia import custos as C
    ativos = MOD.ativos()
    return {"indicadores": [I.calcular("GASTO_SAUDE_ATEND")], "gasto": C.gasto_saude_real(), "frota": C.frota(con), "tfd": C.tfd(con),
            "alertas": [a for a in A.gerar_alertas(ativos, con) if "M5" in a["modulos"]]}


@api.get("/m/m6/planejamento")
def planejamento(u=Depends(S.usuario_atual)):
    ind = _ind_dict(MOD.ativos())
    prazos = yaml.safe_load((config.PARAMETROS / "prazos.yaml").read_text(encoding="utf-8"))
    grupos: dict[str, dict] = {}
    for r in R.fns_por_grupo():
        grupos.setdefault(r["grupo"], {})[r["ano"]] = grupos.get(r["grupo"], {}).get(r["ano"], 0) + r["valor"]
    return {"asps": ind.get("FIN_ASPS"), "projecao_asps": P.aplicacao_saude(), "fns_total": ind.get("FNS_TOTAL"),
            "fns_grupos": [{"grupo": g, "serie": [{"ano": a, "valor": round(v, 2)} for a, v in sorted(s.items())]} for g, s in grupos.items()],
            "instrumentos": R.digisus(), "vencidos": I.instrumentos_vencidos(), "prazos": prazos,
            "fontes": [R.fonte("siops/digisus_instrumentos_planejamento_cutias.csv"), R.fonte("fns/fns_repasses_cutias_anual_por_bloco_grupo.csv")]}


@api.get("/m/m7/regulacao")
def regulacao(u=Depends(S.usuario_atual)):
    ind = _ind_dict(MOD.ativos())
    caps: dict[str, float] = {}
    ano = max(r["ano"] for r in R.internacoes() if isinstance(r["ano"], int) and r["ano"] < HOJE.year)
    for r in R.internacoes():
        if r["ano"] == ano:
            caps[r["categoria"]] = caps.get(r["categoria"], 0) + (r["valor"] or 0)
    return {"internacoes": ind.get("SIH_INTERNACOES"), "producao": ind.get("SIA_PRODUCAO"), "ano_capitulos": ano,
            "capitulos": [{"capitulo": k, "valor": v} for k, v in sorted(caps.items(), key=lambda x: -x[1]) if v][:8],
            "fonte": R.fonte("sih_sia/sih_internacoes_por_capitulo_cid10.csv")}


@api.get("/m/m9/compras")
def compras(u=Depends(S.usuario_atual)):
    ind = _ind_dict(MOD.ativos())
    return {"precos": R.compras_precos_equipamentos(), "contratacoes": R.compras_contratacoes(), "fornecedores": R.compras_fornecedores(),
            "acima_ref": ind.get("COMPRAS_ACIMA_REF"), "contratos_pncp": ind.get("COMPRAS_CONTRATOS_PNCP"),
            "cnpjs": {"prefeitura": "34.925.198/0001-36", "fms": "12.008.067/0001-51"},
            "fonte": R.fonte("compras/contratacoes_cutias_pncp.csv")}


def _pauta(al, planos_):
    p = [f"Alerta: {a['titulo']}" for a in al if a["prioridade"] == 1]
    p += [f"Ação vencida: {x['titulo']} ({x['responsavel']})" for x in planos_ if x["vencido"]]
    p += [f"Acompanhar: {x['titulo']} – {x['situacao']}" for x in planos_ if not x["vencido"]]
    return p


@api.get("/m/m8/sala")
def sala(u=Depends(S.usuario_atual), con=Depends(con_dep)):
    al = A.gerar_alertas(MOD.ativos(), con)
    pl = planos(u, con)
    return {"pauta": _pauta(al, pl), "alertas": al, "planos": pl,
            "decisoes": db.linhas(con, "SELECT * FROM governanca_decisao ORDER BY id DESC"),
            "indicadores": [i for i in I.calcular_todos(MOD.ativos()) if i["semaforo"] in ("vermelho", "verde")][:12]}


class Decisao(BaseModel):
    texto: str
    responsavel: str


@api.post("/m/m8/decisoes")
def decidir(d: Decisao, u=Depends(S.exigir_perfis("gestor", "coord_aps", "vigilancia", "planejamento")), con=Depends(con_dep)):
    con.execute("INSERT INTO governanca_decisao (data,texto,responsavel) VALUES (?,?,?)", (HOJE.isoformat(), d.texto, d.responsavel))
    con.commit()
    return {"ok": True}


@api.get("/m/m8/ata.docx")
def ata(u=Depends(S.usuario_atual), con=Depends(con_dep)):
    s = sala(u, con)
    return Response(G.ata(s["decisoes"], s["pauta"]), media_type=DOCX, headers={"Content-Disposition": 'attachment; filename="ata-sala-inteligencia.docx"'})


# ------------------------------------------------------------------ relatórios
@api.get("/relatorios")
def relatorios(u=Depends(S.usuario_atual)):
    ativos = MOD.ativos()
    return [{"codigo": k, **v} for k, v in G.CATALOGO.items() if set(v["modulos"]).issubset(ativos)]


@api.get("/relatorios/{codigo}.docx")
def relatorio(codigo: str, u=Depends(S.usuario_atual), con=Depends(con_dep)):
    ativos = MOD.ativos()
    cat = G.CATALOGO.get(codigo)
    if not cat or not set(cat["modulos"]).issubset(ativos):
        raise HTTPException(403, "Relatório indisponível: módulo não contratado")
    al = A.gerar_alertas(ativos, con)
    ind = _ind_dict(ativos)
    ctx = {"alertas": al, "indicadores": ind, "resumo": T.resumo_semana(al, ind), "compras": P.compras_antecipadas(con) if "M3" in ativos else []}
    return Response(G.FUNCOES[codigo](ctx), media_type=DOCX, headers={"Content-Disposition": f'attachment; filename="{codigo}.docx"'})


# ------------------------------------------------------------------ importação assistida (Etapa 5)
IMPORTA = ("admin_ti", "gestor", "coord_aps", "vigilancia", "farmacia", "planejamento")
EXEMPLOS = config.RAIZ / "exemplos" / "importacao"


def _sem_registros(r: dict) -> dict:
    return {k: v for k, v in r.items() if not k.startswith("_")}


@api.get("/importacao")
def importacao(u=Depends(S.exigir_perfis(*IMPORTA)), con=Depends(con_dep)):
    return {"layouts": IMP.layouts_publicos(), "padroes_identificacao": IMP.padroes_identificacao(),
            "limite_mb": IMP.LIMITE_BYTES // (1024 * 1024), "municipio_ibge6": str(R.municipio()["codigo_ibge"])[:6],
            "historico": db.linhas(con, "SELECT * FROM governanca_execucao_etl WHERE fonte LIKE 'Importação:%' ORDER BY id DESC LIMIT 30"),
            "pendentes": [p.name for p in IMP.pendentes()],
            "exemplos": sorted(p.name for p in EXEMPLOS.iterdir() if p.suffix.lower() in IMP.TIPOS_ACEITOS) if EXEMPLOS.exists() else []}


@api.get("/importacao/exemplo/{nome}")
def importacao_exemplo(nome: str, u=Depends(S.exigir_perfis(*IMPORTA))):
    arq = EXEMPLOS / nome
    if "/" in nome or ".." in nome or not arq.is_file() or arq.suffix.lower() not in IMP.TIPOS_ACEITOS:
        raise HTTPException(404, "Exemplo não encontrado.")
    return Response(arq.read_bytes(), media_type="application/octet-stream")


@api.post("/importacao/previa")
async def importacao_previa(request: Request, nome: str, layout: str | None = None, u=Depends(S.exigir_perfis(*IMPORTA)), con=Depends(con_dep)):
    conteudo = await request.body()
    try:
        r = IMP.analisar(nome, conteudo, layout)
    except IMP.ErroImportacao as e:
        raise HTTPException(422, str(e))
    r["ja_carregado_em"] = IMP.ja_carregado(con, r["hash"])
    if r["reconhecido"] and r["validas"] and not r["ja_carregado_em"]:
        IMP.guardar_na_entrada(nome, conteudo)
    return _sem_registros(r)


@api.post("/importacao/carregar/{hash_arq}")
def importacao_carregar(hash_arq: str, layout: str | None = None, u=Depends(S.exigir_perfis(*IMPORTA)), con=Depends(con_dep)):
    pasta = config.ENTRADA / ".previa"
    arq = next((p for p in pasta.glob(f"{hash_arq[:12]}_*")), None) if pasta.exists() and hash_arq.isalnum() else None
    if not arq:
        raise HTTPException(404, "A prévia deste arquivo expirou. Envie o arquivo de novo.")
    nome = arq.name.split("_", 1)[1]
    try:
        return _sem_registros(IMP.carregar(con, nome, arq.read_bytes(), u["sub"], layout, origem=arq))
    except IMP.ErroImportacao as e:
        raise HTTPException(422, str(e))


@api.post("/importacao/pasta")
def importacao_pasta(u=Depends(S.exigir_perfis("admin_ti", "gestor")), con=Depends(con_dep)):
    return {"resultado": IMP.processar_pasta(con, u["sub"])}


# ------------------------------------------------------------------ administração
@api.get("/admin/logs")
def logs(u=Depends(S.exigir_perfis("admin_ti", "gestor")), con=Depends(con_dep)):
    return {"acessos": db.linhas(con, "SELECT * FROM governanca_log_acesso ORDER BY id DESC LIMIT 100"),
            "ia": db.linhas(con, "SELECT * FROM governanca_log_ia ORDER BY id DESC LIMIT 50"),
            "etl": db.linhas(con, "SELECT * FROM governanca_execucao_etl ORDER BY id")}


app.include_router(api)

# Frontend compilado (PWA) servido pela própria API
if config.FRONT_DIST.exists():
    app.mount("/assets", StaticFiles(directory=config.FRONT_DIST / "assets"), name="assets")

    @app.get("/{caminho:path}", include_in_schema=False)
    def spa(caminho: str):
        arq = config.FRONT_DIST / caminho
        if caminho and arq.is_file():
            return FileResponse(arq)
        return FileResponse(config.FRONT_DIST / "index.html")
