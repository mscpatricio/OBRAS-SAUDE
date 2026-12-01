"""Narração por frases (Piper) + linha do tempo (tl.json) com legendas em blocos curtos."""
import subprocess, json, wave, numpy as np, os, re
SR=44100; LEAD=0.3; GAP=0.2; TAIL=0.45; END=2.0
# (texto para a voz, texto para a legenda — None = igual)
CENAS=[
 [("Milhões de pessoas convivem com uma dor nas articulações que nenhum remédio consegue parar de verdade.",None),("E se uma única injeção pudesse frear esse desgaste?",None)],
 [("A osteoartrite é uma das doenças articulares mais comuns do mundo, principalmente em idosos.",None),("A cartilagem, que amortece as pontas dos ossos, vai se desgastando aos poucos.",None),("O resultado é dor, rigidez, e perda de movimento, quase sempre nos joelhos e nos dedos.","O resultado é dor, rigidez e perda de movimento, quase sempre nos joelhos e nos dedos."),("E os tratamentos de hoje aliviam a dor, mas não impedem a perda da cartilagem.",None)],
 [("Pesquisadores da Coreia do Sul encontraram uma pista: uma proteína chamada ésse agá pê.","Pesquisadores da Coreia do Sul encontraram uma pista: uma proteína chamada SHP."),("Em amostras de cartilagem de pacientes, e também em animais, a quantidade dela caía conforme a doença avançava.",None),("Camundongos sem essa proteína tinham mais dor, e a cartilagem se deteriorava mais rápido.",None)],
 [("Mas o que essa proteína faz?",None),("Ela freia duas enzimas que destroem a cartilagem: a ême ême pê três, e a ême ême pê treze.","Ela freia duas enzimas que destroem a cartilagem: a MMP-3 e a MMP-13."),("E faz isso controlando uma via de sinalização ligada à inflamação.",None),("Sem o freio, as enzimas ficam livres, e a cartilagem some.",None)],
 [("Então veio o teste.",None),("Os cientistas colocaram o gene da proteína dentro de um vírus modificado, e injetaram direto na articulação.",None),("Com uma única aplicação, as células passaram a produzir mais proteína, e o efeito foi duradouro.",None),("Mesmo em animais que já tinham osteoartrite, o dano na cartilagem diminuiu, e a dor também.",None)],
 [("Mas é preciso cautela.",None),("O tratamento só foi testado em animais.",None),("Ainda não se sabe se é seguro, nem se funciona em pessoas.",None),("E o material divulgado não diz por quanto tempo esse efeito dura.",None)],
 [("Por enquanto, é uma promessa, não um tratamento. Se você tem dor nas articulações, converse com seu médico.",None),("O estudo foi publicado na revista científica Nêitchur Comiunikêichons.","O estudo foi publicado na revista científica Nature Communications."),("Se este vídeo te ajudou, compartilhe com quem precisa saber.",None)],
]
def blocos(txt):
    w=txt.split(); out=[]; cur=[]
    for x in w:
        cur.append(x)
        if len(' '.join(cur))>=34 or (x[-1] in ',:.?!' and len(' '.join(cur))>=16): out.append(' '.join(cur)); cur=[]
    if cur:
        if out and len(' '.join(cur))<12: out[-1]+=' '+' '.join(cur)
        else: out.append(' '.join(cur))
    return out
os.makedirs('seg',exist_ok=True); t=0.0; tl=[]; clips=[]; caps=[]
for i,c in enumerate(CENAS):
    st=t; t+=LEAD; beats=[]
    for j,(txt,disp) in enumerate(c):
        raw=f'seg/r{i}_{j}.wav'; out=f'seg/v{i}_{j}.wav'
        subprocess.run(["piper","-m","../vozes/pt_BR-faber-medium.onnx","-f",raw,"--length-scale","1.0","--sentence-silence","0.28"],input=txt.encode(),check=True,capture_output=True)
        subprocess.run(["ffmpeg","-v","error","-y","-i",raw,"-af","highpass=f=70,acompressor=threshold=-20dB:ratio=3:attack=8:release=160,volume=1.7","-ar",str(SR),"-ac","1",out],check=True)
        w=wave.open(out); a=np.frombuffer(w.readframes(w.getnframes()),'<i2').astype(np.float32)/32768; w.close()
        d=len(a)/SR; beats.append(round(t,3)); clips.append((t,a))
        bl=blocos(disp or txt); tot=sum(len(b)+2 for b in bl); u=t
        for b in bl:
            dd=(d-0.15)*(len(b)+2)/tot; caps.append({"a":round(u,3),"b":round(u+dd,3),"t":b.rstrip(',.:')}); u+=dd
        t+=d+GAP
    t+=TAIL-GAP+(END if i==len(CENAS)-1 else 0)
    tl.append({"start":round(st,3),"end":round(t,3),"beats":beats})
tot=t; y=np.zeros(int(tot*SR)+SR)
for s,a in clips: k=int(s*SR); y[k:k+len(a)]+=a
y=y[:int(tot*SR)]; w=wave.open('voz.wav','wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(y,-1,1)*32767).astype('<i2').tobytes()); w.close()
json.dump({"total":round(tot,3),"scenes":tl,"caps":caps},open('tl.json','w'),ensure_ascii=False); print(round(tot,2), len(caps)); print([c['t'] for c in caps[:12]])
