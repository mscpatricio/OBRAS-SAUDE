"""Exporta um "retrato" da API para a versão de apresentação (sem servidor).

Uso (a partir de backend/):  python exportar_snapshot.py
Grava em frontend/public/snapshot/ todos os JSON das telas, por perfil quando a
tela muda com o perfil (LGPD), e as minutas .docx. Depois rode, em frontend/:
    npm run build:estatico
Só funciona em MODO_DEMO: o retrato contém apenas dados públicos e fictícios.
"""
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("MODO_DEMO", "true")
sys.path.insert(0, str(Path(__file__).parent))

from fastapi.testclient import TestClient  # noqa: E402

from app import config  # noqa: E402
from app.main import app  # noqa: E402

if not config.MODO_DEMO:
    raise SystemExit("Recusado: o retrato só pode ser exportado em modo demonstração.")

DESTINO = Path(__file__).resolve().parents[1] / "frontend" / "public" / "snapshot"
c = TestClient(app)


def entrar(login):
    r = c.post("/api/auth/entrar", json={"login": login, "senha": "demo"})
    r.raise_for_status()
    return {"Authorization": "Bearer " + r.json()["token"]}


def nome(caminho, sufixo=""):
    return caminho.lstrip("/").replace("/", "__") + sufixo


def salvar(caminho, h, sufixo="", ext=".json"):
    r = c.get("/api" + caminho, headers=h)
    if r.status_code != 200:
        print("  ignorado", caminho, r.status_code)
        return
    arq = DESTINO / (nome(caminho.replace(".docx", ""), sufixo) + ext)
    arq.write_bytes(r.content if ext == ".docx" else json.dumps(r.json(), ensure_ascii=False).encode())


def main():
    DESTINO.mkdir(parents=True, exist_ok=True)
    for f in DESTINO.iterdir():
        f.unlink()
    g = entrar("gestor")
    gerais = ["/meta", "/painel", "/rede", "/alertas", "/indicadores", "/planos", "/modulos", "/relatorios", "/admin/logs",
              "/m/m1/vigilancia", "/m/m2/financiamento", "/m/m3/farmacia", "/m/m6/planejamento", "/m/m7/regulacao",
              "/m/m8/sala", "/m/m9/compras", "/m/m4/pessoas", "/m/m5/custos", "/importacao"]
    for p in gerais:
        salvar(p, g)
    for i in c.get("/api/indicadores", headers=g).json():
        salvar("/indicadores/" + i["codigo"], g)
    # exemplos da importação em base64, para a tela testar no navegador sem servidor
    import base64
    from app import config as _cfg
    ex = _cfg.RAIZ / "exemplos" / "importacao"
    (DESTINO / "importacao__exemplos.json").write_text(json.dumps(
        {p.name: base64.b64encode(p.read_bytes()).decode() for p in sorted(ex.iterdir()) if p.suffix.lower() in (".csv", ".dbf", ".xlsx")}))
    (DESTINO / "usuarios-demo.json").write_text(json.dumps(c.get("/api/usuarios-demo").json(), ensure_ascii=False))
    # telas que mudam com o perfil (LGPD): gestor (nominal), conselho (só totais), equipe (só a própria equipe)
    nominais = ["/cuidado/gestantes", "/cuidado/criancas", "/cuidado/cronicos", "/qualidade", "/territorio"]
    for login, suf in [("gestor", ""), ("conselho", "__conselho"), ("equipe1", "__equipe")]:
        h = entrar(login)
        for p in nominais:
            salvar(p, h, suf)
    for r in c.get("/api/relatorios", headers=g).json():
        salvar(f"/relatorios/{r['codigo']}.docx", g, ext=".docx")
    salvar("/m/m8/ata.docx", g, ext=".docx")
    arqs = list(DESTINO.iterdir())
    print(f"{len(arqs)} arquivos em {DESTINO} ({sum(a.stat().st_size for a in arqs) // 1024} KB)")


if __name__ == "__main__":
    main()
