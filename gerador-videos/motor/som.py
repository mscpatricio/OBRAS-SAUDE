"""Trilha musical procedural (por clima) + efeitos sonoros sintetizados + mixagem com a voz."""
import numpy as np

SR = 44100
rng = np.random.default_rng(7)


def _t(d): return np.arange(int(d * SR)) / SR
def _hz(m): return 440.0 * 2 ** ((m - 69) / 12)
def _pb(x, k):  # passa-baixa simples (média móvel)
    return np.convolve(x, np.ones(k) / k, mode='same') if k > 1 else x


def nota(m, d, tipo='marimba'):
    t, f = _t(d), _hz(m)
    if tipo == 'marimba': return (np.sin(2 * np.pi * f * t) * np.exp(-t / 0.16) + 0.35 * np.sin(8 * np.pi * f * t) * np.exp(-t / 0.04)) * np.minimum(1, t / 0.003)
    if tipo == 'baixo': return (np.sin(2 * np.pi * f * t) + 0.35 * np.sin(4 * np.pi * f * t) + 0.12 * np.sin(6 * np.pi * f * t)) * np.exp(-t / 0.32) * np.minimum(1, t / 0.006)
    if tipo == 'sino': return (np.sin(2 * np.pi * f * t) + 0.45 * np.sin(2 * np.pi * f * 2.76 * t) * np.exp(-t / 0.2)) * np.exp(-t / 0.55) * np.minimum(1, t / 0.004)
    if tipo == 'pad':
        y = sum(np.sin(2 * np.pi * f * k * (1 + dt) * t) / k for k in (1, 2, 3, 4) for dt in (-0.003, 0.003))
        return y * np.minimum(1, t / 0.25) * np.minimum(1, (d - t) / 0.3) * 0.22
    raise ValueError(tipo)


def bumbo(): t = _t(0.22); return np.sin(2 * np.pi * np.cumsum(48 + 120 * np.exp(-t / 0.028)) / SR) * np.exp(-t / 0.11)
def caixa(): t = _t(0.16); r = rng.standard_normal(len(t)); return (np.diff(r, prepend=0) * 0.5 * np.exp(-t / 0.055) + 0.5 * np.sin(2 * np.pi * 190 * t) * np.exp(-t / 0.04)) * 0.7
def chimbal(): t = _t(0.05); r = rng.standard_normal(len(t)); return np.diff(np.diff(r, prepend=0), prepend=0) * np.exp(-t / 0.014) * 0.16


CLIMAS = {  # bpm, acordes (fundamental midi, tipo), padrão
    'alegre': (118, [(48, 'M'), (43, 'M'), (45, 'm'), (41, 'M')]),
    'tensao': (96, [(45, 'm'), (45, 'm'), (41, 'M'), (40, 'M')]),
    'epico': (138, [(50, 'm'), (46, 'M'), (41, 'M'), (48, 'M')]),
    'calmo': (84, [(41, 'M'), (48, 'M'), (50, 'm'), (46, 'M')]),
    'misterio': (92, [(40, 'm'), (40, 'm'), (48, 'M'), (47, 'M')]),
}
_laco = {}


def laco(clima):
    if clima in _laco: return _laco[clima]
    bpm, acordes = CLIMAS[clima]; b = 60 / bpm; n = int(len(acordes) * 4 * b * SR); y = np.zeros(n + SR * 2)
    def poe(x, quando, g=1.0): i = int(quando * SR); y[i:i + len(x)] += x * g
    K, C, H = bumbo(), caixa(), chimbal()
    for k, (r, tp) in enumerate(acordes):
        t0 = k * 4 * b; tr = [0, 4 if tp == 'M' else 3, 7, 12]
        if clima == 'alegre':
            for i, p in enumerate([0, 2, 1, 2, 3, 2, 1, 2]): poe(nota(r + 24 + tr[p], 0.4), t0 + i * b / 2, 0.30)
            for q in (0, 1.5, 2, 3.5): poe(nota(r - 12 if r > 44 else r, 0.5, 'baixo'), t0 + q * b, 0.55)
            for q in (0, 2, 2.5): poe(K, t0 + q * b, 0.85)
            for q in (1, 3): poe(C, t0 + q * b, 0.5)
            for i in range(8): poe(H, t0 + i * b / 2, 1.0 if i % 2 else 0.6)
        elif clima == 'tensao':
            for i in range(8): poe(nota(r - 12, 0.3, 'baixo'), t0 + i * b / 2, 0.5 if i % 2 == 0 else 0.3)
            for q, p in ((0, 2), (1.5, 1), (2.5, 2)): poe(nota(r + 24 + tr[p] + (1 if q == 1.5 else 0), 0.5, 'sino'), t0 + q * b, 0.16)
            for q in (0, 0.5, 2, 2.5): poe(K, t0 + q * b, 0.7 if q % 1 == 0 else 0.4)
            for i in range(16): poe(H, t0 + i * b / 4, 0.4)
        elif clima == 'epico':
            poe(sum(nota(r + 12 + x, 4 * b, 'pad') for x in tr[:3]), t0, 0.5)
            for i in range(16): poe(nota(r + 24 + tr[[0, 1, 2, 3, 2, 1, 2, 3][i % 8]], 0.25), t0 + i * b / 4, 0.2)
            for i in range(8): poe(nota(r - 12 if r > 44 else r, 0.3, 'baixo'), t0 + i * b / 2, 0.5)
            for q in range(4): poe(K, t0 + q * b, 0.9)
            for q in (1, 3): poe(C, t0 + q * b, 0.6)
            for i in range(8): poe(H, t0 + i * b / 2 + b / 4, 0.8)
        elif clima == 'calmo':
            poe(sum(nota(r + 12 + x, 4 * b, 'pad') for x in tr[:3]), t0, 0.6)
            for i, p in enumerate([0, 2, 1, 3]): poe(nota(r + 24 + tr[p], 1.2, 'sino'), t0 + i * b, 0.2)
        else:
            poe(nota(r - 12, 4 * b, 'pad'), t0, 1.4)
            for q, p in ((0, 0), (1.5, 2), (3, 1)): poe(nota(r + 24 + tr[p], 1.4, 'sino'), t0 + q * b, 0.2)
            for q in (0, 2.75): poe(K, t0 + q * b, 0.45)
            for i in (2, 6, 7): poe(H, t0 + i * b / 2, 0.6)
    y[:SR * 2] += y[n:n + SR * 2]; y = y[:n]  # cauda dá a volta: laço sem emenda
    _laco[clima] = y / (np.max(np.abs(y)) + 1e-9)
    return _laco[clima]


def _sfx(nome):
    r = lambda n: rng.standard_normal(n)
    if nome == 'corte': t = _t(0.11); return _pb(r(len(t)), 9) * np.sin(np.pi * t / 0.11) ** 2 * 0.5
    if nome == 'whoosh': t = _t(0.38); x = r(len(t)); return (_pb(x, 30) * (1 - t / 0.38) + _pb(x, 5) * (t / 0.38)) * np.sin(np.pi * t / 0.38) ** 2 * 1.3
    if nome == 'ding': t = _t(0.7); return (np.sin(2 * np.pi * 1318 * t) + 0.6 * np.sin(2 * np.pi * 1976 * t)) * np.exp(-t / 0.2) * 0.5
    if nome == 'fanfarra':
        y = np.zeros(int(0.9 * SR))
        for i, m in enumerate((72, 76, 79, 84)): x = nota(m, 0.5) + 0.5 * nota(m - 12, 0.5); k = int(i * 0.085 * SR); y[k:k + len(x)] += x * 0.5
        return y
    if nome == 'brilho':
        y = np.zeros(int(0.9 * SR))
        for i, m in enumerate((84, 88, 91, 96, 100, 103)): x = nota(m, 0.4, 'sino'); k = int(i * 0.05 * SR); y[k:k + len(x)] += x * 0.3
        return y
    if nome == 'alerta': t = _t(0.5); return np.sign(np.sin(2 * np.pi * np.where((t * 4).astype(int) % 2 == 0, 880, 660) * t)) * 0.16 * np.minimum(1, (0.5 - t) / 0.05)
    if nome == 'conta':
        y = np.zeros(int(1.3 * SR))
        for i in range(16): x = nota(72 + i, 0.08) ; k = int(i * 0.07 * SR); y[k:k + len(x)] += x * 0.3
        return y
    if nome == 'bonk': t = _t(0.25); return np.sin(2 * np.pi * np.cumsum(90 + 160 * np.exp(-t / 0.03)) / SR) * np.exp(-t / 0.07) + 0.4 * np.sin(2 * np.pi * 820 * t) * np.exp(-t / 0.02)
    if nome == 'impacto': t = _t(0.7); return np.sin(2 * np.pi * np.cumsum(42 + 60 * np.exp(-t / 0.05)) / SR) * np.exp(-t / 0.22) * 1.2 + _pb(r(len(t)), 12) * np.exp(-t / 0.06) * 0.8
    if nome == 'pop': t = _t(0.09); return np.sin(2 * np.pi * np.cumsum(380 + 700 * t / 0.09) / SR) * np.sin(np.pi * t / 0.09) * 0.6
    if nome == 'carrega': t = _t(1.0); return np.sin(2 * np.pi * np.cumsum(300 + 620 * t) / SR) * 0.2 * np.minimum(1, t / 0.05) * np.minimum(1, (1 - t) / 0.05)
    if nome == 'riser': t = _t(1.4); return (_pb(r(len(t)), 6) * 0.5 + 0.3 * np.sin(2 * np.pi * np.cumsum(200 + 900 * (t / 1.4) ** 2) / SR)) * (t / 1.4) ** 2
    if nome == 'erro': t = _t(0.28); return np.sign(np.sin(2 * np.pi * 150 * t)) * 0.2 * np.minimum(1, (0.28 - t) / 0.04)
    if nome == 'moeda': t = _t(0.45); return np.sin(2 * np.pi * np.where(t < 0.08, 988, 1319) * t) * np.exp(-np.maximum(0, t - 0.08) / 0.12) * 0.35
    raise ValueError('efeito desconhecido: ' + nome)


_cache = {}
def sfx(nome):
    if nome not in _cache: _cache[nome] = _sfx(nome)
    return _cache[nome]


VOL_SFX = {'corte': 0.16, 'whoosh': 0.3, 'ding': 0.5, 'fanfarra': 0.5, 'brilho': 0.45, 'alerta': 0.5, 'conta': 0.35, 'bonk': 0.75, 'impacto': 0.6, 'pop': 0.5, 'carrega': 0.5, 'riser': 0.5, 'erro': 0.5, 'moeda': 0.5}


def mixar(voz, total, climas, eventos, vol_musica=1.0):
    """voz: mono float; climas: [(inicio, clima)]; eventos: [(t, nome)] -> estéreo float (n,2)."""
    n = int(total * SR); mus = np.zeros(n); fx = np.zeros(n + SR * 2)
    climas = sorted(climas) + [(total, None)]
    for (a, cl), (b, _) in zip(climas, climas[1:]):
        if cl in (None, 'silencio') or b <= a: continue
        i, j = int(a * SR), min(n, int(b * SR)); lp = laco(cl); seg = np.tile(lp, (j - i) // len(lp) + 1)[:j - i].copy()
        f = min(len(seg) // 2, int(0.25 * SR))
        if f: seg[:f] *= np.linspace(0, 1, f); seg[-f:] *= np.linspace(1, 0, f)
        mus[i:j] += seg
    for t, nome in eventos:
        x = sfx(nome); i = max(0, int(t * SR)); fx[i:i + len(x)] += x[:len(fx) - i] * VOL_SFX.get(nome, 0.4)
    v = np.zeros(n); v[:min(n, len(voz))] = voz[:n]
    env = _pb(np.abs(v), int(0.2 * SR)); pato = 0.36 - 0.2 * np.clip(env * 9, 0, 1)
    fim = int(1.2 * SR); mus[-fim:] *= np.linspace(1, 0, fim)
    y = v + mus * pato * vol_musica + fx[:n] * 0.7
    y = np.tanh(y * 1.05) / 1.05
    return np.stack([y, y], 1)
