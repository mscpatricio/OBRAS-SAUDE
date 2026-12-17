import json,glob,csv,os,re,statistics,collections
B="/home/user/OBRAS-SAUDE/siis-cutias-360/dados/reais/compras"
R=B+"/raw"
def mask(ni,tipo):
    ni=ni or ""
    d=re.sub(r'\D','',ni)
    if tipo=="PF" or len(d)==11:
        return "***.%s.%s-**"%(d[3:6],d[6:9]) if len(d)==11 else "PF-MASCARADO"
    return ni
def w(name,rows,cols):
    with open(f"{B}/{name}","w",newline="",encoding="utf-8") as f:
        wr=csv.DictWriter(f,fieldnames=cols,extrasaction="ignore"); wr.writeheader(); wr.writerows(rows)
    print(name,len(rows))
comp=json.load(open(R+"/pncp_contratacoes_cutias_2023_2026.json"))
comp.sort(key=lambda c:(c['anoCompra'],c['sequencialCompra']))
itens={}
for f in glob.glob(R+"/itens/*.json"):
    cn,a,s=os.path.basename(f)[:-5].split("_"); itens[(int(a),int(s))]=json.load(open(f))
SAUDE=re.compile(r'SA[UÚ]DE|SEMSA|MEDICAMENT|HOSPITAL|ODONTO',re.I)
def saude_flag(c,its):
    if SAUDE.search(c['objetoCompra']): return "sim (objeto)"
    hits=[i for i in its if re.search(r'ESTETOSC|ESFIGMO|AUTOCLAVE|NEBULIZ|DESFIBRIL|ODONTOL|GINECOL|DETECTOR FETAL|MACA ',i['descricao'],re.I)]
    if len(hits)>=3: return "sim (itens: equipamentos de saude)"
    return "nao"
rows=[]
for c in comp:
    its=itens.get((c['anoCompra'],c['sequencialCompra']),[])
    cn=c['orgaoEntidade']['cnpj']
    rows.append(dict(numero_controle_pncp=c['numeroControlePNCP'],cnpj_orgao=cn,orgao=c['orgaoEntidade']['razaoSocial'],unidade=c['unidadeOrgao']['nomeUnidade'],
      ano=c['anoCompra'],sequencial=c['sequencialCompra'],numero_compra=c['numeroCompra'],processo=c['processo'],modalidade=c['modalidadeNome'],
      srp_registro_preco=c['srp'],situacao=c['situacaoCompraNome'],objeto=c['objetoCompra'].replace("\n"," ").strip(),
      valor_total_estimado=c['valorTotalEstimado'],valor_total_homologado=c['valorTotalHomologado'],
      data_publicacao_pncp=c['dataPublicacaoPncp'][:10],data_abertura_proposta=(c['dataAberturaProposta'] or '')[:10],data_encerramento_proposta=(c['dataEncerramentoProposta'] or '')[:10],
      amparo_legal=c['amparoLegal']['nome'],n_itens=len(its),n_itens_com_resultado=sum(1 for i in its if i.get('_resultados')),
      relacionado_saude=saude_flag(c,its),link_sistema_origem=c.get('linkSistemaOrigem'),
      link_pncp=f"https://pncp.gov.br/app/editais/{cn}/{c['anoCompra']}/{c['sequencialCompra']}"))
saudemap={(r['ano'],r['sequencial']):r['relacionado_saude'] for r in rows}
w("contratacoes_cutias_pncp.csv",rows,list(rows[0].keys()))
irows=[];res_rows=[]
for c in comp:
    its=itens.get((c['anoCompra'],c['sequencialCompra']),[])
    for i in sorted(its,key=lambda x:x['numeroItem']):
        base=dict(numero_controle_pncp=c['numeroControlePNCP'],ano=c['anoCompra'],sequencial=c['sequencialCompra'],relacionado_saude=saudemap[(c['anoCompra'],c['sequencialCompra'])],
          numero_item=i['numeroItem'],descricao=i['descricao'].replace("\n"," ").strip(),material_ou_servico=i['materialOuServicoNome'],unidade=i['unidadeMedida'],
          quantidade=i['quantidade'],valor_unitario_estimado=i['valorUnitarioEstimado'],orcamento_sigiloso=i.get('orcamentoSigiloso'),situacao_item=i['situacaoCompraItemNome'])
        rs=[r for r in (i.get('_resultados') or []) if not r.get('dataCancelamento')]
        if not rs: irows.append(base); continue
        for r in rs:
            pf=r.get('tipoPessoa')=='PF'
            d=dict(base,fornecedor_ni=mask(r['niFornecedor'],r.get('tipoPessoa')),fornecedor_tipo=r.get('tipoPessoa'),
              fornecedor_nome=('PESSOA FISICA (nome omitido)' if pf else r['nomeRazaoSocialFornecedor']),
              porte_fornecedor=r.get('porteFornecedorNome'),quantidade_homologada=r['quantidadeHomologada'],valor_unitario_homologado=r['valorUnitarioHomologado'],
              valor_total_homologado=r['valorTotalHomologado'],data_resultado=r.get('dataResultado'),
              desconto_vs_estimado_pct=(round(100*(1-r['valorUnitarioHomologado']/i['valorUnitarioEstimado']),2) if i['valorUnitarioEstimado'] else None))
            irows.append(d); res_rows.append(d)
icols=["numero_controle_pncp","ano","sequencial","relacionado_saude","numero_item","descricao","material_ou_servico","unidade","quantidade","valor_unitario_estimado","orcamento_sigiloso","situacao_item","fornecedor_ni","fornecedor_tipo","fornecedor_nome","porte_fornecedor","quantidade_homologada","valor_unitario_homologado","valor_total_homologado","desconto_vs_estimado_pct","data_resultado"]
w("itens_cutias_pncp.csv",irows,icols)
agg=collections.OrderedDict()
cmap={(c['anoCompra'],c['sequencialCompra']):c for c in comp}
for r in res_rows:
    k=(r['numero_controle_pncp'],r['fornecedor_ni'])
    c=cmap[(r['ano'],r['sequencial'])]
    a=agg.setdefault(k,dict(numero_controle_pncp=r['numero_controle_pncp'],ano=r['ano'],processo=c['processo'],modalidade=c['modalidadeNome'],srp_registro_preco=c['srp'],
        objeto=c['objetoCompra'].replace("\n"," ")[:300],relacionado_saude=r['relacionado_saude'],fornecedor_ni=r['fornecedor_ni'],fornecedor_nome=r['fornecedor_nome'],
        porte_fornecedor=r['porte_fornecedor'],n_itens_vencidos=0,valor_total_homologado=0.0,data_resultado=r['data_resultado']))
    a['n_itens_vencidos']+=1; a['valor_total_homologado']=round(a['valor_total_homologado']+r['valor_total_homologado'],2)
w("vencedores_por_compra_cutias.csv",list(agg.values()),list(next(iter(agg.values())).keys()))
fs={}
for a in agg.values():
    f=fs.setdefault(a['fornecedor_ni'],dict(fornecedor_ni=a['fornecedor_ni'],fornecedor_nome=a['fornecedor_nome'],porte=a['porte_fornecedor'],n_compras=0,n_itens_vencidos=0,valor_total_homologado=0.0,valor_em_compras_saude=0.0,compras=[]))
    f['n_compras']+=1; f['n_itens_vencidos']+=a['n_itens_vencidos']; f['valor_total_homologado']=round(f['valor_total_homologado']+a['valor_total_homologado'],2)
    if a['relacionado_saude']!='nao': f['valor_em_compras_saude']=round(f['valor_em_compras_saude']+a['valor_total_homologado'],2)
    f['compras'].append(a['numero_controle_pncp'])
fl=sorted(fs.values(),key=lambda x:-x['valor_total_homologado'])
for f in fl: f['compras']=";".join(f['compras'])
w("fornecedores_resumo_cutias.csv",fl,list(fl[0].keys()))
atas=json.load(open(R+"/pncp_atas_municipio_2023_2026.json"))
w("atas_registro_preco_cutias.csv",atas,["numeroControlePNCPAta","numeroAtaRegistroPreco","anoAta","numeroControlePNCPCompra","cancelado","dataAssinatura","vigenciaInicio","vigenciaFim","dataPublicacaoPncp","objetoContratacao","cnpjOrgao","nomeOrgao"])
def tukey(vals):
    if len(vals)<4: return vals
    qq=statistics.quantiles(vals,n=4); iqr=qq[2]-qq[0]
    return [v for v in vals if qq[0]-1.5*iqr<=v<=qq[2]+1.5*iqr]
def q(v,p):
    if len(v)<2: return v[0] if v else None
    return statistics.quantiles(v,n=4)[0 if p==25 else 2]
MED={267502:6867420,267503:6867607,267506:6867926,271089:6868214,267140:6868572,267613:6868578,
     267691:6868648,267203:6868657,268856:6868668,267712:6868727,267778:6868728,267674:6868662}
cit={i['numeroItem']:i for i in itens[(2025,5)]}
prow=[]; detail=[]
for cod,nit in MED.items():
    d=json.load(open(f"{R}/precos_referencia/catmat_{cod}_norte_2025_2026.json"))
    ok=[r for r in d if r['siglaUnidadeFornecimento'] in ("COMPR","CAPS") and not float(r['capacidadeUnidadeFornecimento'] or 0) and float(r['precoUnitario'])>0]
    for r in ok:
        pf=len(re.sub(r'\D','',r['niFornecedor'] or ''))==11
        detail.append(dict(codigo_catmat=cod,descricao_catmat=r['descricaoItem'].strip(),estado=r['estado'],municipio=r['municipio'],uasg=r['codigoUasg'],nome_uasg=r['nomeUasg'],esfera=r['esfera'],
        id_compra=r['idCompra'],data_compra=r['dataCompra'],data_resultado=r['dataResultado'],unidade=r['siglaUnidadeFornecimento'],quantidade=float(r['quantidade']),preco_unitario=float(r['precoUnitario']),
        fornecedor_ni=mask(r['niFornecedor'],None),fornecedor_nome=('PESSOA FISICA (nome omitido)' if pf else r['nomeFornecedor']),marca=r.get('marca')))
    allv=sorted(float(r['precoUnitario']) for r in ok); clean=sorted(tukey(allv))
    ap=sorted(float(r['precoUnitario']) for r in ok if r['estado']=="AP")
    ci=cit[nit]; med=statistics.median(clean)
    prow.append(dict(codigo_catmat=cod,descricao_catmat=d[0]['descricaoItem'].strip(),item_cutias=ci['descricao'].strip(),numero_item_cutias=nit,
        compra_cutias="34925198000136-1-000005/2025",unidade=ci['unidadeMedida'],quantidade_cutias=ci['quantidade'],preco_cutias_homologado="nao publicado (pregao suspenso, sem resultado no PNCP)",
        n_registros_norte_brutos=len(d),n_registros_validos=len(allv),n_apos_outliers=len(clean),
        preco_ref_mediana_norte=round(med,4),preco_ref_p25_norte=round(q(clean,25),4),preco_ref_p75_norte=round(q(clean,75),4),
        preco_min_norte=clean[0],preco_max_norte=clean[-1],n_registros_ap=len(ap),preco_ref_mediana_ap=(round(statistics.median(ap),4) if ap else None),
        valor_estimado_cutias_pela_mediana=round(med*ci['quantidade'],2),valor_estimado_cutias_p75=round(q(clean,75)*ci['quantidade'],2)))
w("precos_referencia_medicamentos.csv",prow,list(prow[0].keys()))
w("precos_referencia_medicamentos_amostras.csv",detail,list(detail[0].keys()))
esf=json.load(open(R+"/precos_referencia/pdm_6960_brasil_2025_2026.json"))
ter=json.load(open(R+"/precos_referencia/pdm_12670_brasil_2025_2026.json"))
def base_esf(r):
    s=r['descricaoItem'].upper(); return "ANERÓIDE" in s and "DE BRAÇO" in s and "PEDESTAL" not in s and "SUPERFÍCIE" not in s
EQ=[(7815061,"Esfigmomanometro aneroide de braco - ADULTO",[r for r in esf if base_esf(r) and re.search(r'TAMANHO: ADULTO\s*(,|$)',r['descricaoItem'].upper().strip())],"PDM 6960; ANEROIDE + DE BRACO + TAMANHO: ADULTO (exclui pedestal/fixacao e obeso)"),
    (7815062,"Esfigmomanometro aneroide de braco - INFANTIL",[r for r in esf if base_esf(r) and "TAMANHO: INFANTIL" in r['descricaoItem'].upper()],"PDM 6960; ANEROIDE + DE BRACO + TAMANHO: INFANTIL"),
    (7815063,"Esfigmomanometro aneroide de braco - OBESO",[r for r in esf if base_esf(r) and "OBESO" in r['descricaoItem'].upper()],"PDM 6960; ANEROIDE + DE BRACO + ADULTO OBESO"),
    (7815087,"Termometro clinico infravermelho de testa",[r for r in ter if r['codigoItemCatalogo'] in (474168,438089)],"CATMAT 474168 e 438089 (infravermelho, uso em testa)")]
eqi={i['numeroItem']:i for i in itens[(2026,10)]}
eq=[]
NORTE=("AP","PA","AM","RR","AC","RO","TO")
for nit,nome,rs,filt in EQ:
    rs=[r for r in rs if float(r['precoUnitario'])>0 and not float(r['capacidadeUnidadeFornecimento'] or 0)]
    v=sorted(tukey(sorted(float(r['precoUnitario']) for r in rs)))
    ci=eqi[nit]; r0=ci['_resultados'][0]; med=statistics.median(v)
    nor=sorted(float(r['precoUnitario']) for r in rs if r['estado'] in NORTE)
    eq.append(dict(item=nome,numero_item_cutias=nit,compra_cutias="34925198000136-1-000010/2026",descricao_cutias=ci['descricao'][:200].replace("\n"," "),quantidade_cutias=ci['quantidade'],
        preco_unit_cutias_homologado=r0['valorUnitarioHomologado'],fornecedor_cutias=r0['nomeRazaoSocialFornecedor'],fornecedor_cnpj=mask(r0['niFornecedor'],r0.get('tipoPessoa')),
        filtro_referencia=filt,n_ref_brasil_bruto=len(rs),n_ref_brasil_sem_outliers=len(v),preco_ref_mediana_brasil=round(med,2),preco_ref_p25_brasil=round(q(v,25),2),preco_ref_p75_brasil=round(q(v,75),2),
        n_ref_norte=len(nor),preco_ref_mediana_norte=(round(statistics.median(nor),2) if nor else None),
        diferenca_vs_mediana_brasil_pct=round(100*(r0['valorUnitarioHomologado']/med-1),1)))
w("precos_praticado_vs_referencia_equipamentos.csv",eq,list(eq[0].keys()))
