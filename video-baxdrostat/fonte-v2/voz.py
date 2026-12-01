"""Narração por frases (Piper) + linha do tempo (tl.json) com legendas em blocos curtos."""
import subprocess, json, wave, numpy as np, os, re
SR=44100; LEAD=0.3; GAP=0.2; TAIL=0.45; END=2.0
# (texto para a voz, texto para a legenda — None = igual)
CENAS=[
 [("E se a pressão alta que não baixa com nenhum remédio tivesse um culpado escondido?",None),("E se uma nova pílula pudesse silenciá-lo?",None)],
 [("Pressão alta e doença renal crônica formam uma dupla perigosa.",None),("Uma piora a outra.",None),("Sem controle, o caminho pode levar a infarto, derrame, e falência dos rins.","Sem controle, o caminho pode levar a infarto, derrame e falência dos rins.")],
 [("O suspeito tem nome: aldosterona.",None),("É um hormônio produzido pelas glândulas suprarrenais, que ficam em cima dos rins.",None),("Ele faz o corpo segurar sal e água, e a pressão sobe.",None),("Em excesso, por muito tempo, endurece os vasos e deixa cicatrizes nos rins.",None)],
 [("É aí que entra o baquisdrostáti, um remédio experimental.","É aí que entra o baxdrostat, um remédio experimental."),("Ele reduz a produção de aldosterona.",None)],
 [("O estudo acompanhou cento e noventa e dois adultos, em setenta e um centros de pesquisa nos Estados Unidos.","O estudo acompanhou 192 adultos, em 71 centros de pesquisa nos Estados Unidos."),("Todos tinham doença renal crônica e pressão descontrolada, mesmo já tomando os remédios habituais.",None),("Uma parte recebeu a pílula, e a outra, placebo, durante vinte e seis semanas.","Uma parte recebeu a pílula, e a outra, placebo, durante 26 semanas.")],
 [("O resultado: a pressão sistólica caiu, em média, oito milímetros de mercúrio a mais do que com placebo.","O resultado: a pressão sistólica caiu, em média, 8 mmHg a mais do que com placebo.")],
 [("E um sinal importante de lesão nos rins, a albumina na urina, ficou cinquenta e cinco por cento menor.","E um sinal importante de lesão nos rins, a albumina na urina, ficou 55% menor."),("Mas atenção: esse dado veio de uma análise exploratória.",None)],
 [("Mas nem tudo são flores.",None),("Quarenta e um por cento de quem tomou o remédio teve potássio alto no sangue, contra cinco por cento no grupo placebo.","41% de quem tomou o remédio teve potássio alto no sangue, contra 5% no grupo placebo."),("A maioria dos casos foi leve ou moderada.",None),("Eventos adversos graves também foram mais frequentes: nove por cento, contra três.","Eventos adversos graves também foram mais frequentes: 9%, contra 3%.")],
 [("E ainda não se sabe se o remédio evita a falência dos rins a longo prazo.",None),("Dois grandes estudos de fase três estão investigando isso.","Dois grandes estudos de fase 3 estão investigando isso."),("Por enquanto, o baquisdrostáti não está aprovado pela agência reguladora dos Estados Unidos.","Por enquanto, o baxdrostat não está aprovado pela agência reguladora dos Estados Unidos.")],
 [("Então, nada de mudar o tratamento por conta própria. Converse com seu médico.",None),("O estudo foi publicado no jornal da Sociedade Americana de Nefrologia.",None),("Se este vídeo te ajudou, compartilhe com quem precisa saber.",None)],
]
def blocos(txt):
    w=txt.split(); out=[]; cur=[]
    for x in w:
        cur.append(x)
        if len(' '.join(cur))>=17 or (x[-1] in ',:.?!' and len(' '.join(cur))>=9): out.append(' '.join(cur)); cur=[]
    if cur:
        if out and len(' '.join(cur))<7: out[-1]+=' '+' '.join(cur)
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
