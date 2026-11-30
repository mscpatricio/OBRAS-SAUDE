"""Trilha original alegre (ukulele + glockenspiel + palmas), sintetizada do zero."""
import numpy as np, wave
SR = 44100; BPM = 116; BEAT = 60 / BPM; TOTAL = 123.0
N = int(SR * TOTAL); out = np.zeros(N + SR * 3)
f = lambda m: 440 * 2 ** ((m - 69) / 12)

def add(sig, t, g=1.0):
    i = int(t * SR)
    if i < len(out) - len(sig): out[i:i + len(sig)] += sig * g

def pluck(m, dur=0.9, bright=0.5):          # Karplus-Strong: corda de ukulele
    n = int(SR / f(m)); rng = np.random.default_rng(m)
    buf = rng.uniform(-1, 1, n); L = int(SR * dur); y = np.empty(L)
    for i in range(0, L, n):
        seg = buf[:min(n, L - i)]; y[i:i + len(seg)] = seg
        buf = 0.996 * (bright * buf + (1 - bright) * np.roll(buf, 1))
    return y * np.exp(-np.linspace(0, 3, L))

def bell(m, dur=0.8):                        # glockenspiel
    t = np.arange(int(SR * dur)) / SR
    return (np.sin(2*np.pi*f(m)*t) + .35*np.sin(2*np.pi*f(m)*2.76*t)*np.exp(-9*t) + .2*np.sin(2*np.pi*f(m)*2*t)) * np.exp(-5*t)

def bass(m, dur):
    t = np.arange(int(SR * dur)) / SR
    return (np.sin(2*np.pi*f(m)*t) + .3*np.sin(4*np.pi*f(m)*t)) * np.minimum(1, t*200) * np.exp(-3.2*t)

def kick():
    t = np.arange(int(SR * .22)) / SR
    return np.sin(2*np.pi*(48*t + 60*(1-np.exp(-28*t))/28)) * np.exp(-15*t)

def clap(seed):
    t = np.arange(int(SR * .14)) / SR; r = np.random.default_rng(seed).normal(size=len(t))
    r = np.diff(r, prepend=0)                # passa-alta simples
    return r * np.exp(-34*t) * (1 + .8*np.sin(2*np.pi*55*t))

def shaker(seed):
    t = np.arange(int(SR * .05)) / SR; r = np.random.default_rng(seed).normal(size=len(t))
    return np.diff(np.diff(r, prepend=0), prepend=0) * np.exp(-70*t)

# C – G – Am – F  /  C – G – F – G   (dó maior, bem solar)
CH = {'C': [60, 64, 67, 72], 'G': [59, 62, 67, 71], 'Am': [57, 60, 64, 69], 'F': [57, 60, 65, 69]}
ROOT = {'C': 36, 'G': 43, 'Am': 45, 'F': 41}
PROG = ['C', 'G', 'Am', 'F', 'C', 'G', 'F', 'G']
MEL = [  # (batida no ciclo de 8 compassos, nota)
 (0,76),(1,79),(1.5,76),(2,72),(3,74), (4,74),(5,79),(5.5,74),(6,71),(7,74),
 (8,72),(9,76),(9.5,72),(10,69),(11,72), (12,72),(13,69),(13.5,72),(14,77),(15,76),
 (16,76),(17,79),(17.5,84),(18,79),(19,76), (20,74),(21,79),(21.5,83),(22,79),(23,74),
 (24,77),(25,81),(25.5,77),(26,72),(27,77), (28,79),(29,83),(29.5,79),(30,74),(30.5,79),(31,83)]
STRUM = [0, 1, 1.5, 2, 2.5, 3, 3.5]          # levada baixo-baixo-cima
bar = 0; t = 0.0
while t < TOTAL:
    c = PROG[bar % 8]; cyc = bar // 8
    for k, b in enumerate(STRUM):
        up = k in (2, 4, 6)
        notes = CH[c][::-1] if up else CH[c]
        for j, m in enumerate(notes):
            add(pluck(m, .7, .45 if up else .55), t + b*BEAT + j*.012, .16 if up else .22)
    add(bass(ROOT[c], BEAT*1.4), t, .5); add(bass(ROOT[c]+7, BEAT*.9), t + 2*BEAT, .38); add(bass(ROOT[c], BEAT*.5), t + 3.5*BEAT, .3)
    if cyc >= 0 and t > 2*BEAT*4 - 1e-6:      # bateria entra depois de 2 compassos
        add(kick(), t, .6); add(kick(), t + 2*BEAT, .55); add(kick(), t + 2.5*BEAT, .35)
        add(clap(bar), t + BEAT, .16); add(clap(bar+99), t + 3*BEAT, .16)
        for e in range(8): add(shaker(bar*8+e), t + e*BEAT/2, .05 if e % 2 else .03)
    if cyc % 2 == 1 or cyc == 0 and bar >= 4: # melodia de sininho
        for b, m in MEL:
            if int(b // 4) == bar % 8: add(bell(m), t + (b % 4)*BEAT, .13)
    t += 4*BEAT; bar += 1
y = out[:N]
y[-int(SR*3):] *= np.linspace(1, 0, int(SR*3)) ** 2
y[:int(SR*.05)] *= np.linspace(0, 1, int(SR*.05))
y = np.tanh(y * 1.4); y /= np.abs(y).max() * 1.05
with wave.open('music.wav', 'wb') as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((y * 32767).astype('<i2').tobytes())
print('ok', len(y) / SR)
