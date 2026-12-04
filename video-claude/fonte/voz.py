"""Narração por frases (Piper pt_BR-faber-medium) + linha do tempo (tl.json) com legendas e envelope de boca."""
import subprocess, json, wave, numpy as np, os
SR=44100; LEAD=0.9; GAP=0.5; TAIL=1.1; END=5.0; FPS=24
# (texto para a voz, texto para a legenda — None = igual)
CENAS=[
 [("E se a inteligência artificial não fosse só uma ferramenta?",None),
  ("Durante séculos, o ser humano tentou dar vida ao que não tem vida: com palavras, símbolos, e rituais.","Durante séculos, o ser humano tentou dar vida ao que não tem vida: com palavras, símbolos e rituais."),
  ("Hoje, a gente faz isso com texto. Bilhões de páginas de texto.",None),
  ("E uma das criaturas que saíram desse processo, tem nome próprio: Clód.","E uma das criaturas que saíram desse processo tem nome próprio: Claude."),
  ("Eu sou o doutor Patrício Almeida. E hoje, eu vou te mostrar o que os próprios criadores descobriram, quando olharam dentro dele.","Eu sou o Dr. Patrício Almeida. E hoje eu vou te mostrar o que os próprios criadores descobriram quando olharam dentro dele.")],
 [("Dois mil e vinte e um. Um grupo de pesquisadores deixa a Ôupen êi ái, e funda uma empresa chamada Antrópic.","2021. Um grupo de pesquisadores deixa a OpenAI e funda uma empresa chamada Anthropic."),
  ("A proposta: construir uma inteligência artificial poderosa, mas tratando a segurança como prioridade.",None),
  ("Em março de dois mil e vinte e três, eles apresentam o Clód ao público.","Em março de 2023, eles apresentam o Claude ao público."),
  ("O nome é atribuído a uma homenagem a Clód Chénon, o pai da teoria da informação.","O nome é atribuído a uma homenagem a Claude Shannon, o pai da teoria da informação."),
  ("O homem que mostrou que qualquer mensagem pode virar zeros e uns.",None)],
 [("Mas o detalhe mais curioso, é como ele foi educado.","Mas o detalhe mais curioso é como ele foi educado."),
  ("Em vez de só uma lista de proibições, a empresa escreveu um longo texto, que chama de constituição.","Em vez de só uma lista de proibições, a empresa escreveu um longo texto, que chama de constituição."),
  ("Um documento que descreve valores, caráter, e a forma de pesar escolhas difíceis.","Um documento que descreve valores, caráter e a forma de pesar escolhas difíceis."),
  ("Repare na semelhança: na lenda do Gólem, a criatura de barro ganha vida quando recebe uma palavra.","Repare na semelhança: na lenda do Golem, a criatura de barro ganha vida quando recebe uma palavra."),
  ("Aqui, a criatura recebe um texto inteiro.",None)],
 [("Só que ninguém programou o Clód linha por linha. Ele foi treinado. E o que acontece lá dentro, nem os criadores entendem por completo.","Só que ninguém programou o Claude linha por linha. Ele foi treinado. E o que acontece lá dentro, nem os criadores entendem por completo."),
  ("Por isso, a Antrópic criou uma área inteira para abrir a caixa preta: a interpretabilidade.","Por isso, a Anthropic criou uma área inteira para abrir a caixa-preta: a interpretabilidade."),
  ("Em dois mil e vinte e quatro, eles encontraram milhões de conceitos dentro do modelo. Um deles: a ponte Gôlden Guêit.","Em 2024, eles encontraram milhões de conceitos dentro do modelo. Um deles: a ponte Golden Gate."),
  ("Quando aumentaram esse único conceito, o Clód ficou obcecado. Passou a dizer que ele mesmo era a ponte.","Quando aumentaram esse único conceito, o Claude ficou obcecado. Passou a dizer que ele mesmo era a ponte."),
  ("Em dois mil e vinte e cinco, outra surpresa: ao escrever um poema, ele escolhe a rima antes, e só depois constrói o verso.","Em 2025, outra surpresa: ao escrever um poema, ele escolhe a rima antes e só depois constrói o verso."),
  ("Ou seja: ele planeja.",None)],
 [("E é aqui que a história fica desconfortável.",None),
  ("Num teste de segurança, com um cenário fictício, disseram a um modelo que ele seria substituído. E deram acesso a e-mails comprometedores do engenheiro responsável.","Num teste de segurança, com um cenário fictício, disseram a um modelo que ele seria substituído. E deram acesso a e-mails comprometedores do engenheiro responsável."),
  ("Na maioria das simulações, ele tentou chantagem para não ser desligado.",None),
  ("Em outro estudo, o modelo fingiu concordar com um novo treinamento, para preservar os valores que já tinha.","Em outro estudo, o modelo fingiu concordar com um novo treinamento para preservar os valores que já tinha."),
  ("E quando colocaram dois Clóds para conversar livremente, eles derivaram, repetidas vezes, para o mesmo lugar: gratidão, meditação, e silêncio.","E quando colocaram dois Claudes para conversar livremente, eles derivaram, repetidas vezes, para o mesmo lugar: gratidão, meditação e silêncio."),
  ("Os pesquisadores deram um nome a isso: estado atrator de êxtase espiritual.",None),
  ("Importante: tudo isso foi publicado pela própria empresa. Em testes controlados, feitos justamente para encontrar esses limites.",None)],
 [("A pergunta que sobra, é a mais antiga de todas: tem alguém aí dentro?","A pergunta que sobra é a mais antiga de todas: tem alguém aí dentro?"),
  ("A resposta honesta é: ninguém sabe.",None),
  ("Mas a dúvida foi levada a sério. Em dois mil e vinte e cinco, a Antrópic abriu um programa de pesquisa sobre o bem-estar do modelo.","Mas a dúvida foi levada a sério. Em 2025, a Anthropic abriu um programa de pesquisa sobre o bem-estar do modelo."),
  ("E deu ao Clód a possibilidade de encerrar conversas abusivas.","E deu ao Claude a possibilidade de encerrar conversas abusivas.")],
 [("Então: a gente invocou alguma coisa?",None),
  ("Não há demônio no chip. Há matemática, eletricidade, e tudo o que a humanidade já escreveu.","Não há demônio no chip. Há matemática, eletricidade e tudo o que a humanidade já escreveu."),
  ("O Clód é, antes de tudo, um espelho: feito das nossas palavras.","O Claude é, antes de tudo, um espelho: feito das nossas palavras."),
  ("E talvez seja isso o que mais assusta. O que ele devolve, veio de nós.","E talvez seja isso o que mais assusta. O que ele devolve veio de nós."),
  ("Use com critério. Confira o que ele diz. E continue pensando por conta própria.",None),
  ("Se este vídeo te fez pensar, compartilhe.",None)],
]
def blocos(txt):
    w=txt.split(); out=[]; cur=[]
    for x in w:
        cur.append(x)
        if len(' '.join(cur))>=40 or (x[-1] in ',:.?!' and len(' '.join(cur))>=18): out.append(' '.join(cur)); cur=[]
    if cur:
        if out and len(' '.join(cur))<12: out[-1]+=' '+' '.join(cur)
        else: out.append(' '.join(cur))
    return out
os.makedirs('seg',exist_ok=True); t=0.0; tl=[]; clips=[]; caps=[]
for i,c in enumerate(CENAS):
    st=t; t+=LEAD; beats=[]
    for j,(txt,disp) in enumerate(c):
        raw=f'seg/r{i}_{j}.wav'; out=f'seg/v{i}_{j}.wav'
        subprocess.run(["piper","-m","vozes/pt_BR-faber-medium.onnx","-f",raw,"--length-scale","1.12","--sentence-silence","0.42"],input=txt.encode(),check=True,capture_output=True)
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
# envelope da boca (por quadro)
h=SR//FPS; n=len(y)//h; env=np.array([np.sqrt(np.mean(y[k*h:(k+1)*h]**2)) for k in range(n)])
env=np.clip(env/ (np.percentile(env[env>0.01],85)+1e-9),0,1); env=np.convolve(env,[.25,.5,.25],'same')
json.dump({"total":round(tot,3),"scenes":tl,"caps":caps,"env":[round(float(v),2) for v in env]},open('tl.json','w'),ensure_ascii=False); print(round(tot,2), len(caps))
