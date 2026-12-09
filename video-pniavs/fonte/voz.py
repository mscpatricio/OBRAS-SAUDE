"""Narração por frases (Piper pt_BR-faber-medium) + linha do tempo (tl.json) com legendas em blocos curtos.
Uso: PIPER_MODEL=/caminho/pt_BR-faber-medium.onnx python3 voz.py"""
import subprocess, json, wave, numpy as np, os
SR=44100; LEAD=0.8; GAP=0.45; TAIL=1.0; END=3.2
MODEL=os.environ.get("PIPER_MODEL","../vozes/pt_BR-faber-medium.onnx")
FX="asetrate=22050*0.94,aresample=22050,atempo=1/0.94,highpass=f=60,bass=g=3:f=120,acompressor=threshold=-20dB:ratio=3:attack=8:release=160,volume=1.7"
# (texto para a voz, texto para a legenda — None = igual)
CENAS=[
 # 0 — o problema
 [("O Brasil tem uma das vigilâncias em saúde mais estruturadas do mundo. Mas ainda transforma dados em decisão com atraso.",None),
  ("Fichas de notificação preenchidas em papel, em comunidades ribeirinhas, podem levar dias até serem digitadas.",None),
  ("Surtos costumam ser reconhecidos quando já se espalharam.",None),
  ("E boletins epidemiológicos ainda consomem semanas de tabulação manual.",None)],
 # 1 — os dados existem
 [("Ao mesmo tempo, nunca houve tanto dado disponível.",None),
  ("Em março de dois mil e vinte e seis, a Rede Nacional de Dados em Saúde reunia mais de quatro vírgula quatro bilhões de registros.","Em março de 2026, a Rede Nacional de Dados em Saúde reunia mais de 4,4 bilhões de registros."),
  ("Só de imunobiológicos, como as vacinas, um vírgula seis bilhão.","Só de imunobiológicos, como as vacinas, 1,6 bilhão."),
  ("A matéria-prima para uma vigilância preditiva já existe. Falta uma política que oriente o seu uso.",None)],
 # 2 — a proposta
 [("É o que propõe o projeto de lei do deputado Dorinaldo Malafaia, do pê dê tê do Amapá:","É o que propõe o projeto de lei do deputado Dorinaldo Malafaia, do PDT do Amapá:"),
  ("a Política Nacional de Inteligência Aplicada à Vigilância em Saúde.",None),
  ("Dentro do sus, ela une epidemiologia, ciência de dados e inteligência artificial, para detectar, analisar, prever, comunicar e responder mais rápido.","Dentro do SUS, ela une epidemiologia, ciência de dados e inteligência artificial, para detectar, analisar, prever, comunicar e responder mais rápido.")],
 # 3 — sete eixos
 [("Na prática, a política se organiza em sete eixos.",None),
  ("Um: integrar os sistemas de informação entre si, e com a Rede Nacional de Dados em Saúde.","Um: integrar os sistemas de informação entre si e com a Rede Nacional de Dados em Saúde."),
  ("Dois: a notificação digital assistida. A foto da ficha de papel vira registro, mesmo sem internet, e sempre conferida por um profissional de saúde.",None),
  ("Três: prever e alertar cedo, com limiares epidemiológicos definidos e publicados.",None),
  ("Quatro: monitorar os indicadores, e apoiar o planejamento do sus.","Quatro: monitorar os indicadores e apoiar o planejamento do SUS."),
  ("Cinco: apoio ao diagnóstico por inteligência artificial, como a leitura de lâminas por imagem, sempre como complemento ao exame de um profissional habilitado.",None),
  ("Seis: transparência, com painéis e boletins públicos, e comunicação de risco, inclusive contra a desinformação sobre vacinas.",None),
  ("Sete: formação de profissionais, pesquisa e inovação.",None)],
 # 4 — malária
 [("As prioridades começam pela malária, e pelas doenças endêmicas da Amazônia Legal.","As prioridades começam pela malária e pelas doenças endêmicas da Amazônia Legal."),
  ("Em dois mil e vinte e cinco, o Brasil registrou o menor número de casos de malária desde mil novecentos e setenta e nove.","Em 2025, o Brasil registrou o menor número de casos de malária desde 1979."),
  ("A meta, agora, é eliminar a doença até dois mil e trinta e cinco.","A meta, agora, é eliminar a doença até 2035."),
  ("Nessa fase, cada caso importa: é preciso notificar no mesmo dia, e identificar os focos antes que cresçam.","Nessa fase, cada caso importa: é preciso notificar no mesmo dia e identificar os focos antes que cresçam.")],
 # 5 — vacinas e demais prioridades
 [("Na vacinação, dados preliminares indicam que, em dois mil e vinte e cinco, só a bê cê gê e a vacina contra a hepatite bê ao nascer atingiram a meta de noventa e cinco por cento.","Na vacinação, dados preliminares indicam que, em 2025, só a BCG e a vacina contra a hepatite B ao nascer atingiram a meta de 95%."),
  ("Saber onde estão as crianças não vacinadas é condição para a busca ativa.",None),
  ("Também são prioridade as arboviroses, as emergências em saúde pública, a saúde dos povos indígenas, os acidentes de transporte, as violências, e os eventos climáticos extremos.","Também são prioridade as arboviroses, as emergências em saúde pública, a saúde dos povos indígenas, os acidentes de transporte, as violências e os eventos climáticos extremos.")],
 # 6 — supervisão humana
 [("E a inteligência artificial tem limites claros.",None),
  ("Nenhuma notificação, nenhum diagnóstico, e nenhuma decisão que afete direitos individuais será definida exclusivamente por um sistema automatizado.","Nenhuma notificação, nenhum diagnóstico e nenhuma decisão que afete direitos individuais será definida exclusivamente por um sistema automatizado."),
  ("A supervisão humana é obrigatória.",None)],
 # 7 — classificação de risco
 [("As soluções são classificadas por grau de risco: baixo, médio ou alto.",None),
  ("As de médio e alto risco só entram em rotina depois de validação técnica independente, e de avaliação de impacto algorítmico.","As de médio e alto risco só entram em rotina depois de validação técnica independente e de avaliação de impacto algorítmico.")],
 # 8 — dados e vedações
 [("Os dados seguem a Lei Geral de Proteção de Dados, e ficam sob governança do poder público.","Os dados seguem a Lei Geral de Proteção de Dados e ficam sob governança do poder público."),
  ("E é proibido o uso para fins comerciais, punitivos ou discriminatórios, e para vigiar indivíduos fora da finalidade sanitária.","E é proibido o uso para fins comerciais, punitivos ou discriminatórios e para vigiar indivíduos fora da finalidade sanitária.")],
 # 9 — governança, controle e financiamento
 [("A execução é descentralizada, pactuada entre União, estados e municípios.",None),
  ("Os conselhos de saúde acompanham.",None),
  ("Um relatório anual vai ao Congresso Nacional e ao Conselho Nacional de Saúde.",None),
  ("E, a cada quatro anos, há uma avaliação independente.",None),
  ("O projeto não cria órgãos, cargos, nem despesas obrigatórias.","O projeto não cria órgãos, cargos nem despesas obrigatórias."),
  ("E o financiamento segue critérios de equidade: prioridade para quem tem mais doença e menos estrutura.",None)],
 # 10 — já funciona
 [("E não é teoria.",None),
  ("No Amapá, soluções já em uso leem fichas de papel por foto, com conferência humana obrigatória, integram os dados da malária aos sistemas estaduais, e geram boletins automaticamente.","No Amapá, soluções já em uso leem fichas de papel por foto, com conferência humana obrigatória, integram os dados da malária aos sistemas estaduais e geram boletins automaticamente.")],
 # 11 — fecho
 [("Dados que já existem.",None),
  ("Decisões que chegam a tempo.",None),
  ("Política Nacional de Inteligência Aplicada à Vigilância em Saúde.",None)],
]
def blocos(txt):
    w=txt.split(); out=[]; cur=[]
    for x in w:
        cur.append(x)
        if len(' '.join(cur))>=38 or (x[-1] in ',:.?!' and len(' '.join(cur))>=18): out.append(' '.join(cur)); cur=[]
    if cur:
        if out and len(' '.join(cur))<12: out[-1]+=' '+' '.join(cur)
        else: out.append(' '.join(cur))
    return out
if __name__=="__main__":
    os.makedirs('seg',exist_ok=True); t=0.0; tl=[]; clips=[]; caps=[]
    for i,c in enumerate(CENAS):
        st=t; t+=LEAD; beats=[]
        for j,(txt,disp) in enumerate(c):
            raw=f'seg/r{i}_{j}.wav'; out=f'seg/v{i}_{j}.wav'
            subprocess.run(["piper","-m",MODEL,"-f",raw,"--length-scale","1.12","--sentence-silence","0.42"],input=txt.encode(),check=True,capture_output=True)
            subprocess.run(["ffmpeg","-v","error","-y","-i",raw,"-af",FX,"-ar",str(SR),"-ac","1",out],check=True)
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
    json.dump({"total":round(tot,3),"scenes":tl,"caps":caps},open('tl.json','w'),ensure_ascii=False)
    print("total",round(tot,2),"legendas",len(caps))
    for i,s in enumerate(tl): print(i,s["start"],s["end"],s["beats"])
