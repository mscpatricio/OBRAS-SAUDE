"""Narração por frases (Piper pt_BR-faber-medium) + linha do tempo (tl.json) com legendas curtas."""
import subprocess, json, wave, numpy as np, os, sys
VOZ=sys.argv[1] if len(sys.argv)>1 else "../../vozes/pt_BR-faber-medium.onnx"  # modelo: huggingface rhasspy/piper-voices (pt/pt_BR/faber/medium)
SR=44100; LEAD=0.25; GAP=0.22; TAIL=0.45; END=2.6
# (texto para a voz, texto para a legenda — None = igual). Palavras entre *asteriscos* saem em amarelo.
CENAS=[
 # 0 gancho
 [("Você é Lúis Rémilton.","Você é *Lewis Hamilton*."),
  ("Você tem nove anos, está numa pista de kart, e o seu pai acaba de te dar a pior notícia da sua vida.","Você tem *nove anos*, está numa pista de kart, e o seu pai acaba de te dar a *pior notícia* da sua vida."),
  ("O seu herói morreu.","O seu *herói* morreu."),
  ("E o que você vai fazer por ele, muitos anos depois, no Brasil, ninguém esperava.","E o que você vai fazer por ele, muitos anos depois, no *Brasil*, ninguém esperava.")],
 # 1 começo
 [("Mas para entender, você precisa voltar ao começo.","Mas para entender, você precisa voltar ao *começo*."),
  ("Inglaterra, anos noventa.","*Inglaterra*, anos 90."),
  ("A sua família não tem dinheiro, e o seu pai trabalha em mais de um emprego para pagar o seu kart.","A sua família não tem dinheiro, e o seu pai trabalha em *mais de um emprego* para pagar o seu kart."),
  ("Na televisão, você só quer ver um piloto: Aírton Sena.","Na televisão, você só quer ver *um piloto*: *Ayrton Senna*."),
  ("Você assiste às fitas dele, de novo, e de novo.","Você assiste às fitas dele, *de novo* e *de novo*."),
  ("E o seu capacete é amarelo, como o dele.","E o seu capacete é *amarelo*, como o dele.")],
 # 2 o dia
 [("Primeiro de maio, de mil novecentos e noventa e quatro.","*1º de maio* de *1994*."),
  ("Você está numa corrida de kart, quando o seu pai te conta: o Sena morreu em Ímola.","Você está numa corrida de kart quando o seu pai te conta: o Senna morreu em *Ímola*."),
  ("Você não quer chorar na frente dele.","Você não quer *chorar* na frente dele."),
  ("Então você se esconde, e chora sozinho.","Então você se esconde e chora *sozinho*.")],
 # 3 McLaren
 [("Um ano depois, você tem dez anos, e encontra o chefe da Maquilárem, a equipe do Sena.","Um ano depois, você tem *dez anos* e encontra o chefe da *McLaren*, a equipe do Senna."),
  ("Você pede um autógrafo, e avisa: um dia, eu vou correr com os seus carros.","Você pede um autógrafo e avisa: *um dia*, eu vou correr com os *seus carros*."),
  ("Três anos depois, a Maquilárem te contrata.","Três anos depois, a McLaren te *contrata*.")],
 # 4 2008
 [("Dois mil e oito. A decisão do título é em Interlagos, a casa do Sena.","*2008*. A decisão do título é em *Interlagos*, a casa do Senna."),
  ("Chove no final, e na última volta, o título está perdido.","Chove no final, e na última volta o título está *perdido*."),
  ("Mas na última curva, você faz a ultrapassagem.","Mas na *última curva* você faz a ultrapassagem."),
  ("Você é campeão do mundo, por um ponto.","Você é *campeão do mundo*, por *um ponto*.")],
 # 5 2015 / 2017
 [("Em dois mil e quinze, você vence no Japão, e chega a quarenta e uma vitórias. O mesmo número do Sena.","Em *2015*, você vence no Japão e chega a *41 vitórias*. O mesmo número do Senna."),
  ("No mesmo ano, você é tricampeão, como ele.","No mesmo ano, você é *tricampeão*, como ele."),
  ("Em dois mil e dezessete, no Canadá, você faz a pôli número sessenta e cinco, e iguala o Sena de novo.","Em *2017*, no Canadá, você faz a pole número *65* e iguala o Senna de novo."),
  ("Ali mesmo, na pista, a família dele te entrega um capacete do Sena.","Ali mesmo, na pista, a família dele te entrega um *capacete* do Senna."),
  ("Você treme, e fica sem palavras.","Você *treme* e fica *sem palavras*.")],
 # 6 2021
 [("Interlagos, dois mil e vinte e um.","*Interlagos*, *2021*."),
  ("Você é desclassificado do treino, e larga em último na corrida curta.","Você é *desclassificado* do treino e larga em *último* na corrida curta."),
  ("Termina em quinto.","Termina em *quinto*."),
  ("No domingo, você larga em décimo, e passa um por um.","No domingo, você larga em *décimo* e passa *um por um*."),
  ("Você vence.","Você *vence*."),
  ("E na volta da vitória, você pega a bandeira do Brasil, como ele fazia.","E na volta da vitória, você pega a *bandeira do Brasil*, como ele fazia.")],
 # 7 fim
 [("No ano seguinte, o Brasil te dá o título de cidadão honorário.","No ano seguinte, o Brasil te dá o título de *cidadão honorário*."),
  ("E em dois mil e vinte e quatro, debaixo de chuva, você pilota a Maquilárem do Sena em Interlagos.","E em *2024*, debaixo de chuva, você pilota a *McLaren do Senna* em Interlagos."),
  ("Sete títulos mundiais. Mais de cem vitórias.","*Sete* títulos mundiais. Mais de *cem* vitórias."),
  ("Mas, por dentro, você ainda é aquele menino de capacete amarelo.","Mas, por dentro, você ainda é aquele menino de *capacete amarelo*."),
  ("Você é Lúis Rémilton.","Você é *Lewis Hamilton*.")],
]
def blocos(txt):
    """Quebra em blocos de ~2-3 palavras, preservando a marcação *amarela* por palavra."""
    ws=[]; hl=False
    for tok in txt.split():
        s=tok.startswith('*'); core=tok.strip('*'); e=tok.rstrip(',.:?!').endswith('*')
        if s: hl=True
        ws.append((core.replace('*',''),hl))
        if e: hl=False
    out=[]; cur=[]
    for w,h in ws:
        cur.append((w,h)); L=len(' '.join(x for x,_ in cur))
        if L>=13 or (w[-1] in ',:.?!' and L>=6): out.append(cur); cur=[]
    if cur:
        if out and len(' '.join(x for x,_ in cur))<6: out[-1]+=cur
        else: out.append(cur)
    return out
os.makedirs('seg',exist_ok=True); t=0.0; tl=[]; clips=[]; caps=[]
for i,c in enumerate(CENAS):
    st=t; t+=LEAD; beats=[]
    for j,(txt,disp) in enumerate(c):
        raw=f'seg/r{i}_{j}.wav'; out=f'seg/v{i}_{j}.wav'
        subprocess.run(["piper","-m",VOZ,"-f",raw,"--length-scale","1.04","--sentence-silence","0.30"],input=txt.encode(),check=True,capture_output=True)
        subprocess.run(["ffmpeg","-v","error","-y","-i",raw,"-af","silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse,asetrate=22050*0.94,aresample=22050,atempo=1/0.94,highpass=f=60,bass=g=3:f=120,acompressor=threshold=-20dB:ratio=3:attack=8:release=160,volume=1.7","-ar",str(SR),"-ac","1",out],check=True)
        w=wave.open(out); a=np.frombuffer(w.readframes(w.getnframes()),'<i2').astype(np.float32)/32768; w.close()
        d=len(a)/SR; beats.append(round(t,3)); clips.append((t,a))
        bl=blocos(disp or txt); tot=sum(len(' '.join(x for x,_ in b))+2 for b in bl); u=t
        for b in bl:
            dd=d*(len(' '.join(x for x,_ in b))+2)/tot
            caps.append({"a":round(u,3),"b":round(u+dd,3),"w":[[x.rstrip(',.:'),int(h)] for x,h in b]}); u+=dd
        t+=d+GAP
    t+=TAIL-GAP+(END if i==len(CENAS)-1 else 0)
    tl.append({"start":round(st,3),"end":round(t,3),"beats":beats})
tot=t; y=np.zeros(int(tot*SR)+SR)
for s,a in clips: k=int(s*SR); y[k:k+len(a)]+=a
y=y[:int(tot*SR)]; w=wave.open('voz.wav','wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(y,-1,1)*32767).astype('<i2').tobytes()); w.close()
json.dump({"total":round(tot,3),"scenes":tl,"caps":caps},open('tl.json','w'),ensure_ascii=False); print(round(tot,2), len(caps))
for s in tl: print(s)
