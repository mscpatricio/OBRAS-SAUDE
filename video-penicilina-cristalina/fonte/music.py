"""Trilha original alegre e dinâmica: 116 BPM, dó maior, bumbo, palmas, chimbal, baixo saltitante, acordes em 'pluck' e melodia de sino."""
import numpy as np, wave, json
SR=44100; TOTAL=json.load(open('tl.json'))['total']+0.5; BPM=116; B=60/BPM; N=int(SR*TOTAL); out=np.zeros(N+SR*4); f=lambda m:440*2**((m-69)/12)
rng=np.random.default_rng(5)
def add(sig,t,g=1.0):
    i=int(t*SR)
    if 0<=i<len(out)-len(sig): out[i:i+len(sig)]+=sig*g
def kick():
    t=np.arange(int(SR*.28))/SR; return np.sin(2*np.pi*(48*t+ (110/22)*(1-np.exp(-22*t))))*np.exp(-9*t)
def clap():
    t=np.arange(int(SR*.16))/SR; n=rng.standard_normal(len(t)); n=np.convolve(n,[1,-.9],'same'); return n*np.exp(-28*t)*(1+.8*np.sin(2*np.pi*70*t)**8)
def hat(o=False):
    t=np.arange(int(SR*(.16 if o else .05)))/SR; n=rng.standard_normal(len(t)); n=np.diff(n,prepend=0); return n*np.exp(-(18 if o else 70)*t)
def bass(m,d):
    t=np.arange(int(SR*d))/SR; return (np.sin(2*np.pi*f(m)*t)+.35*np.sin(4*np.pi*f(m)*t))*np.minimum(1,t*200)*np.exp(-5*t)
def pluck(m,d=.5):
    t=np.arange(int(SR*d))/SR; return (np.sin(2*np.pi*f(m)*t)+.5*np.sin(4*np.pi*f(m)*t)*np.exp(-6*t)+.25*np.sin(6*np.pi*f(m)*t)*np.exp(-10*t))*np.exp(-7*t)*np.minimum(1,t*400)
def bell(m,d=.7):
    t=np.arange(int(SR*d))/SR; return (np.sin(2*np.pi*f(m)*t)+.4*np.sin(2*np.pi*f(m)*3*t)*np.exp(-8*t))*np.exp(-5*t)*np.minimum(1,t*500)
K,C,Hh,Ho=kick(),clap(),hat(),hat(True)
CH=[[48,[60,64,67]],[43,[59,62,67]],[45,[60,64,69]],[41,[60,65,69]]]   # C G Am F
MEL=[[76,None,79,76,None,72,74,None],[74,None,71,74,None,79,None,74],[76,None,72,76,None,81,79,None],[77,None,76,72,None,74,None,72]]
t=0.0; bar=0
while t<TOTAL:
    root,ch=CH[bar%4]; full=bar>=2
    for b in range(4):
        tb=t+b*B
        if full: add(K,tb,.9)
        if full and b in (1,3): add(C,tb,.28)
        for e in range(2):
            add(Ho if (e==1 and b==3 and bar%2==1) else Hh,tb+e*B/2,.10 if e==0 else .16)
        add(bass(root if b%2==0 else root+12,B*.5),tb,.34); add(bass(root+ (7 if b==3 else 0),B*.4),tb+B/2,.26)
        for e,off in enumerate((0,.5)):
            for m in ch: add(pluck(m+(12 if (b+e)%3==0 else 0)),tb+off*B+ (0.0 if e==0 else 0.0),.07 if e==0 else .10)
    if bar>=4:
        for e,m in enumerate(MEL[bar%4]):
            if m: add(bell(m),t+e*B/2,.11)
    t+=4*B; bar+=1
y=out[:N]; y[-int(SR*2.5):]*=np.linspace(1,0,int(SR*2.5))**2; y[:int(SR*.3)]*=np.linspace(0,1,int(SR*.3))
y=np.tanh(y*1.4); y/=np.abs(y).max()*1.05
w=wave.open('music.wav','wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((y*32767).astype('<i2').tobytes()); w.close(); print('ok',len(y)/SR)
