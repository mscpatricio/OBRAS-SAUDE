"""Narração por 'batidas' (frases) com Piper; gera tl.json (linha do tempo) e voz.wav."""
import subprocess, json, wave, numpy as np, os, sys
SR=44100; LEAD=0.35; GAP=0.22; TAIL=0.6; END=2.2
LS=sys.argv[1] if len(sys.argv)>1 else "1.0"
CENAS=[
 ["Uma nova pílula pode ajudar a baixar aquela pressão alta teimosa.","E, de quebra, talvez proteger os rins."],
 ["Pressão alta e doença renal crônica formam uma dupla perigosa.","Uma piora a outra.","Sem controle, o caminho pode levar a infarto, derrame, e falência dos rins."],
 ["No meio dessa história existe um hormônio: a aldosterona.","Ela é produzida pelas glândulas suprarrenais, que ficam em cima dos rins.","E faz o corpo segurar sal e água, o que aumenta a pressão.","Em excesso, por muito tempo, ela endurece os vasos e deixa cicatrizes nos rins."],
 ["É aí que entra o baquisdrostáti, um remédio experimental.","Ele reduz a produção de aldosterona."],
 ["O estudo acompanhou cento e noventa e dois adultos, em setenta e um centros de pesquisa nos Estados Unidos.","Todos tinham doença renal crônica e pressão descontrolada, mesmo já tomando os remédios habituais.","Uma parte recebeu a pílula, e a outra, placebo, durante vinte e seis semanas."],
 ["O resultado: a pressão sistólica caiu, em média, oito milímetros de mercúrio a mais do que com placebo."],
 ["E um sinal importante de lesão nos rins, a albumina na urina, ficou cinquenta e cinco por cento menor.","Mas atenção: esse dado veio de uma análise exploratória."],
 ["Nem tudo são flores.","Quarenta e um por cento de quem tomou o remédio teve potássio alto no sangue, contra cinco por cento no grupo placebo.","A maioria dos casos foi leve ou moderada.","Eventos adversos graves também foram mais frequentes: nove por cento, contra três."],
 ["E ainda não se sabe se o remédio evita a falência dos rins a longo prazo.","Dois grandes estudos de fase três estão investigando isso.","Por enquanto, o baquisdrostáti não está aprovado pela agência reguladora dos Estados Unidos."],
 ["Então, nada de mudar o tratamento por conta própria. Converse com seu médico.","O estudo foi publicado no jornal da Sociedade Americana de Nefrologia."],
]
os.makedirs('seg',exist_ok=True); t=0.0; tl=[]; clips=[]
for i,c in enumerate(CENAS):
    st=t; t+=LEAD; beats=[]
    for j,txt in enumerate(c):
        raw=f'seg/r{i}_{j}.wav'; out=f'seg/v{i}_{j}.wav'
        subprocess.run(["piper","-m","../vozes/pt_BR-faber-medium.onnx","-f",raw,"--length-scale",LS,"--sentence-silence","0.28"],input=txt.encode(),check=True,capture_output=True)
        subprocess.run(["ffmpeg","-v","error","-y","-i",raw,"-af","highpass=f=70,acompressor=threshold=-20dB:ratio=3:attack=8:release=160,volume=1.7","-ar",str(SR),"-ac","1",out],check=True)
        w=wave.open(out); a=np.frombuffer(w.readframes(w.getnframes()),'<i2').astype(np.float32)/32768; w.close()
        beats.append(round(t-st,3)); clips.append((t,a)); t+=len(a)/SR+GAP
    t+=TAIL-GAP+(END if i==len(CENAS)-1 else 0)
    tl.append({"start":round(st,3),"dur":round(t-st,3),"beats":beats})
tot=t; y=np.zeros(int(tot*SR)+SR)
for s,a in clips: k=int(s*SR); y[k:k+len(a)]+=a
y=y[:int(tot*SR)]; w=wave.open('voz.wav','wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(y,-1,1)*32767).astype('<i2').tobytes()); w.close()
json.dump({"total":round(tot,3),"scenes":tl},open('tl.json','w')); print(round(tot,2)); [print(i,s) for i,s in enumerate(tl)]
