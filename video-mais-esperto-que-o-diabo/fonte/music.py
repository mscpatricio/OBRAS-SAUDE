"""Trilha original para 'Mais Esperto que o Diabo': tensa (relógio, drone grave, sino, piano em ré menor) e,
no fecho, resolução em ré maior."""
import numpy as np, wave, json
SR=44100; TL=json.load(open('tl.json')); TOTAL=TL['total']+0.6; FECHO=TL['scenes'][-1]['start']
BPM=66; BEAT=60/BPM; N=int(SR*TOTAL); out=np.zeros(N+SR*6); f=lambda m:440*2**((m-69)/12)
def add(sig,t,g=1.0):
    i=int(t*SR)
    if 0<=i<len(out)-len(sig): out[i:i+len(sig)]+=sig*g
def piano(m,dur=3.0):
    t=np.arange(int(SR*dur))/SR
    return sum(np.sin(2*np.pi*f(m)*k*t)*a for k,a in ((1,1),(2,.5),(3,.25),(4,.1),(5,.05)))*np.exp(-1.6*t)*np.minimum(1,t*250)
def bell(m,dur=5.0):
    t=np.arange(int(SR*dur))/SR
    return sum(np.sin(2*np.pi*f(m)*r*t)*a*np.exp(-d*t) for r,a,d in ((.5,.5,.5),(1,1,.7),(1.19,.6,.9),(1.5,.4,1.2),(2,.5,1.5),(2.51,.3,2.2),(2.66,.2,2.6)))*np.minimum(1,t*400)
def tick(hi):
    t=np.arange(int(SR*.03))/SR; r=np.random.default_rng(7 if hi else 9).normal(size=len(t))
    return (r*.5+np.sin(2*np.pi*(2400 if hi else 1700)*t))*np.exp(-160*t)
def thump():
    t=np.arange(int(SR*.35))/SR; return np.sin(2*np.pi*(38*t+40*(1-np.exp(-18*t))/18))*np.exp(-9*t)
def drone(notes,dur):
    t=np.arange(int(SR*dur))/SR; env=np.minimum(1,t/2.5)*np.minimum(1,(dur-t)/2.5)
    return sum(np.sin(2*np.pi*f(m)*(1+d)*t+p)*(1+.25*np.sin(2*np.pi*.13*t+p)) for m in notes for d,p in ((0,0),(.003,1.3),(-.003,2.1)))*env/len(notes)
# seção sombria: Dm – Bb – Gm – A (trítono Ré–Sol# nos sinos)
DARK=[([38,50,57],[62,65,69]),([34,46,53],[62,65,70]),([31,43,50],[62,67,70]),([33,45,52],[61,64,69])]
LIGHT=[([38,50,57],[62,66,69]),([43,55,62],[62,67,71]),([45,57,64],[61,64,69]),([38,50,57],[62,66,74])]
t=0.0; bar=0
while t<TOTAL:
    light=t>=FECHO-0.5; lo,hi=(LIGHT if light else DARK)[bar%4]
    add(drone(lo,4*BEAT+3.0),t,.26)
    if light:
        for e,m in enumerate([hi[0],hi[1],hi[2],hi[1]+12,hi[2],hi[1],hi[0]+12,hi[2]]): add(piano(m+12,2.2),t+e*BEAT/2,.12)
        add(piano(lo[0]+12,4),t,.2)
    else:
        for e in range(4): add(tick(e%2==0),t+e*BEAT,.10 if e%2==0 else .07)
        add(piano(lo[1],4.5),t,.22); add(piano(hi[bar%3],3.5),t+2*BEAT,.13)
        if bar%2==1: add(piano(hi[(bar+1)%3]+12,3),t+3*BEAT,.08)
        if bar>=4: add(thump(),t,.5); add(thump(),t+.32,.32)
        if bar%4==0: add(bell(50),t,.10)
        if bar%8==6: add(bell(56),t+2*BEAT,.06)
    t+=4*BEAT; bar+=1
y=out[:N]; y[-int(SR*4):]*=np.linspace(1,0,int(SR*4))**2; y[:int(SR*1.5)]*=np.linspace(0,1,int(SR*1.5))
y=np.tanh(y*1.2); y/=np.abs(y).max()*1.05
w=wave.open('music.wav','wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((y*32767).astype('<i2').tobytes()); w.close(); print('ok',len(y)/SR,'fecho',FECHO)
