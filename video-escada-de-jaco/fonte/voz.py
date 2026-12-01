"""Narração por frases (Piper) + linha do tempo (tl.json) com legendas em blocos curtos."""
import subprocess, json, wave, numpy as np, os, re
SR=44100; LEAD=0.9; GAP=0.5; TAIL=1.1; END=3.0
# (texto para a voz, texto para a legenda — None = igual)
CENAS=[
 [("Uma escada que liga a terra ao céu.",None),("Ela aparece na Bíblia, nos templos maçônicos, e até no cinema.","Ela aparece na Bíblia, nos templos maçônicos e até no cinema."),("O nome quase não muda: Escada de Jacó, ou Escada de Jacóbi. Mas o significado muda muito.","O nome quase não muda: Escada de Jacó, ou Escada de Jacob. Mas o significado muda muito."),("Afinal: é a mesma escada?",None)],
 [("A origem está no livro do Gênesis, capítulo vinte e oito.","A origem está no livro do Gênesis, capítulo 28."),("É uma das cenas mais conhecidas de toda a Bíblia.",None),("Jacó foge de casa, depois de enganar o pai e tomar a bênção do irmão, Esaú.",None),("No caminho, ao anoitecer, ele se deita no chão, e usa uma pedra como travesseiro.","No caminho, ao anoitecer, ele se deita no chão e usa uma pedra como travesseiro."),("E então sonha: uma escada apoiada na terra, com o topo tocando o céu, e anjos de Deus subindo e descendo por ela.",None),("No alto, Deus renova a promessa feita a Abraão: a terra, a descendência, e a proteção.","No alto, Deus renova a promessa feita a Abraão: a terra, a descendência e a proteção."),("E acrescenta: eu estou contigo, e te guardarei por onde quer que fores.",None),("Ao acordar, Jacó diz que aquele lugar é a casa de Deus, e a porta do céu. E dá a ele o nome de Betel.","Ao acordar, Jacó diz que aquele lugar é a casa de Deus e a porta do céu. E dá a ele o nome de Betel."),("Aqui, a escada não é um caminho que o homem sobe. É um sinal de que o céu veio até ele.",None)],
 [("Séculos depois, a mesma imagem ganhou outra leitura.",None),("Místicos, cabalistas e, mais tarde, os maçons, viram nela um mapa da subida da alma.",None),("Na Maçonaria, onde a grafia Jacóbi, com bê no final, é comum, a escada aparece no painel do grau de aprendiz.","Na Maçonaria, onde a grafia Jacob, com “b” no final, é comum, a escada aparece no painel do grau de aprendiz."),("Ela se apoia sobre o livro da lei, e sobe em direção ao céu estrelado.","Ela se apoia sobre o livro da lei e sobe em direção ao céu estrelado."),("Seus três degraus principais representam a fé, a esperança, e a caridade.","Seus três degraus principais representam a fé, a esperança e a caridade."),("Em algumas tradições, os degraus são sete, ligados às virtudes.",None),("A imagem é a mesma do Gênesis. Mas a pergunta mudou: não é mais o que Deus mostra, e sim o que o homem deve fazer.",None),("Aqui, a escada é um caminho que se sobe: degrau por degrau, pelo próprio aperfeiçoamento.",None)],
 [("Então, qual é a diferença?",None),("Na Bíblia, a escada é uma revelação: Deus toma a iniciativa, e quem sobe e desce são os anjos.",None),("No símbolo, a escada é um método: quem sobe é o ser humano, pelo esforço e pela virtude.",None),("Uma fala de graça recebida. A outra, de trabalho interior.",None),("As duas leituras não se anulam. Mas misturá-las costuma gerar confusão.",None),("E o nome ainda batiza outras coisas: um filme de mil novecentos e noventa, e até um aparelho de faíscas elétricas.","E o nome ainda batiza outras coisas: um filme de 1990 e até um aparelho de faíscas elétricas.")],
 [("São leituras diferentes da mesma imagem: a ligação entre o que está embaixo, e o que está em cima.","São leituras diferentes da mesma imagem: a ligação entre o que está embaixo e o que está em cima."),("Vale conhecer as duas, sem confundir uma com a outra.",None),("Porque um símbolo só ensina, quando a gente sabe de onde ele veio.",None),("Se este vídeo te ajudou, compartilhe com quem gosta de entender os símbolos.",None)],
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
