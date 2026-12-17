import json, subprocess, sys, time, os
OUT="/home/user/OBRAS-SAUDE/siis-cutias-360/dados/reais/compras/raw"
def get(url):
    code=body=""
    for t in range(3):
        r=subprocess.run(["curl","-s","-m","180","-w","\n%{http_code}",url],capture_output=True,text=True)
        body,_,code=r.stdout.rpartition("\n")
        if code=="200": return json.loads(body)
        if code in("204","404"): return None
        time.sleep(3)
    print("FAIL",code,url,body[:300],file=sys.stderr); return "FAIL"
files=sys.argv[1:]
comp=[]
for f in files: comp+=json.load(open(f))
os.makedirs(OUT+"/itens",exist_ok=True)
for c in comp:
    cnpj=c["orgaoEntidade"]["cnpj"]; ano=c["anoCompra"]; seq=c["sequencialCompra"]
    fn=f"{OUT}/itens/{cnpj}_{ano}_{seq}.json"
    if os.path.exists(fn): continue
    itens=[];p=1
    while True:
        d=get(f"https://pncp.gov.br/api/pncp/v1/orgaos/{cnpj}/compras/{ano}/{seq}/itens?pagina={p}&tamanhoPagina=500")
        if not isinstance(d,list) or not d: break
        itens+=d
        if len(d)<500: break
        p+=1
    for it in itens:
        if it.get("temResultado"):
            it["_resultados"]=get(f"https://pncp.gov.br/api/pncp/v1/orgaos/{cnpj}/compras/{ano}/{seq}/itens/{it['numeroItem']}/resultados")
    json.dump(itens,open(fn,"w"),ensure_ascii=False,indent=1)
    print(cnpj,ano,seq,len(itens),sum(1 for i in itens if i.get('_resultados')),flush=True)
