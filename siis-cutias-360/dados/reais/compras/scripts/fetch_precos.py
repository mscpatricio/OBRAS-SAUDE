import json,subprocess,time,sys
OUT="/home/user/OBRAS-SAUDE/siis-cutias-360/dados/reais/compras/raw/precos_referencia"
CAT={267502:"AAS 100mg",267503:"Acido folico 5mg",267506:"Albendazol 400mg",271089:"Amoxicilina 500mg",267140:"Azitromicina 500mg",267613:"Captopril 25mg",267691:"Metformina 850mg",267203:"Dipirona 500mg",268856:"Losartana 50mg",267712:"Omeprazol 20mg",267778:"Paracetamol 500mg",267674:"Hidroclorotiazida 25mg"}
UFS=["AP","PA","AM","RR","AC","RO","TO"]
def get(url):
    for t in range(4):
        r=subprocess.run(["curl","-s","-m","180","-w","\n%{http_code}",url],capture_output=True,text=True)
        b,_,c=r.stdout.rpartition("\n")
        if c=="200": return json.loads(b)
        time.sleep(5)
    print("FAIL",c,url,b[:200],file=sys.stderr); return None
for cod,nome in CAT.items():
    rows=[]
    for uf in UFS:
        p=1
        while True:
            d=get(f"https://dadosabertos.compras.gov.br/modulo-pesquisa-preco/1_consultarMaterial?pagina={p}&tamanhoPagina=500&tipo=codigoItemCatalogo&codigo={cod}&estado={uf}&dataCompraInicio=2025-01-01&dataCompraFim=2026-12-17")
            if not d: break
            rows+=d['resultado']
            if d.get('paginasRestantes',0)==0: break
            p+=1
    json.dump(rows,open(f"{OUT}/catmat_{cod}_norte_2025_2026.json","w"),ensure_ascii=False)
    print(cod,nome,len(rows),flush=True)
