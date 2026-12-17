"""Aceite da Etapa 5: importar um exemplo de cada fonte, tratar erro de layout e nunca gravar dado pessoal."""
import sqlite3
from pathlib import Path

import pytest

from app import config
from etl import importar as IMP
from sintetico.exemplos_importacao import gerar

DESTINO: Path = Path()
ERROS = {"layout_desconhecido.csv", "sinan_faltando_coluna.csv"}


@pytest.fixture(autouse=True)
def entrada_temporaria(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "ENTRADA", tmp_path / "entrada")
    monkeypatch.setattr(IMP, "PROCESSADOS", tmp_path / "entrada" / "processados")
    global DESTINO
    DESTINO = tmp_path / "exemplos"
    gerar(DESTINO)
    monkeypatch.setattr("app.main.EXEMPLOS", DESTINO)
    yield


def _exemplos():
    return sorted(p for p in DESTINO.iterdir() if p.suffix.lower() in IMP.TIPOS_ACEITOS)


def test_ha_um_exemplo_para_cada_layout():
    codigos = {IMP.analisar(p.name, p.read_bytes())["layout"]["codigo"] for p in _exemplos() if p.name not in ERROS}
    assert codigos == {l["codigo"] for l in IMP.layouts()}


def test_importa_um_exemplo_de_cada_fonte_e_move_para_processados():
    con = sqlite3.connect(config.DB_PATH)
    for p in _exemplos():
        if p.name in ERROS:
            continue
        copia = config.ENTRADA / p.name
        copia.parent.mkdir(parents=True, exist_ok=True)
        copia.write_bytes(p.read_bytes())
    res = IMP.processar_pasta(con, "teste")
    assert all(r["situacao"] == "ok" for r in res), res
    assert len(res) == len(IMP.layouts())
    assert IMP.pendentes() == []
    assert len(list(IMP.PROCESSADOS.iterdir())) == len(res)
    n = con.execute("SELECT COUNT(*) FROM governanca_execucao_etl WHERE fonte LIKE 'Importação:%' AND situacao='ok'").fetchone()[0]
    assert n == len(res)
    # rastreabilidade em cada linha
    linha = con.execute("SELECT _arquivo_origem, _hash, _data_extracao FROM bronze_import_sinan LIMIT 1").fetchone()
    assert linha[0].endswith(".dbf") and len(linha[1]) == 64 and linha[2]


def test_erro_de_layout_tratado_sem_quebrar():
    con = sqlite3.connect(config.DB_PATH)
    for nome in ERROS:
        (config.ENTRADA).mkdir(parents=True, exist_ok=True)
        (config.ENTRADA / nome).write_bytes((DESTINO / nome).read_bytes())
    res = {r["arquivo"]: r for r in IMP.processar_pasta(con)}
    assert res["sinan_faltando_coluna.csv"]["situacao"] == "erro"
    assert "ID_AGRAVO" in res["sinan_faltando_coluna.csv"]["mensagem"]
    assert "Não reconheci" in res["layout_desconhecido.csv"]["mensagem"]
    assert con.execute("SELECT COUNT(*) FROM governanca_execucao_etl WHERE situacao='erro'").fetchone()[0] >= 2


def test_formato_nao_aceito_e_arquivo_vazio():
    with pytest.raises(IMP.ErroImportacao, match="não aceito"):
        IMP.analisar("planilha.pdf", b"%PDF")
    with pytest.raises(IMP.ErroImportacao, match="vazio"):
        IMP.analisar("vazio.csv", b"")


def test_colunas_pessoais_nunca_chegam_ao_banco():
    con = sqlite3.connect(config.DB_PATH)
    for nome in ["sinan_notificacoes_exemplo.dbf", "sisreg_fila_exemplo.csv", "prefeitura_folha_exemplo.xlsx", "sivep_malaria_exemplo.csv"]:
        r = IMP.carregar(con, nome, (DESTINO / nome).read_bytes(), "teste")
        assert r["colunas_descartadas"], nome
        assert all("FICTICIO" not in str(v) for linha in r["previa"] for v in linha.values())
    for tab in ["bronze_import_sinan", "bronze_import_sisreg_fila", "bronze_import_prefeitura_folha", "bronze_import_sivep_malaria"]:
        cols = [c[1] for c in con.execute(f"PRAGMA table_info({tab})")]
        assert not any(IMP.chave(c).startswith(("NM_", "NOME")) or "CPF" in IMP.chave(c) or "CNS" in IMP.chave(c) for c in cols), (tab, cols)
        dump = " ".join(str(v) for row in con.execute(f"SELECT * FROM {tab}") for v in row)
        assert "FICTICIO" not in dump and "000.000.000-00" not in dump


def test_mesmo_arquivo_nao_e_carregado_duas_vezes():
    con = sqlite3.connect(config.DB_PATH)
    dados = (DESTINO / "pni_doses_exemplo.csv").read_bytes()
    IMP.carregar(con, "pni.csv", dados, "teste")
    with pytest.raises(IMP.ErroImportacao, match="já foi carregado"):
        IMP.carregar(con, "pni.csv", dados, "teste")


def test_linhas_invalidas_ficam_de_fora_e_aviso_de_outro_municipio():
    r = IMP.analisar("sivep.csv", (DESTINO / "sivep_malaria_exemplo.csv").read_bytes())
    assert r["rejeitadas"] == 1 and r["problemas"][0]["coluna"] == "DT_NOTIF"
    r = IMP.analisar("sinan.dbf", (DESTINO / "sinan_notificacoes_exemplo.dbf").read_bytes())
    assert any("outro município" in a for a in r["avisos"])


def test_api_previa_e_carga(cliente, entrar):
    h = entrar("gestor")
    meta = cliente.get("/api/importacao", headers=h).json()
    assert len(meta["layouts"]) == len(IMP.layouts()) and "sinan_notificacoes_exemplo.dbf" in meta["exemplos"]
    dados = cliente.get("/api/importacao/exemplo/horus_estoque_exemplo.csv", headers=h).content
    r = cliente.post("/api/importacao/previa?nome=horus.csv", content=dados, headers=h)
    assert r.status_code == 200 and r.json()["reconhecido"] and "_registros" not in r.json()
    c = cliente.post(f"/api/importacao/carregar/{r.json()['hash']}", headers=h)
    assert c.status_code == 200, c.text
    assert c.json()["carregadas"] == 10 and "processados" in c.json()["movido_para"]
    ruim = cliente.post("/api/importacao/previa?nome=x.csv", content=(DESTINO / "layout_desconhecido.csv").read_bytes(), headers=h)
    assert ruim.status_code == 200 and not ruim.json()["reconhecido"]
    assert cliente.post("/api/importacao/previa?nome=x.pdf", content=b"x", headers=h).status_code == 422


def test_api_importacao_restrita_por_perfil(cliente, entrar):
    assert cliente.get("/api/importacao", headers=entrar("conselho")).status_code == 403


def test_backup_com_teste_de_restauracao(tmp_path):
    from etl import rotina
    con = sqlite3.connect(config.DB_PATH)
    for _ in range(3):
        r = rotina.backup(con, tmp_path / "bk", manter=2)
    assert r["ok"] and r["tabelas"] > 10
    assert len(list((tmp_path / "bk").glob("siis-*.sqlite"))) <= 2
    cop = sqlite3.connect(r["arquivo"])
    assert cop.execute("SELECT COUNT(*) FROM governanca_usuario").fetchone()[0] > 0
    assert con.execute("SELECT COUNT(*) FROM governanca_execucao_etl WHERE fonte='Backup do banco' AND situacao='ok'").fetchone()[0] == 3


def test_falha_ao_mover_nao_grava_nada_e_nao_para_os_outros(monkeypatch):
    import shutil as sh
    con = sqlite3.connect(config.DB_PATH)
    config.ENTRADA.mkdir(parents=True, exist_ok=True)
    for n in ["horus_estoque_exemplo.csv", "pni_doses_exemplo.csv"]:
        (config.ENTRADA / n).write_bytes((DESTINO / n).read_bytes())
    real = sh.move

    def move(src, dst):
        if "horus" in str(src):
            raise PermissionError(13, "Permission denied")
        return real(src, dst)
    monkeypatch.setattr(IMP.shutil, "move", move)
    res = {r["arquivo"]: r for r in IMP.processar_pasta(con)}
    assert res["horus_estoque_exemplo.csv"]["situacao"] == "erro" and "Nada foi gravado" in res["horus_estoque_exemplo.csv"]["mensagem"]
    assert res["pni_doses_exemplo.csv"]["situacao"] == "ok"
    assert not con.execute("SELECT name FROM sqlite_master WHERE name='bronze_import_horus_estoque'").fetchone() or \
        con.execute("SELECT COUNT(*) FROM bronze_import_horus_estoque").fetchone()[0] == 0
