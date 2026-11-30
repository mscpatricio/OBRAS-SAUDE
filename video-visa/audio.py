"""Gera a narração (Piper TTS), a trilha sintética e a linha do tempo.

Uso: python3 audio.py <dir_vozes> <dir_saida>
Saídas em <dir_saida>: timeline.json, mix.wav, legendas.srt
"""
import json
import os
import subprocess
import sys
import wave

import numpy as np

from roteiro import R, CAPITULOS

SR = 44100
VOZES, OUT = sys.argv[1], sys.argv[2]
SEG = os.path.join(OUT, "seg")
os.makedirs(SEG, exist_ok=True)

NARRADOR = os.path.join(VOZES, "pt_BR-faber-medium.onnx")
SISTEMA = os.path.join(VOZES, "pt_BR-cadu-medium.onnx")


def tts(i, voz, texto):
    raw = os.path.join(SEG, f"{i:03d}_raw.wav")
    out = os.path.join(SEG, f"{i:03d}.wav")
    if os.path.exists(out):
        return out
    modelo, escala = (NARRADOR, "0.99") if voz == "n" else (SISTEMA, "1.02")
    subprocess.run(
        ["piper", "-m", modelo, "-f", raw, "--length-scale", escala, "--sentence-silence", "0.32"],
        input=texto.encode(), check=True, capture_output=True)
    if voz == "n":
        af = "highpass=f=70,acompressor=threshold=-20dB:ratio=3:attack=8:release=160,volume=1.7"
    else:  # voz do sistema: banda estreita + eco curto, como alto-falante de terminal
        af = ("highpass=f=320,lowpass=f=3300,acompressor=threshold=-24dB:ratio=6,"
              "aecho=0.8:0.6:38|71:0.28|0.16,volume=2.0")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", raw, "-af", af, "-ar", str(SR), "-ac", "1", out],
                   check=True)
    os.remove(raw)
    return out


def ler(path):
    with wave.open(path) as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768


# ── linha do tempo ───────────────────────────────────────────────
t = 0.6
itens, pcs = [], []
for i, (voz, texto, pausa, cena, deixa) in enumerate(R):
    if voz == "-":
        dur = float(texto)
        itens.append(dict(i=i, voz=voz, texto="", ini=t, fim=t + dur, cena=cena, deixa=deixa))
        t += dur
        continue
    a = ler(tts(i, voz, texto))
    dur = len(a) / SR
    itens.append(dict(i=i, voz=voz, texto=texto, ini=t, fim=t + dur, cena=cena, deixa=deixa))
    pcs.append((t, a))
    t += dur + pausa
total = t + 1.0
N = int(total * SR)

voz_mix = np.zeros(N, dtype=np.float32)
for ini, a in pcs:
    k = int(ini * SR)
    voz_mix[k:k + len(a)] += a[: N - k]

# ── trilha: drone grave, pulso lento, batida a cada capítulo ─────
rng = np.random.default_rng(7)
tt = np.arange(N) / SR
trilha = np.zeros(N, dtype=np.float32)
for f, amp, lfo in [(55.0, .50, .050), (55.4, .35, .031), (82.41, .22, .043),
                    (110.0, .12, .027), (164.8, .05, .061), (220.3, .03, .019)]:
    trilha += (amp * (0.6 + 0.4 * np.sin(2 * np.pi * lfo * tt + f)) *
               np.sin(2 * np.pi * f * tt)).astype(np.float32)
# ar: ruído filtrado bem baixo
ruido = rng.standard_normal(N).astype(np.float32)
ruido = np.convolve(ruido, np.ones(64, dtype=np.float32) / 64, mode="same")
trilha += 0.5 * ruido * (0.5 + 0.5 * np.sin(2 * np.pi * 0.013 * tt)).astype(np.float32)
# pulso (um "coração" de 2,4 s) que some no capítulo final
pulso = np.zeros(N, dtype=np.float32)
env_len = int(0.5 * SR)
env = np.exp(-np.arange(env_len) / (0.09 * SR)) * np.sin(2 * np.pi * 46 * np.arange(env_len) / SR)
for k in np.arange(2.0, total - 20, 2.4):
    j = int(k * SR)
    pulso[j:j + env_len] += env[: N - j].astype(np.float32)
trilha += 0.55 * pulso
# impacto grave na entrada de cada capítulo
imp_len = int(2.5 * SR)
ti = np.arange(imp_len) / SR
imp = (np.exp(-ti / 0.7) * np.sin(2 * np.pi * (38 + 30 * np.exp(-ti / 0.05)) * ti)).astype(np.float32)
for it in itens:
    if it["cena"].startswith("titulo"):
        j = int(it["ini"] * SR)
        trilha[j:j + imp_len] += 1.3 * imp[: N - j]
trilha /= np.max(np.abs(trilha))
# abaixa a trilha quando há voz (ducking) e faz fade nas pontas
amp_voz = np.convolve(np.abs(voz_mix), np.ones(SR // 4, dtype=np.float32) / (SR // 4), mode="same")
duck = 1.0 - 0.45 * np.clip(amp_voz / 0.05, 0, 1)
fade = np.clip(tt / 2.0, 0, 1) * np.clip((total - tt) / 3.0, 0, 1)
mix = voz_mix * 0.9 + trilha * 0.20 * duck * fade
mix = np.tanh(mix * 1.1) / np.tanh(1.1) * 0.95

with wave.open(os.path.join(OUT, "mix.wav"), "w") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((np.clip(mix, -1, 1) * 32767).astype(np.int16).tobytes())

# envelope da voz por quadro (30 fps) para a linha de onda do rodapé
FPS = 30
nq = int(total * FPS)
passo = SR // FPS
envq = [float(np.sqrt(np.mean(voz_mix[q * passo:(q + 1) * passo] ** 2))) for q in range(nq)]
m = max(envq) or 1
envq = [min(1.0, e / (m * 0.6)) for e in envq]

json.dump(dict(total=total, fps=FPS, itens=itens, env=envq, capitulos=CAPITULOS),
          open(os.path.join(OUT, "timeline.json"), "w"), ensure_ascii=False)


def ts(x):
    h, r = divmod(x, 3600); mnt, sg = divmod(r, 60)
    return f"{int(h):02d}:{int(mnt):02d}:{int(sg):02d},{int((sg % 1) * 1000):03d}"


with open(os.path.join(OUT, "legendas.srt"), "w", encoding="utf-8") as f:
    k = 0
    for it in itens:
        if it["voz"] == "-":
            continue
        k += 1
        pre = ">> " if it["voz"] == "s" else ""
        f.write(f"{k}\n{ts(it['ini'])} --> {ts(it['fim'])}\n{pre}{it['texto']}\n\n")

print(f"duração total: {total:.1f}s ({total / 60:.1f} min)")
for it in itens:
    if it["cena"].startswith("titulo"):
        c = int(it["cena"].split(":")[1])
        print(f"  {int(it['ini'] // 60)}:{int(it['ini'] % 60):02d} {CAPITULOS[c]}")
