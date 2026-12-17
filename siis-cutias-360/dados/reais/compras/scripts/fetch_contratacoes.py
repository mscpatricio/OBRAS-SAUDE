import json, subprocess, sys, time
OUT="/home/user/OBRAS-SAUDE/siis-cutias-360/dados/reais/compras/raw"
def get(url):
    for t in range(3):
        r=subprocess.run(["curl","-s","-m","180","-w","\n%{http_code}",url],capture_output=True,text=True)
        body,_,code=r.stdout.rpartition("\n")
        if code=="200": return json.loads(body)
        if code=="204": return None
        time.sleep(3)
    print("FAIL",code,url,body[:200],file=sys.stderr); return "FAIL"
allc=[]; log=[]
for ano in [2023,2024,2025,2026]:
  for mod in range(1,14):
    p=1
    while True:
      url=f"https://pncp.gov.br/api/consulta/v1/contratacoes/publicacao?dataInicial={ano}0101&dataFinal={ano}1231&codigoModalidadeContratacao={mod}&uf=AP&codigoMunicipioIbge=1600212&pagina={p}&tamanhoPagina=50"
      d=get(url)
      if d in (None,"FAIL"): log.append((ano,mod,str(d))); break
      allc+=d["data"]; log.append((ano,mod,p,len(d["data"])))
      if p>=d.get("totalPaginas",1): break
      p+=1
json.dump(allc,open(OUT+"/pncp_contratacoes_cutias_2023_2026.json","w"),ensure_ascii=False,indent=1)
print(len(allc)); print(log)
