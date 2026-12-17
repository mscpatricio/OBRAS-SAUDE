import json, subprocess, sys, time
OUT="/home/user/OBRAS-SAUDE/siis-cutias-360/dados/reais/compras/raw"
def get(url):
    code=body=""
    for t in range(3):
        r=subprocess.run(["curl","-s","-m","180","-w","\n%{http_code}",url],capture_output=True,text=True)
        body,_,code=r.stdout.rpartition("\n")
        if code=="200": return json.loads(body)
        if code=="204": return None
        time.sleep(3)
    print("FAIL",code,url,body[:300],file=sys.stderr); return "FAIL"
def paged(base):
    res=[];p=1
    while True:
        d=get(base+f"&pagina={p}")
        if d in (None,"FAIL"): return res,str(d) if p==1 else "ok"
        res+=d["data"]
        if p>=d.get("totalPaginas",1): return res,"ok"
        p+=1
CN={"34925198000136":"municipio","12008067000151":"fms","34947879000103":"camara"}
log={}
# contratacoes FMS by cnpj
fms=[]
for ano in [2023,2024,2025,2026]:
  for mod in range(1,14):
    r,s=paged(f"https://pncp.gov.br/api/consulta/v1/contratacoes/publicacao?dataInicial={ano}0101&dataFinal={ano}1231&codigoModalidadeContratacao={mod}&cnpj=12008067000151&tamanhoPagina=50")
    fms+=r; log[f"contratacoes_fms_{ano}_{mod}"]=(s,len(r))
json.dump(fms,open(OUT+"/pncp_contratacoes_fms_2023_2026.json","w"),ensure_ascii=False,indent=1)
for kind,ep,par in [("contratos","contratos","cnpjOrgao"),("atas","atas","cnpj")]:
  for cnpj in ["34925198000136","12008067000151"]:
    allr=[]
    for ano in [2023,2024,2025,2026]:
      r,s=paged(f"https://pncp.gov.br/api/consulta/v1/{ep}?dataInicial={ano}0101&dataFinal={ano}1231&{par}={cnpj}&tamanhoPagina=50")
      allr+=r; log[f"{kind}_{cnpj}_{ano}"]=(s,len(r))
    json.dump(allr,open(OUT+f"/pncp_{kind}_{CN[cnpj]}_2023_2026.json","w"),ensure_ascii=False,indent=1)
json.dump(log,open(OUT+"/_log_fetch2.json","w"),indent=1)
print(json.dumps({k:v for k,v in log.items() if v[1] or v[0] not in ('None',)},indent=0))
