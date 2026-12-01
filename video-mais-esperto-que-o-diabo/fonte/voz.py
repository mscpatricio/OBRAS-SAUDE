"""Narração por frases (Piper) + linha do tempo (tl.json) com legendas em blocos curtos."""
import subprocess, json, wave, numpy as np, os, re
SR=44100; LEAD=0.9; GAP=0.5; TAIL=1.1; END=3.0
# (texto para a voz, texto para a legenda — None = igual)
CENAS=[
 [("Em mil novecentos e trinta e oito, Napoleon Hill terminou um manuscrito que considerava perigoso demais para publicar.","Em 1938, Napoleon Hill terminou um manuscrito que considerava perigoso demais para publicar."),("Ele ficou guardado por mais de setenta anos.",None),("A família temia a reação: o texto critica escolas, igrejas, e a forma como somos ensinados a obedecer.",None),("Só em dois mil e onze o mundo pôde ler: Mais Esperto que o Diabo.","Só em 2011 o mundo pôde ler: Mais Esperto que o Diabo."),("Hill já era famoso por Pense e Enriqueça, publicado um ano antes do manuscrito.",None),("A ideia é ousada: uma entrevista com o próprio Diabo, obrigado a confessar como domina a mente humana.",None),("Mas o que esse Diabo confessa, afinal?",None)],
 [("No livro, o Diabo não é um monstro com chifres. É uma força: o lado negativo da mente.",None),("E ele afirma controlar noventa e oito por cento das pessoas.","E ele afirma controlar 98% das pessoas."),("Os outros dois por cento são os que pensam por si mesmos, e por isso escapam.",None),("Como? Por meio de um hábito que Hill chama de alienação: viver à deriva, sem pensar por conta própria.",None),("O alienado deixa que os outros pensem por ele: a família, a propaganda, o medo.",None),("Ele não escolhe um rumo: apenas reage ao que aparece.",None),("E o medo é a arma preferida: medo da pobreza, da crítica, da doença, da perda do amor, da velhice, e da morte.","E o medo é a arma preferida: medo da pobreza, da crítica, da doença, da perda do amor, da velhice e da morte.")],
 [("A segunda arma é mais sutil: o ritmo hipnótico.",None),("É a lei pela qual a natureza torna permanente tudo o que se repete.",None),("Um pensamento repetido vira hábito. Um hábito repetido vira caráter.",None),("Quem fica à deriva por tempo demais é capturado por esse ritmo. Mas a mesma lei funciona a favor de quem escolhe o que repetir.",None),("Por isso, para Hill, um hábito nunca é neutro: ou trabalha para você, ou contra você.",None)],
 [("O livro também é uma confissão do próprio autor.",None),("Hill conta que, em um período de fracasso e medo, ele mesmo viveu à deriva.",None),("E que foi na adversidade que encontrou o que chama de seu outro eu: a parte que não aceita limites, e não se rende ao medo.","E que foi na adversidade que encontrou o que chama de seu “outro eu”: a parte que não aceita limites e não se rende ao medo.")],
 [("Para escapar, o Diabo é forçado a revelar sete princípios.",None),("Um: propósito definido. Saber exatamente o que se quer.",None),("Dois: domínio de si mesmo. Quem não controla os próprios impulsos, é controlado por eles.","Dois: domínio de si mesmo. Quem não controla os próprios impulsos é controlado por eles."),("Três: aprender com a adversidade. Para Hill, todo fracasso traz a semente de uma vantagem.",None),("Quatro: controlar as influências do ambiente. Escolher com quem se anda, e o que se consome.",None),("Cinco: tempo. É ele que transforma hábitos, bons ou maus, em algo permanente.",None),("Seis: harmonia. Agir em equilíbrio com as leis da natureza, e com as outras pessoas.",None),("Sete: cautela. Pensar antes de agir.",None),("Sete regras simples. Nenhuma delas é fácil.",None)],
 [("Mas vale ler com um pé atrás.",None),("O livro é uma alegoria de autoajuda, não um estudo científico. Os noventa e oito por cento são retórica, não estatística.","O livro é uma alegoria de autoajuda, não um estudo científico. Os 98% são retórica, não estatística."),("E a própria biografia de Hill tem passagens que historiadores contestam.",None),("Ele escreveu em tempos de crise, para leitores em busca de esperança, e isso molda o tom do texto.",None),("Ainda assim, a pergunta central continua incômoda: quantas das suas decisões são realmente suas?",None)],
 [("No fim, o Diabo de Hill não mora no inferno. Mora na distração, no medo, e no hábito de adiar.","No fim, o Diabo de Hill não mora no inferno. Mora na distração, no medo e no hábito de adiar."),("E a saída que o livro propõe é simples de dizer, e difícil de fazer: pensar por conta própria.",None),("Não porque alguém mandou. Mas porque você escolheu.",None),("Defina um propósito. Escolha os seus hábitos. E não fique à deriva.",None),("Se este vídeo te fez pensar, compartilhe com quem precisa ouvir isso.",None)],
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
        subprocess.run(["piper","-m","../vozes/pt_BR-faber-medium.onnx","-f",raw,"--length-scale","1.12","--sentence-silence","0.42"],input=txt.encode(),check=True,capture_output=True)
        subprocess.run(["ffmpeg","-v","error","-y","-i",raw,"-af","asetrate=22050*0.94,aresample=22050,atempo=1/0.94,highpass=f=60,bass=g=3:f=120,acompressor=threshold=-20dB:ratio=3:attack=8:release=160,volume=1.7","-ar",str(SR),"-ac","1",out],check=True)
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
