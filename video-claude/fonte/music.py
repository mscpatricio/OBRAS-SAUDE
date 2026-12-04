"""Trilha original sombria: drone em ré menor, pad lento, sino grave e pulso sub, com batida surda no início de cada cena."""
import numpy as np, wave, json
SR=44100; TL=json.load(open('tl.json')); TOTAL=TL['total']; N=int(SR*TOTAL); out=np.zeros(N+SR*12); f=lambda m:440*2**((m-69)/12)
rng=np.random.default_rng(3)
def add(sig,t,g=1.0):
    i=int(t*SR)
    if 0<=i<len(out)-len(sig): out[i:i+len(sig)]+=sig*g
def pad(notes,dur):
    t=np.arange(int(SR*dur))/SR; env=np.minimum(1,t/3.0)*np.minimum(1,(dur-t)/3.0)
    y=sum(np.sin(2*np.pi*f(m)*(1+d)*t+p)+.3*np.sin(2*np.pi*f(m)*2*(1+d)*t+p) for m in notes for d,p in ((0,0),(.004,1.1),(-.004,2.3)))
    return y*env/len(notes)*(1+.15*np.sin(2*np.pi*.11*t))
def bell(m,dur=7):
    t=np.arange(int(SR*dur))/SR
    return (np.sin(2*np.pi*f(m)*t)+.5*np.sin(2*np.pi*f(m)*2.41*t)*np.exp(-2*t)+.3*np.sin(2*np.pi*f(m)*3.9*t)*np.exp(-4*t))*np.exp(-.7*t)*np.minimum(1,t*300)
def boom(dur=5):
    t=np.arange(int(SR*dur))/SR; fr=38+30*np.exp(-6*t)
    return np.sin(2*np.pi*np.cumsum(fr)/SR)*np.exp(-1.1*t)
def drone(dur):
    t=np.arange(int(SR*dur))/SR
    return (np.sin(2*np.pi*f(26)*t)+.6*np.sin(2*np.pi*f(38)*t+.4*np.sin(2*np.pi*.07*t))+.25*np.sin(2*np.pi*f(45)*t))*(.8+.2*np.sin(2*np.pi*.05*t))
add(drone(TOTAL+2),0,.20)
CH=[[50,57,62,65],[46,53,58,62],[43,50,55,58],[45,52,57,61],[50,57,60,65],[41,48,53,57],[43,50,55,58],[45,52,56,61]]
t=0.0; b=0
while t<TOTAL:
    c=CH[b%8]; add(pad(c,12),t,.13); add(pad([c[0]-12],12),t,.10)
    if b%2==0: add(bell(c[2]+12),t+3.0,.045)
    if b%4==3: add(bell(74),t+6.5,.03)
    t+=9.0; b+=1
for s in TL['scenes']: add(boom(),max(0,s['start']-.1),.5); add(bell(38,9),max(0,s['start']),.10)
y=out[:N]; y[-int(SR*4):]*=np.linspace(1,0,int(SR*4))**2; y[:int(SR*1.5)]*=np.linspace(0,1,int(SR*1.5))
y=np.tanh(y*1.3); y/=np.abs(y).max()*1.05
w=wave.open('music.wav','wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((y*32767).astype('<i2').tobytes()); w.close(); print('ok',len(y)/SR)
