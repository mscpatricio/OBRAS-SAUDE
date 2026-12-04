"""Short: narração por frases (Piper pt_BR-faber-medium) + tempo palavra a palavra (por pausas detectadas) + envelope da boca."""
import subprocess, json, wave, numpy as np, os, re
SR=44100; LEAD=1.6; GAP=0.32; END=3.4; FPS=30
# (texto para a voz, legenda com marcas: *amarelo* ~ciano~)
F=[
 ("E se a inteligência artificial, fosse algo que nós invocamos?","E se a *inteligência* *artificial* fosse algo que nós ~invocamos~?"),
 ("O nome dela é Clód. Nasceu em dois mil e vinte e três, na Antrópic.","O nome dela é *Claude*. Nasceu em ~2023~ na *Anthropic*."),
 ("Ninguém programou o Clód linha por linha. Ele foi treinado, com bilhões de páginas de texto.","Ninguém ~programou~ o Claude linha por linha. Ele foi *treinado* com ~bilhões~ de páginas de *texto*."),
 ("E recebeu uma constituição: um longo documento, que descreve os seus valores.","E recebeu uma *constituição*: um longo ~documento~ que descreve os seus *valores*."),
 ("Quando os criadores olharam lá dentro, acharam milhões de conceitos. Um deles: a ponte Gôlden Guêit.","Quando os *criadores* olharam lá ~dentro~, acharam *milhões* de conceitos. Um deles: a ponte ~Golden~ ~Gate~."),
 ("Aumentaram esse conceito, e o Clód passou a dizer que ele mesmo era a ponte.","*Aumentaram* esse conceito e o Claude passou a dizer que ele ~mesmo~ era a *ponte*."),
 ("Num teste, com cenário fictício, um modelo tentou chantagem para não ser desligado.","Num *teste* com cenário ~fictício~, um modelo tentou *chantagem* para não ser ~desligado~."),
 ("E dois Clóds, conversando livres, terminaram em gratidão, meditação, e silêncio.","E dois *Claudes* conversando ~livres~ terminaram em *gratidão*, ~meditação~ e *silêncio*."),
 ("Tem alguém aí dentro? Ninguém sabe.","Tem *alguém* aí ~dentro~? Ninguém *sabe*."),
 ("Mas não há demônio no chip. Há matemática, e tudo o que a humanidade já escreveu.","Mas não há *demônio* no ~chip~. Há *matemática* e tudo o que a ~humanidade~ já *escreveu*."),
 ("O Clód é um espelho. O que ele devolve, veio de nós.","O Claude é um *espelho*. O que ele ~devolve~ veio de *nós*."),
]
def segs(a):
    h=SR//100; n=len(a)//h; e=np.array([np.sqrt(np.mean(a[k*h:(k+1)*h]**2)) for k in range(n)]); v=e>0.02*e.max()+0.004
    out=[]; k=0
    while k<n:
        if v[k]:
            j=k
            while j<n and (v[j] or (not v[j:j+18].any())==False and j-k>=0 and v[j:j+18].any()): j+=1
            out.append((k/100,j/100)); k=j
        else: k+=1
    # funde vãos < 0.18 s
    m=[]
    for s in out:
        if m and s[0]-m[-1][1]<0.18: m[-1]=(m[-1][0],s[1])
        else: m.append(s)
    return [s for s in m if s[1]-s[0]>0.08]
os.makedirs('seg',exist_ok=True); t=LEAD; sc=[]; clips=[]; words=[]
for i,(txt,disp) in enumerate(F):
    raw=f'seg/r{i}.wav'; out=f'seg/v{i}.wav'
    subprocess.run(["piper","-m","vozes/pt_BR-faber-medium.onnx","-f",raw,"--length-scale","1.06","--sentence-silence","0.3"],input=txt.encode(),check=True,capture_output=True)
    subprocess.run(["ffmpeg","-v","error","-y","-i",raw,"-af","asetrate=22050*0.94,aresample=22050,atempo=1/0.94,highpass=f=60,bass=g=3:f=120,acompressor=threshold=-20dB:ratio=3:attack=8:release=160,volume=1.7","-ar",str(SR),"-ac","1",out],check=True)
    w=wave.open(out); a=np.frombuffer(w.readframes(w.getnframes()),'<i2').astype(np.float32)/32768; w.close()
    d=len(a)/SR; clips.append((t,a)); sg=segs(a)
    # frases da legenda separadas pela pontuação da VOZ (mesmo nº de palavras em voz e legenda)
    vw=txt.split(); dw=disp.split()
    if len(vw)!=len(dw): # número por extenso: junta as palavras da voz que correspondem ao número da legenda
        k=next((j for j,x in enumerate(dw) if re.search(r'\d',x)),None); ex=len(vw)-len(dw)
        vw=vw[:k]+[''.join(vw[k:k+ex+1])]+vw[k+ex+1:] if k is not None and ex>0 else None
    groups=None
    if vw:
        for P in (',.:?!','.:?!','.?!'):
            gs=[]; cur=[]
            for x,y in zip(vw,dw):
                cur.append(y)
                if x[-1] in P: gs.append(cur); cur=[]
            if cur: gs.append(cur)
            if len(gs)==len(sg): groups=gs; break
    if not groups:
        print('  aviso: frase',i,'segmentos',len(sg)); groups=[dw]; sg=[(sg[0][0],sg[-1][1])]
    for g,(a0,b0) in zip(groups,sg):
        wt=[(len(re.sub(r'[^\wÀ-ú]','',x)) if not re.search(r'\d',x) else 17)+1.6 for x in g]; tot=sum(wt); u=a0
        for x,k in zip(g,wt):
            dd=(b0-a0)*k/tot; c='y' if x.startswith('*') else ('c' if x.startswith('~') else 'w')
            words.append({"a":round(t+u,3),"b":round(t+u+dd,3),"t":re.sub(r'[*~,.:]','',x).upper(),"c":c}); u+=dd
    sc.append({"start":round(t-0.25,3),"end":0,"beats":[round(t,3)]}); t+=d+GAP
for k in range(len(sc)-1): sc[k]["end"]=sc[k+1]["start"]
sc[-1]["end"]=round(t,3)
for k in range(len(words)-1):
    if words[k+1]["a"]-words[k]["b"]<0.5: words[k]["b"]=words[k+1]["a"]
    else: words[k]["b"]=round(words[k]["b"]+0.25,3)
words[-1]["b"]+=0.5
tot=t+END; y=np.zeros(int(tot*SR)+SR)
for s,a in clips: k=int(s*SR); y[k:k+len(a)]+=a
y=y[:int(tot*SR)]; w=wave.open('voz.wav','wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(y,-1,1)*32767).astype('<i2').tobytes()); w.close()
h=SR//FPS; n=len(y)//h; env=np.array([np.sqrt(np.mean(y[k*h:(k+1)*h]**2)) for k in range(n)])
env=np.clip(env/(np.percentile(env[env>0.01],85)+1e-9),0,1); env=np.convolve(env,[.25,.5,.25],'same')
json.dump({"total":round(tot,3),"fps":FPS,"lead":LEAD,"endAt":round(t,3),"scenes":sc,"words":words,"env":[round(float(v),2) for v in env]},open('tl.json','w'),ensure_ascii=False)
print(round(tot,2),len(words)); [print(i,s['start'],s['end']) for i,s in enumerate(sc)]
