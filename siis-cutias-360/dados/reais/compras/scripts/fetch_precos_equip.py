import json,subprocess,time,sys
OUT="/home/user/OBRAS-SAUDE/siis-cutias-360/dados/reais/compras/raw/precos_referencia"
def get(url):
    for t in range(4):
        r=subprocess.run(["curl","-s","-m","180","-w","\n%{http_code}",url],capture_output=True,text=True)
        b,_,c=r.stdout.rpartition("\n")
        if c=="200": return json.loads(b)
        time.sleep(5)
    print("FAIL",c,url,b[:200],file=sys.stderr); return None
for pdm in [6960,12670]:
    rows=[];p=1
    while p<=20:
        d=get(f"https://dadosabertos.compras.gov.br/modulo-pesquisa-preco/1_consultarMaterial?pagina={p}&tamanhoPagina=500&tipo=codigoPdm&codigo={pdm}&dataCompraInicio=2025-01-01&dataCompraFim=2026-12-17")
        if not d: break
        rows+=d['resultado']; print(pdm,p,d.get('totalRegistros'),d.get('paginasRestantes'),flush=True)
        if d.get('paginasRestantes',0)==0: break
        p+=1
    json.dump(rows,open(f"{OUT}/pdm_{pdm}_brasil_2025_2026.json","w"),ensure_ascii=False)
