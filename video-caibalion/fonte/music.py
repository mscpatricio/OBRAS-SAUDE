"""Trilha original cinematográfica e sombria (pad, pulso, piano em arpejo), sintetizada do zero."""
import numpy as np, wave, json
SR=44100; BPM=92; BEAT=60/BPM; TOTAL=json.load(open('tl.json'))['total']+0.6
N=int(SR*TOTAL); out=np.zeros(N+SR*4); f=lambda m:440*2**((m-69)/12)
def add(sig,t,g=1.0):
    i=int(t*SR)
    if i<len(out)-len(sig): out[i:i+len(sig)]+=sig*g
def piano(m,dur=1.6):
    t=np.arange(int(SR*dur))/SR
    return sum(np.sin(2*np.pi*f(m)*k*t)*a for k,a in ((1,1),(2,.45),(3,.2),(4,.08)))*np.exp(-2.6*t)*np.minimum(1,t*300)
def pad(notes,dur):
    t=np.arange(int(SR*dur))/SR; env=np.minimum(1,t/1.2)*np.minimum(1,(dur-t)/1.2)
    return sum(np.sin(2*np.pi*f(m)*(1+d)*t+ph) for m in notes for d,ph in ((0,0),(.004,1),(-.004,2)))*env/len(notes)
def pulse(m):
    t=np.arange(int(SR*BEAT*.5))/SR
    return (np.sin(2*np.pi*f(m)*t)+.35*np.sin(4*np.pi*f(m)*t))*np.exp(-9*t)*np.minimum(1,t*400)
def kick():
    t=np.arange(int(SR*.3))/SR; return np.sin(2*np.pi*(42*t+50*(1-np.exp(-22*t))/22))*np.exp(-10*t)
CH={'Dm':[38,50,53,57,62],'E':[40,52,56,59,64],'C':[48,55,60,64,67],'G':[43,55,59,62,67],'Am':[45,57,60,64,69],'F':[41,53,57,60,65]}
PROG=['Am','F','Dm','E','Am','F','C','E','Dm','E','Am','Am','F','G','Am','Am']
ARP=[1,2,3,4,3,2,3,4]
t=0.0; bar=0
while t<TOTAL:
    c=CH[PROG[bar%16]]; sec=bar//8
    add(pad(c[1:],4*BEAT+2.0),t,.20)
    for e in range(8):
        add(pulse(c[0]),t+e*BEAT/2,.34 if e%2==0 else .2)
        if bar>=2: add(piano(c[ARP[e]]+12),t+e*BEAT/2,.11 if e%4 else .15)
    if bar>=4:
        add(kick(),t,.55); add(kick(),t+2*BEAT,.4)
        if sec%2==1: add(piano(c[4]+12,2.4),t,.16); add(piano(c[3]+12,2.0),t+2*BEAT,.13)
    t+=4*BEAT; bar+=1
y=out[:N]; y[-int(SR*3):]*=np.linspace(1,0,int(SR*3))**2; y[:int(SR*.4)]*=np.linspace(0,1,int(SR*.4))
y=np.tanh(y*1.2); y/=np.abs(y).max()*1.05
w=wave.open('music.wav','wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((y*32767).astype('<i2').tobytes()); w.close(); print('ok',len(y)/SR)
