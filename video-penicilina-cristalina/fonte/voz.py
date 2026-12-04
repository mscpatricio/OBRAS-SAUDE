"""Short: narração (Piper pt_BR-faber-medium) + legenda palavra a palavra + envelope de áudio.
Marcação: [voz|legenda] agrupa palavras faladas numa só palavra de legenda; *amarelo* ~ciano~."""
import subprocess, json, wave, numpy as np, os, re
SR=44100; LEAD=1.7; GAP=0.24; END=3.6; FPS=30
F=['*Penicilina* cristalina tem uma ~pegadinha~ que derruba muita gente na *SESA*.', 'O ~pó~ ocupa *volume* dentro do ~frasco~.', 'Frasco de [cinco milhões|*5 MILHÕES*] de ~unidades~: o pó ocupa [dois mililitros.|*2 mL*] Coloque [oito|~8 mL~] de ~água~ destilada, e fecha [dez.|*10 mL*]', 'Frasco de [dez milhões:|*10 MILHÕES*] o pó ocupa [quatro.|*4 mL*] Coloque [seis,|~6 mL~] e fecha [dez|*10 mL*] também.', 'Agora é ~regra~ de *três*. Questão do ~simulado~: prescrição de [um milhão e quinhentas mil|*1.500.000 UI*] unidades.', '[Cinco milhões|*5 MILHÕES*] estão em [dez mililitros.|~10 mL~] [Um milhão e meio|*1,5 MILHÃO*] está em [três|~3~] ~mililitros~.', 'Resposta: [oito|*8 mL*] de ~água~ destilada, e aspira [três.|~3 mL~]', 'Outro: [três milhões e meio|*3.500.000 UI*] dá [sete|~7~] ~mililitros~.', '*Errou* o diluente, ~errou~ a *questão*. ~Salva~ e *revisa*.']
def parse(s):
    out=[]
    for tk in re.findall(r'\[[^\]]+\]|\S+',s):
        if tk[0]=='[': v,d=tk[1:-1].split('|')
        else: v=re.sub(r'[*~]','',tk); d=tk
        c='y' if '*' in d else ('c' if '~' in d else 'w')
        dd=re.sub(r'[*~]','',d).rstrip(',.:').upper()
        dd=re.sub(r'\bML\b','mL',dd); dd=re.sub(r'\bMG\b','mg',dd); dd=re.sub(r'\bKG\b','kg',dd); dd=re.sub(r'(\d) G$',r'\1 g',dd)
        out.append((v,dd,c))
    return out
def segs(a):
    h=SR//100; n=len(a)//h; e=np.array([np.sqrt(np.mean(a[k*h:(k+1)*h]**2)) for k in range(n)]); v=e>0.02*e.max()+0.004
    out=[]; k=0
    while k<n:
        if v[k]:
            j=k
            while j<n and v[j]: j+=1
            out.append((k/100,j/100)); k=j
        else: k+=1
    m=[]
    for s in out:
        if m and s[0]-m[-1][1]<0.2: m[-1]=(m[-1][0],s[1])
        else: m.append(s)
    return [s for s in m if s[1]-s[0]>0.08]
os.makedirs('seg',exist_ok=True); t=LEAD; sc=[]; clips=[]; words=[]
for i,src in enumerate(F):
    tk=parse(src); txt=' '.join(v for v,_,_ in tk); raw=f'seg/r{i}.wav'; out=f'seg/v{i}.wav'
    subprocess.run(["piper","-m","vozes/pt_BR-faber-medium.onnx","-f",raw,"--length-scale","0.99","--noise-scale","0.85","--sentence-silence","0.26"],input=txt.encode(),check=True,capture_output=True)
    subprocess.run(["ffmpeg","-v","error","-y","-i",raw,"-af","asetrate=22050*1.05,aresample=22050,atempo=1/1.05,highpass=f=70,treble=g=2.5:f=3500,acompressor=threshold=-20dB:ratio=3:attack=8:release=160,volume=1.7","-ar",str(SR),"-ac","1",out],check=True)
    w=wave.open(out); a=np.frombuffer(w.readframes(w.getnframes()),'<i2').astype(np.float32)/32768; w.close()
    d=len(a)/SR; clips.append((t,a)); sg=segs(a); groups=None
    for P in (',.:?!','.:?!','.?!'):
        gs=[]; cur=[]
        for x in tk:
            cur.append(x)
            if x[0][-1] in P: gs.append(cur); cur=[]
        if cur: gs.append(cur)
        if len(gs)==len(sg): groups=gs; break
    if not groups: print('  aviso: frase',i,'segmentos',len(sg)); groups=[tk]; sg=[(sg[0][0],sg[-1][1])]
    n=0
    for g,(a0,b0) in zip(groups,sg):
        wt=[len(re.sub(r'[^\wÀ-ú]','',v))+1.6*len(v.split()) for v,_,_ in g]; tot=sum(wt); u=a0
        for (v,dp,c),k in zip(g,wt):
            dd=(b0-a0)*k/tot; words.append({"s":i,"i":n,"a":round(t+u,3),"b":round(t+u+dd,3),"t":dp,"c":c}); u+=dd; n+=1
    sc.append({"start":round(t-0.2,3),"end":0,"beats":[round(t,3)]}); t+=d+GAP
for k in range(len(sc)-1): sc[k]["end"]=sc[k+1]["start"]
sc[-1]["end"]=round(t,3)
for k in range(len(words)-1):
    words[k]["b"]=words[k+1]["a"] if words[k+1]["a"]-words[k]["b"]<0.5 else round(words[k]["b"]+0.25,3)
words[-1]["b"]+=0.5
tot=t+END; y=np.zeros(int(tot*SR)+SR)
for s,a in clips: k=int(s*SR); y[k:k+len(a)]+=a
y=y[:int(tot*SR)]; w=wave.open('voz.wav','wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(y,-1,1)*32767).astype('<i2').tobytes()); w.close()
h=SR//FPS; n=len(y)//h; env=np.array([np.sqrt(np.mean(y[k*h:(k+1)*h]**2)) for k in range(n)])
env=np.clip(env/(np.percentile(env[env>0.01],85)+1e-9),0,1); env=np.convolve(env,[.25,.5,.25],'same')
json.dump({"total":round(tot,3),"fps":FPS,"endAt":round(t,3),"scenes":sc,"words":words,"env":[round(float(v),2) for v in env]},open('tl.json','w'),ensure_ascii=False)
print(round(tot,2),len(words))
for i,s in enumerate(sc): print(i,s['start'],s['end'],' '.join(f"{w['i']}:{w['t']}" for w in words if w['s']==i))
