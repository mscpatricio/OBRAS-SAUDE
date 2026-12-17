"""Critérios de aceite do ROTEIRO.md aplicados ao MVP."""
import io
import time

import yaml
from docx import Document

from app import config


def test_saude(cliente):
    assert cliente.get("/api/saude").json()["status"] == "ok"


def test_senha_errada(cliente):
    assert cliente.post("/api/auth/entrar", json={"login": "gestor", "senha": "x"}).status_code == 401


def test_sem_token_recusa(cliente):
    assert cliente.get("/api/painel").status_code == 401


# --- LGPD (Etapa 8)
def test_conselho_nao_ve_nomes_nem_cns(cliente, entrar):
    h = entrar("conselho")
    for rota in ("gestantes", "criancas", "cronicos"):
        r = cliente.get(f"/api/cuidado/{rota}", headers=h).json()
        assert r["nominal"] is False and r["itens"] == [] and r["total"] > 0
    q = cliente.get("/api/qualidade", headers=h).json()
    assert all(p["nome_a"].count(".") >= 1 for p in q["pares"])


def test_equipe_so_ve_a_propria(cliente, entrar):
    h = entrar("equipe1")
    itens = cliente.get("/api/cuidado/gestantes", headers=h).json()["itens"]
    assert itens and {i["equipe_ine"] for i in itens} == {"0000033774"}


def test_acesso_nominal_gera_log(cliente, entrar):
    cliente.get("/api/cuidado/gestantes?motivo=busca ativa", headers=entrar("coord_aps"))
    logs = cliente.get("/api/admin/logs", headers=entrar("ti")).json()["acessos"]
    assert any(l["recurso"] == "gestantes" and l["nominal"] == 1 and l["motivo"] == "busca ativa" for l in logs)


# --- Parte D: módulos
def test_modulo_desligado_some_do_menu_painel_e_api(cliente, entrar):
    h = entrar("ti")
    assert cliente.post("/api/modulos/M8", json={"ativo": False}, headers=h).status_code == 200
    assert cliente.post("/api/modulos/M9", json={"ativo": False}, headers=h).status_code == 200
    meta = cliente.get("/api/meta", headers=h).json()
    assert "M9" not in meta["ativos"] and "compras" not in meta["telas"]
    assert cliente.get("/api/m/m9/compras", headers=h).status_code == 403
    assert cliente.get("/api/m/m9/compras", headers=h).json()["detail"] == "Módulo não contratado"
    painel = cliente.get("/api/painel", headers=h).json()
    assert all(c["modulo"] != "M9" for c in painel["cartoes"])
    assert all("M9" not in a["modulos"] for a in cliente.get("/api/alertas", headers=h).json())
    assert cliente.get("/api/relatorios/compras.docx", headers=h).status_code == 403


def test_ativar_m3_com_m1_liga_cruzamento_peconhentos_soro(cliente, entrar):
    h = entrar("ti")
    cliente.post("/api/modulos/M3", json={"ativo": False}, headers=h)
    codigos = {a["codigo"] for a in cliente.get("/api/alertas", headers=h).json()}
    assert "CRZ_PECONHENTOS_SORO" not in codigos
    cliente.post("/api/modulos/M3", json={"ativo": True}, headers=h)
    codigos = {a["codigo"] for a in cliente.get("/api/alertas", headers=h).json()}
    assert "CRZ_PECONHENTOS_SORO" in codigos


def test_licenca_adulterada_nao_ativa(cliente, entrar):
    from app import db, modulos
    con = db.conectar()
    # licença legítima de M4 DESLIGADO (assinada pelo fornecedor)...
    con.execute("UPDATE governanca_licenca SET ativo=0, assinatura=? WHERE modulo='M4'",
                (modulos.assinar("1600212", "M4", 0, "2026-12-01", "2027-11-30"),))
    con.commit()
    assert "M4" not in modulos.ativos(con)
    # ...e alguém liga direto no banco, sem nova assinatura: continua desligado
    con.execute("UPDATE governanca_licenca SET ativo=1 WHERE modulo='M4'")
    con.commit()
    assert "M4" not in modulos.ativos(con)


def test_perfil_sem_permissao_nao_ativa_modulo(cliente, entrar):
    assert cliente.post("/api/modulos/M4", json={"ativo": True}, headers=entrar("conselho")).status_code == 403


# --- Qualidade dos dados (Etapa 6)
def test_encontra_duplicados_e_cns_invalidos_plantados(cliente, entrar):
    q = cliente.get("/api/qualidade", headers=entrar("gestor")).json()
    assert q["demonstracao"]["duplicidades_automaticas"] >= 38
    assert q["demonstracao"]["cns_invalidos"] == 24
    assert q["demonstracao"]["pares_para_revisao"] >= 1
    assert any(p["acao"] == "revisar" for p in q["pares"])


# --- Camada semântica (Etapa 7)
def test_indicadores_em_menos_de_1_minuto_e_com_ficha(cliente, entrar):
    t = time.time()
    ind = cliente.get("/api/indicadores", headers=entrar("gestor")).json()
    assert time.time() - t < 60
    assert len(ind) >= 30
    for i in ind:
        assert i["ficha"].startswith("parametros/indicadores/") and i["fonte"]["arquivo"]


def test_metas_oficiais_do_cofinanciamento_marcadas_conferir():
    f = yaml.safe_load((config.PARAMETROS / "cofinanciamento_aps.yaml").read_text())
    assert f["situacao"] == "CONFERIR_NORMA"
    assert all(c["valor_oficial"] == "CONFERIR_NORMA" for c in f["componentes"])


def test_alterar_parametro_muda_calculo_sem_codigo():
    from inteligencia import indicadores as I
    arq = config.PARAMETROS / "fornecedor_score.yaml"
    orig = arq.read_text()
    try:
        assert I.calcular("COMPRAS_ACIMA_REF")["atual"]["valor"] == 4
        arq.write_text(orig.replace("limite_sobrepreco: 0.25", "limite_sobrepreco: 1.5"))
        assert I.calcular("COMPRAS_ACIMA_REF")["atual"]["valor"] == 2
    finally:
        arq.write_text(orig)


# --- Motor de inteligência e relatórios (Etapa 11)
def test_motor_detecta_cenarios(cliente, entrar):
    codigos = {a["codigo"] for a in cliente.get("/api/alertas", headers=entrar("gestor")).json()}
    for c in ("CRZ_APLICACAO_SAUDE", "CRZ_PRESTACAO_CONTAS", "CRZ_VACINA", "CRZ_ESTOQUE", "CRZ_COMPRAS_PRECO",
              "CRZ_COMBUSTIVEL", "CRZ_TFD", "CRZ_SUB_REGISTRO"):
        assert c in codigos


def test_alerta_tem_recomendacao_padronizada(cliente, entrar):
    for a in cliente.get("/api/alertas", headers=entrar("gestor")).json():
        r = a["recomendacao"]
        assert r["situacao"] and r["se_nada_for_feito"] and 2 <= len(r["opcoes"]) <= 4 and r["fontes"]


def test_relatorios_docx_abrem(cliente, entrar):
    h = entrar("gestor")
    for rel in cliente.get("/api/relatorios", headers=h).json():
        r = cliente.get(f"/api/relatorios/{rel['codigo']}.docx", headers=h)
        assert r.status_code == 200
        doc = Document(io.BytesIO(r.content))
        assert "MINUTA – REVISAR" in doc.sections[0].header.paragraphs[0].text
    assert cliente.get("/api/m/m8/ata.docx", headers=h).status_code == 200


def test_previsao_sempre_em_faixa(cliente, entrar):
    p = cliente.get("/api/painel", headers=entrar("gestor")).json()["previsao_atendimentos"]
    assert all(x["min"] <= x["valor"] <= x["max"] for x in p["previsao"])
    assert p["erro_medio_pct"] is not None


# --- Agir e aprender (Etapa 12)
def test_alerta_vira_plano_e_e_acompanhado(cliente, entrar):
    h = entrar("gestor")
    r = cliente.post("/api/planos", headers=h, json={"alerta_codigo": "CRZ_PRENATAL", "titulo": "Busca ativa de gestantes",
                                                     "acao": "ACS visitam gestantes sem consulta", "responsavel": "Coordenação APS",
                                                     "prazo": "2027-01-15", "indicador_codigo": "PREV_PRENATAL"})
    assert r.status_code == 200
    p = [x for x in cliente.get("/api/planos", headers=h).json() if x["id"] == r.json()["id"]][0]
    assert p["valor_inicial"] == 26.0 and "verificacao" in p


def test_sintetico_nunca_escreve_em_producao(tmp_path):
    import pytest
    from sintetico.gerar import gerar
    with pytest.raises(SystemExit):
        gerar(tmp_path / "producao.sqlite")


def test_combustivel_fora_do_padrao_so_no_veiculo_plantado(cliente, entrar):
    f = cliente.get("/api/m/m5/custos", headers=entrar("gestor")).json()["frota"]["veiculos"]
    fora = [v["identificacao"] for v in f if v["fora_do_padrao"]]
    assert fora == ["Voadeira eSF ribeirinha"]


def test_m5_desligado_some_da_api_e_dos_alertas(cliente, entrar):
    g = entrar("gestor")
    assert cliente.post("/api/modulos/M5", json={"ativo": False}, headers=g).status_code == 200
    assert cliente.get("/api/m/m5/custos", headers=g).status_code == 403
    codigos = {a["codigo"] for a in cliente.get("/api/alertas", headers=g).json()}
    assert not {"CRZ_COMBUSTIVEL", "CRZ_TFD"} & codigos
    cliente.post("/api/modulos/M5", json={"ativo": True}, headers=g)


def test_diagrama_de_controle_acha_os_anos_fora_do_padrao():
    """Dados reais do SINAN: dengue em 2024 e violência em 2022 passaram do limite da sua base."""
    from inteligencia import vigilancia as VIG
    d = {a["agravo"]: a for a in VIG.agravos(2026)["agravos"]}
    assert d["Dengue (prováveis)"]["anos_fora"][0]["ano"] == 2024
    assert 2022 in [x["ano"] for x in d["Violência"]["anos_fora"]]
    assert all(p["fora"] is None for a in d.values() for p in a["pontos"] if p["parcial"])  # ano corrente não é avaliado
    serie = {2015 + i: v for i, v in enumerate([1, 1, 1, 1, 1, 1, 1, 9])}
    r = VIG.diagrama(serie, 2022, {"anos_base": 7, "minimo_anos": 4, "desvios": 2, "limite_minimo_casos": 2})
    assert r["situacao"] == "acima do esperado" and r["ultimo"]["limite"] == 2  # desvio zero usa o mínimo
    serie[2022] = 2
    assert VIG.diagrama(serie, 2022, {"anos_base": 7, "minimo_anos": 4, "desvios": 2, "limite_minimo_casos": 2})["situacao"] == "dentro do esperado"


def test_plano_marca_funcionou_ou_nao_funcionou(cliente, entrar):
    planos = {p["indicador_codigo"]: p for p in cliente.get("/api/planos", headers=entrar("gestor")).json()}
    assert planos["NV_7CONS"]["verificacao"] == "funcionou"
    assert planos["PREV_HIPERTENSAO"]["verificacao"] == "não funcionou"
    assert planos["OBITOS_EXTERNAS"]["verificacao"] == "ainda sem melhora"  # menor é melhor: 8 -> 8
    assert planos["VAC_PENTA"]["verificacao"] == "aguardando dado novo"


def test_plano_novo_guarda_periodo_inicial(cliente, entrar):
    h = entrar("gestor")
    r = cliente.post("/api/planos", json={"alerta_codigo": "CRZ_PRENATAL", "titulo": "Teste", "acao": "x", "responsavel": "y", "prazo": "2027-12-31", "indicador_codigo": "NV_7CONS"}, headers=h)
    assert r.status_code == 200
    p = next(x for x in cliente.get("/api/planos", headers=h).json() if x["id"] == r.json()["id"])
    assert p["periodo_inicial"] == "2025" and p["verificacao"] == "aguardando dado novo"
