"""Trilha original serena para 'A escada': harpa (cordas dedilhadas), pad suave e sino, em ré maior, 60 BPM."""
import numpy as np, wave, json
SR=44100; TOTAL=json.load(open('tl.json'))['total']+0.6; BPM=60; BEAT=60/BPM
N=int(SR*TOTAL); out=np.zeros(N+SR*8); f=lambda m:440*2**((m-69)/12)
def add(sig,t,g=1.0):
    i=int(t*SR)
    if 0<=i<len(out)-len(sig): out[i:i+len(sig)]+=sig*g
def harp(m,dur=2.6):
    n=int(SR/f(m)); buf=np.random.default_rng(m).uniform(-1,1,n); L=int(SR*dur); y=np.empty(L)
    for i in range(0,L,n):
        seg=buf[:min(n,L-i)]; y[i:i+len(seg)]=seg; buf=0.997*(0.5*buf+0.5*np.roll(buf,1))
    return y*np.exp(-np.linspace(0,2.2,L))
def pad(notes,dur):
    t=np.arange(int(SR*dur))/SR; env=np.minimum(1,t/2.0)*np.minimum(1,(dur-t)/2.0)
    return sum(np.sin(2*np.pi*f(m)*(1+d)*t+p) for m in notes for d,p in ((0,0),(.003,1.1),(-.003,2.3)))*env/len(notes)
def bell(m,dur=4.5):
    t=np.arange(int(SR*dur))/SR
    return (np.sin(2*np.pi*f(m)*t)+.4*np.sin(2*np.pi*f(m)*2.76*t)*np.exp(-3*t)+.25*np.sin(2*np.pi*f(m)*2*t))*np.exp(-1.2*t)*np.minimum(1,t*400)
CH=[[50,57,62,66,69],[45,57,61,64,69],[47,54,59,62,66],[43,55,59,62,67],[50,57,62,66,69],[43,55,59,62,67],[45,57,61,64,69],[50,57,62,66,74]]
ARP=[0,2,3,4,3,2,4,3]
t=0.0; bar=0
while t<TOTAL:
    c=CH[bar%8]; add(pad(c[1:],4*BEAT+3.0),t,.17); add(pad([c[0]],4*BEAT+3.0),t,.16)
    for e in range(8): add(harp(c[ARP[e]]+(12 if e in (3,6) else 0)),t+e*BEAT/2+(0.01*e),.20 if e%4==0 else .13)
    if bar%4==0: add(bell(c[4]+12),t,.07)
    if bar%8==7: add(bell(81),t+2*BEAT,.05)
    t+=4*BEAT; bar+=1
y=out[:N]; y[-int(SR*4):]*=np.linspace(1,0,int(SR*4))**2; y[:int(SR*1.0)]*=np.linspace(0,1,int(SR*1.0))
y=np.tanh(y*1.2); y/=np.abs(y).max()*1.05
w=wave.open('music.wav','wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((y*32767).astype('<i2').tobytes()); w.close(); print('ok',len(y)/SR)
