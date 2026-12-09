"""Trilha original, serena e esperançosa: pad, dedilhado suave e pulso leve, em ré maior, 72 BPM."""
import numpy as np, wave, json
SR=44100; TOTAL=json.load(open('tl.json'))['total']+0.4; BPM=72; BEAT=60/BPM
N=int(SR*TOTAL); out=np.zeros(N+SR*10); f=lambda m:440*2**((m-69)/12)
def add(sig,t,g=1.0):
    i=int(t*SR)
    if 0<=i<len(out)-len(sig): out[i:i+len(sig)]+=sig*g
def pluck(m,dur=2.2):
    n=int(SR/f(m)); buf=np.random.default_rng(m).uniform(-1,1,n); buf=np.convolve(buf,np.ones(6)/6,'same'); L=int(SR*dur); y=np.empty(L)
    for i in range(0,L,n):
        seg=buf[:min(n,L-i)]; y[i:i+len(seg)]=seg; buf=0.996*(0.5*buf+0.5*np.roll(buf,1))
    return y*np.exp(-np.linspace(0,2.6,L))
def pad(notes,dur):
    t=np.arange(int(SR*dur))/SR; env=np.minimum(1,t/1.8)*np.minimum(1,(dur-t)/2.2)
    return sum(np.sin(2*np.pi*f(m)*(1+d)*t+p)+.18*np.sin(2*np.pi*f(m)*2*(1+d)*t+p) for m in notes for d,p in ((0,0),(.0035,1.1),(-.0035,2.3)))*env/len(notes)
def sub(m,dur):
    t=np.arange(int(SR*dur))/SR
    return np.sin(2*np.pi*f(m)*t)*np.minimum(1,t/.05)*np.exp(-t*1.1)
# D(add9) — Bm7 — Gmaj7 — A(sus4→A)
CH=[[38,57,62,64,66,69],[35,57,59,62,66,69],[31,55,59,62,66,71],[33,57,61,62,64,69],
    [38,57,62,64,66,69],[35,54,59,62,66,69],[31,55,59,62,64,71],[33,57,61,64,69,73]]
ARP=[1,3,4,5,4,3,2,4]
t=0.0; bar=0
while t<TOTAL:
    c=CH[bar%8]; L=4*BEAT
    add(pad(c[1:],L+2.6),t,.20); add(sub(c[0]+12,L),t,.16); add(sub(c[0]+12,L/2),t+2*BEAT,.08)
    if bar>=2:
        for e in range(8): add(pluck(c[ARP[e]]+(12 if e in (2,5) else 0)),t+e*BEAT/2+.008*e,.15 if e%4==0 else .09)
    t+=L; bar+=1
y=out[:N]; y[-int(SR*3.2):]*=np.linspace(1,0,int(SR*3.2))**2; y[:int(SR*1.2)]*=np.linspace(0,1,int(SR*1.2))
y=np.tanh(y*1.15); y/=np.abs(y).max()*1.05
w=wave.open('music.wav','wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((y*32767).astype('<i2').tobytes()); w.close(); print('ok',round(len(y)/SR,2))
