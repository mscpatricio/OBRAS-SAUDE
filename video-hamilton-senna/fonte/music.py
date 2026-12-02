"""Trilha original: pad em lá menor, baixo pulsante e bumbo leve (104 BPM); mais contida nas cenas tristes."""
import numpy as np, wave, json
SR=44100; TLj=json.load(open('tl.json')); TOTAL=TLj['total']; BPM=104; BEAT=60/BPM
N=int(SR*TOTAL); out=np.zeros(N+SR*8); f=lambda m:440*2**((m-69)/12)
def add(sig,t,g=1.0):
    i=int(t*SR)
    if 0<=i<len(out)-len(sig): out[i:i+len(sig)]+=sig*g
def pad(notes,dur):
    t=np.arange(int(SR*dur))/SR; env=np.minimum(1,t/.8)*np.minimum(1,(dur-t)/1.2)
    return sum(np.sin(2*np.pi*f(m)*(1+d)*t+p)+.3*np.sin(4*np.pi*f(m)*(1+d)*t) for m in notes for d,p in ((0,0),(.004,1.1),(-.004,2.3)))*env/len(notes)
def bass(m,dur):
    t=np.arange(int(SR*dur))/SR; return (np.sin(2*np.pi*f(m)*t)+.35*np.sin(4*np.pi*f(m)*t))*np.exp(-5*t)*np.minimum(1,t*300)
def kick():
    t=np.arange(int(SR*.25))/SR; return np.sin(2*np.pi*(45*t+55*(1-np.exp(-30*t))/30*6))*np.exp(-14*t)
def hat():
    t=np.arange(int(SR*.05))/SR; return np.random.default_rng(1).uniform(-1,1,len(t))*np.exp(-90*t)
def pluck(m,dur=.9):
    t=np.arange(int(SR*dur))/SR; return (np.sin(2*np.pi*f(m)*t)+.5*np.sin(6*np.pi*f(m)*t)*np.exp(-8*t))*np.exp(-4.5*t)*np.minimum(1,t*500)
CH=[[45,57,60,64],[41,57,60,65],[36,55,60,64],[43,55,59,62]]  # Am F C G
sc=TLj['scenes']; calm=[(sc[2]['start'],sc[2]['end']),(sc[0]['beats'][2],sc[0]['beats'][3])]
def energy(t):
    for a,b in calm:
        if a-.5<=t<b: return 0.0
    return 1.0
t=0.0; bar=0
while t<TOTAL:
    c=CH[bar%4]; e=energy(t); add(pad(c[1:],4*BEAT+1.2),t,.20); add(pad([c[0]+12],4*BEAT+1.2),t,.10)
    for k in range(8):
        tt=t+k*BEAT/2
        if e: add(bass(c[0],BEAT/2),tt,.34 if k%2==0 else .22)
        if e and k%2==0: add(kick(),tt,.42 if k%4==0 else .28)
        if e and k%2==1: add(hat(),tt,.05)
        add(pluck(c[1+(k*2)%3]+12),tt,.08 if e else .11)
    t+=4*BEAT; bar+=1
y=out[:N]; y[-int(SR*2.5):]*=np.linspace(1,0,int(SR*2.5))**2; y[:int(SR*.4)]*=np.linspace(0,1,int(SR*.4))
y=np.tanh(y*1.3); y/=np.abs(y).max()*1.05
w=wave.open('music.wav','wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((y*32767).astype('<i2').tobytes()); w.close(); print('ok',len(y)/SR)
