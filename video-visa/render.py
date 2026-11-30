"""Renderiza o vídeo quadro a quadro (Pillow) e envia ao ffmpeg.

Uso:
  python3 render.py <dir_saida>                 # vídeo completo -> <dir_saida>/video.mp4
  python3 render.py <dir_saida> --still 12,95   # quadros de conferência em <dir_saida>/still_*.png
"""
import json
import math
import os
import random
import subprocess
import sys
from multiprocessing import Process

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont

from roteiro import CAPITULOS, TITULO

OUT = sys.argv[1]
TL = json.load(open(os.path.join(OUT, "timeline.json"), encoding="utf-8"))
W, H, FPS = 1920, 1080, TL["fps"]
TOTAL = TL["total"]
ENV = TL["env"]

RED, WHT, GRY, DIM = (255, 48, 38), (232, 232, 232), (125, 125, 125), (58, 58, 58)
X0, X1 = 360, 1560  # margens da área útil

_fd = "/usr/share/fonts/"
FONTES = {
    "m": _fd + "truetype/jetbrains-mono/JetBrainsMono-Regular.ttf",
    "mb": _fd + "truetype/jetbrains-mono/JetBrainsMono-Bold.ttf",
    "s": _fd + "opentype/inter/Inter-Medium.otf",
    "sb": _fd + "opentype/inter/InterDisplay-Bold.otf",
}
_fc = {}


def F(tam, k="m"):
    if (tam, k) not in _fc:
        _fc[(tam, k)] = ImageFont.truetype(FONTES[k], tam)
    return _fc[(tam, k)]


def cl(x):
    return 0.0 if x < 0 else 1.0 if x > 1 else x


def ramp(t, t0, d):
    return cl((t - t0) / d) if d > 0 else float(t >= t0)


def ease(x):
    x = cl(x)
    return x * x * (3 - 2 * x)


def col(c, a):
    a = cl(a)
    return tuple(int(v * a) for v in c)


def mix(c1, c2, a):
    a = cl(a)
    return tuple(int(c1[i] + (c2[i] - c1[i]) * a) for i in range(3))


def txt(d, xy, s, f, fill, anchor="la", track=0):
    if not track:
        d.text(xy, s, font=f, fill=fill, anchor=anchor)
        return
    larg = sum(f.getlength(ch) + track for ch in s) - track
    x, y = xy
    if anchor[0] == "m":
        x -= larg / 2
    elif anchor[0] == "r":
        x -= larg
    for ch in s:
        d.text((x, y), ch, font=f, fill=fill, anchor="l" + anchor[1])
        x += f.getlength(ch) + track


def typed(s, p):
    return s[: int(len(s) * cl(p) + 1e-6)]


def dashed(d, p0, p1, fill, w=2, dash=12, gap=10, prog=1.0):
    (x0, y0), (x1, y1) = p0, p1
    L = math.hypot(x1 - x0, y1 - y0)
    if L < 1:
        return
    ux, uy = (x1 - x0) / L, (y1 - y0) / L
    s = 0.0
    while s < L * prog:
        e = min(s + dash, L * prog)
        d.line([(x0 + ux * s, y0 + uy * s), (x0 + ux * e, y0 + uy * e)], fill=fill, width=w)
        s += dash + gap


def seg(d, p0, p1, prog, fill, w=2):
    prog = cl(prog)
    if prog <= 0:
        return
    d.line([p0, (p0[0] + (p1[0] - p0[0]) * prog, p0[1] + (p1[1] - p0[1]) * prog)], fill=fill, width=w)


def ring(d, c, r, fill, w=2):
    d.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], outline=fill, width=w)


def disc(d, c, r, fill):
    d.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], fill=fill)


def pulso(d, c, t, t0, cor=RED, n=2, per=1.6, rmax=60):
    if t < t0:
        return
    for k in range(n):
        ph = ((t - t0) / per + k / n) % 1
        ring(d, c, 8 + rmax * ph, col(cor, 1 - ph), 2)


def blink(t, per=1.0):
    return (t % per) < per / 2


def cue(B, nome, pad=1e9):
    return B["deixas"].get(nome, pad)


# ─────────────────────────── fundo e blocos ───────────────────────────
def fundo():
    im = Image.new("RGB", (W, H), (7, 7, 8))
    d = ImageDraw.Draw(im)
    for y in range(6, H, 12):
        for x in range(6, W, 12):
            d.point((x, y), fill=(26, 26, 28))
    vig = Image.new("L", (W // 8, H // 8), 0)
    dv = ImageDraw.Draw(vig)
    dv.ellipse([-40, -30, W // 8 + 40, H // 8 + 30], fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(40)).resize((W, H))
    return Image.composite(im, Image.new("RGB", (W, H), (0, 0, 0)), vig)


BG = fundo()

BLOCOS = []
for it in TL["itens"]:
    if BLOCOS and BLOCOS[-1]["cena"] == it["cena"]:
        b = BLOCOS[-1]
    else:
        b = dict(cena=it["cena"], ini=it["ini"], deixas={}, itens=[])
        BLOCOS.append(b)
    b["itens"].append(it)
    if it["deixa"]:
        b["deixas"][it["deixa"]] = it["ini"] - b["ini"]
for i, b in enumerate(BLOCOS):
    b["fim"] = BLOCOS[i + 1]["ini"] if i + 1 < len(BLOCOS) else TOTAL
    b["dur"] = b["fim"] - b["ini"]
BLOCOS[0]["ini"] = 0.0

random.seed(11)
GC, GR, GDX, GDY = 80, 46, 15, 13
GX, GY = X0 + 7, 250
GRADE = [(GX + c * GDX, GY + r * GDY, c, r) for r in range(GR) for c in range(GC)]
ORD = list(range(len(GRADE)))
random.shuffle(ORD)
RANK = [0] * len(GRADE)
for k, i in enumerate(ORD):
    RANK[i] = k / len(GRADE)
FASE = [random.random() for _ in GRADE]
PROBLEMAS = set(random.sample(range(len(GRADE)), 70))
LINHAS_DENUNCIA = [
    "meu filho almoçou no restaurante da praça",
    "6 horas depois começou a vomitar",
    "estamos no pronto-socorro agora",
    "alguém precisa ver isso",
]
PROTO = "2026-000417"


# ─────────────────────────── cenas ───────────────────────────
def c_titulo(d, t, B, arg):
    i = int(arg)
    a = ease(ramp(t, 0.15, 0.6)) * (1 - ease(ramp(t, B["dur"] - 0.6, 0.5)))
    txt(d, (960, 440), f"{i + 1:02d} / {len(CAPITULOS):02d}", F(30), col(RED, a), "mm", 6)
    txt(d, (960, 540), CAPITULOS[i].upper(), F(92, "sb"), col(WHT, a), "mm", 10)
    half = 260 * ease(ramp(t, 0.3, 1.2))
    d.line([(960 - half, 630), (960 + half, 630)], fill=col(GRY, a), width=2)


def cabecalho(d, num, t, estado=None, cor=RED, viva=9):
    txt(d, (X0, 250), f"DENÚNCIA {num:03d}", F(28), GRY, "la", 4)
    if estado is None:
        s = viva + int(max(0, t))
        estado = f"VIVA HÁ 00:{s // 60:02d}:{s % 60:02d}"
    txt(d, (X0, 296), estado, F(28, "mb"), cor, "la", 4)


def bloco_texto(d, prog, t, cor=WHT, cursor=True, y0=420):
    total = sum(len(l) for l in LINHAS_DENUNCIA)
    k = int(total * cl(prog))
    cx, cy = X0, y0
    f = F(44)
    for i, l in enumerate(LINHAS_DENUNCIA):
        s = l[: max(0, min(len(l), k))]
        k -= len(l)
        y = y0 + i * 76
        if s:
            txt(d, (X0, y), s, f, cor)
            cx, cy = X0 + f.getlength(s) + 6, y
        if k < 0:
            break
    if cursor and blink(t, 0.9):
        d.rectangle([cx, cy + 4, cx + 22, cy + 50], fill=RED)


def c_nascer(d, t, B, arg):
    cabecalho(d, 1, t - cue(B, "sys", 0))
    tx = cue(B, "texto")
    bloco_texto(d, ramp(t, tx + 1.5, 11.0), t)
    tn = cue(B, "nome")
    if t > tn + 1.2:
        a = ease(ramp(t, tn + 1.2, 0.6))
        txt(d, (X0, 760), "ORIGEM: CELULAR · PRONTO-SOCORRO", F(24), col(GRY, a), "la", 3)
        txt(d, (X0, 800), "DESTINO: QUEM PODE FAZER ALGUMA COISA", F(24), col(WHT, a), "la", 3)


def papel(d, box, a=1.0, caderno=False, cor=WHT):
    x0, y0, x1, y1 = box
    d.rectangle(box, outline=col(cor, a), width=3)
    h = y1 - y0
    if h > 60:
        larg = x1 - x0
        for i, fr in enumerate([0.78, 0.62, 0.70, 0.45]):
            y = y0 + h * (0.22 + i * 0.16)
            d.line([(x0 + larg * 0.14, y), (x0 + larg * (0.14 + 0.72 * fr), y)], fill=col(GRY, a), width=4)
        if caderno:
            for k in range(9):
                yy = y0 + h * (0.08 + k * 0.105)
                ring(d, (x0, yy), 7, col(cor, a), 2)


def gaveta(d, n_dentro, extra=0.0):
    gx0, gy0, gx1, gy1 = 700, 730, 1220, 850
    d.rectangle([gx0, gy0, gx1, gy1], outline=GRY, width=3)
    d.line([(900, gy1 - 28), (1020, gy1 - 28)], fill=GRY, width=5)
    for k in range(n_dentro):
        y = gy0 + 22 + k * 16
        d.line([(gx0 + 40, y), (gx1 - 40, y)], fill=col(WHT, 0.55), width=3)
    if extra > 0:
        y = gy0 + 22 + n_dentro * 16
        d.line([(gx0 + 40, y), (gx1 - 40, y)], fill=col(WHT, 0.55 * extra), width=3)


def c_arquivo(d, t, B, arg):
    n = int(arg)
    ts = cue(B, "sys", 0)
    if n == 1:
        marcas = [("IMPRESSA", ts + 1.6), ("CARIMBADA", ts + 2.6), ("ARQUIVADA", ts + 3.6)]
        t_mov = cue(B, "gaveta") + 1.0
    elif n == 2:
        marcas = [("VIVA HÁ 4 s", ts + 1.3), ("ARQUIVADA", ts + 3.0)]
        t_mov = ts + 3.6
    else:
        marcas = [("ANOTADA NUM CADERNO", 1.4), ("EXTRAVIADA", ts + 1.6)]
        t_mov = 1e9
    final = marcas[-1]
    estado = final[0] if t > final[1] else None
    cabecalho(d, n, t, estado, viva=9 if n == 1 else 4 if n == 2 else 6)
    for i, (m, tm) in enumerate(marcas):
        if t > tm:
            a = ease(ramp(t, tm, 0.25))
            cor = RED if i == len(marcas) - 1 else WHT
            txt(d, (1300, 380 + i * 62), "■ " + m, F(30, "mb"), col(cor, a), "la", 3)
    p = ease(ramp(t, t_mov, 1.3))
    ini = (810, 300, 1110, 670)
    fim = (740, 752 + (n - 1) * 16, 1180, 754 + (n - 1) * 16)
    box = tuple(ini[i] + (fim[i] - ini[i]) * p for i in range(4))
    a = ease(ramp(t, 0.0, 0.5))
    if n == 3:
        some = ease(ramp(t, ts + 1.8, 1.6))
        papel(d, box, a * (1 - 0.88 * some), caderno=True)
        if t > ts + 1.6:
            txt(d, (960, 485), "?", F(150, "sb"), col(RED, ease(ramp(t, ts + 1.8, 0.8))), "mm")
    elif p < 1:
        papel(d, box, a)
        if t > final[1] and p < 0.05:
            d.rectangle([838, 452, 1082, 518], outline=RED, width=4)
            txt(d, (960, 485), "ARQUIVADA", F(30, "mb"), RED, "mm", 3)
    gaveta(d, n - 1 if n < 3 else 2, extra=p if n < 3 else 0)
    txt(d, (960, 880), "GAVETA 2 · PASTA 14", F(20), DIM, "mm", 4)


def c_aberto(d, t, B, arg):
    for i in range(3):
        a = ease(ramp(t, 0.3 + i * 1.3, 0.4))
        x = 420 + i * 150
        papel(d, (x, 400, x + 110, 540), a * 0.7, caderno=(i == 2))
        if t > 0.9 + i * 1.3:
            d.line([(x + 10, 410), (x + 100, 530)], fill=RED, width=5)
            d.line([(x + 100, 410), (x + 10, 530)], fill=RED, width=5)
    txt(d, (420, 590), "3 DENÚNCIAS", F(28), col(WHT, ramp(t, 3.2, 0.5)), "la", 3)
    txt(d, (420, 632), "0 INSPEÇÕES", F(28, "mb"), col(RED, ramp(t, 3.8, 0.5)), "la", 3)
    ta = cue(B, "abre")
    if t > ta + 1.0:
        tt = t - ta - 1.0
        liga = 1.0 if tt > 0.9 else (0.25 + 0.75 * (int(tt * 14) % 2))
        d.rectangle([1040, 360, 1500, 560], outline=col(WHT, liga), width=4)
        txt(d, (1270, 460), "ABERTO", F(88, "sb"), col(WHT, liga), "mm", 6)
        txt(d, (1270, 610), "DIA SEGUINTE · 11:00", F(26), col(GRY, ramp(tt, 1.0, 0.5)), "mm", 3)
        txt(d, (1270, 652), "MESMA GELADEIRA", F(26, "mb"), col(RED, ramp(tt, 3.2, 0.5)), "mm", 3)


def fiscais(t):
    pts = []
    for k in range(3):
        x = GX + (GC - 1) * GDX * (0.5 + 0.42 * math.sin(t * 0.21 + k * 2.1))
        y = GY + (GR - 1) * GDY * (0.5 + 0.40 * math.sin(t * 0.17 + k * 1.3 + 1.0))
        pts.append((x, y))
    return pts


def c_cidade(d, t, B, arg):
    tq, tf = cue(B, "quatromil"), cue(B, "fiscais")
    if t < tq:
        a = 1 - ramp(t, tq - 0.5, 0.5)
        txt(d, (960, 480), "NÃO TEM VILÃO.", F(64, "sb"), col(WHT, a * ramp(t, 2.0, 0.4)), "mm", 6)
        txt(d, (960, 580), "TEM CONTA.", F(64, "sb"), col(RED, a * ramp(t, 3.9, 0.4)), "mm", 6)
        return
    rev = ramp(t, tq + 0.8, 7.0)
    txt(d, (X0, 180), "ESTABELECIMENTOS", F(22), GRY, "la", 4)
    txt(d, (X0 + 290, 180), f"{int(4000 * rev):,}".replace(",", "."), F(22, "mb"), WHT, "la", 4)
    pf = fiscais(t) if t > tf else []
    if t > tf:
        a = ramp(t, tf, 0.4)
        txt(d, (X1, 180), "3", F(22, "mb"), col(WHT, a), "ra", 4)
        txt(d, (X1 - 34, 180), "FISCAIS", F(22), col(GRY, a), "ra", 4)
    for i, (x, y, c, r) in enumerate(GRADE):
        if RANK[i] > rev:
            continue
        cor = DIM
        if i in PROBLEMAS and t > tf + 1.5:
            cor = mix(DIM, RED, 0.5 + 0.5 * math.sin(t * 1.4 + FASE[i] * 6.28))
        for fx, fy in pf:
            if abs(fx - x) < 34 and abs(fy - y) < 34:
                cor = WHT
        d.rectangle([x - 2, y - 2, x + 2, y + 2], fill=cor)
    for fx, fy in pf:
        disc(d, (fx, fy), 9, WHT)
        ring(d, (fx, fy), 44, col(WHT, 0.5), 2)


def c_pilha(d, t, B, arg):
    n, w, h, gap = 11, 720, 36, 12
    x0, y0 = 960 - w // 2, 240
    tv = cue(B, "voce")
    for k in range(n):
        idx = n - 1 - k  # empilha de baixo para cima
        a = ease(ramp(t, 0.2 + k * 0.22, 0.35))
        if a <= 0:
            continue
        y = y0 + idx * (h + gap) - (1 - a) * 40
        box = [x0, y, x0 + w, y + h]
        if idx == 0 and t > cue(B, "pilha") + 8.0:
            d.rectangle(box, fill=WHT)
            txt(d, (x0 + w + 30, y + h / 2), "← EM CIMA DA PILHA", F(24, "mb"), WHT, "lm", 3)
        elif idx == n - 1 and t > tv:
            d.rectangle(box, fill=RED)
            txt(d, (x0 + w + 30, y + h / 2), "← VOCÊ", F(24, "mb"), RED, "lm", 3)
        else:
            d.rectangle(box, outline=col(GRY, 0.7 * a), width=2)
    txt(d, (x0, 190), "PENDÊNCIAS · ORDEM DE CHEGADA", F(22), GRY, "la", 4)


def c_gavetas(d, t, B, arg):
    ti, tf = cue(B, "itens", 0), cue(B, "falha")
    cx, cy = 960, 540
    caixas = [
        ((X0, 250, 840, 370), "PASTA AZUL", "ALVARÁ VENCIDO EM MARÇO", ti + 0.3),
        ((1080, 250, X1, 370), "PLANILHA", "INSPEÇÃO: FEITA?", ti + 3.2),
        ((1080, 710, X1, 830), "GAVETA 5", "OUTRA DENÚNCIA, MESMO LOCAL", ti + 6.4),
        ((X0, 710, 840, 830), "CADERNO", "TELEFONEMA ANOTADO", ti + 9.0),
    ]
    for (box, a1, a2, tc) in caixas:
        a = ease(ramp(t, tc, 0.5))
        if a <= 0:
            continue
        d.rectangle(box, outline=col(GRY, a), width=2)
        txt(d, (box[0] + 24, box[1] + 26), a1, F(20), col(GRY, a), "la", 4)
        txt(d, (box[0] + 24, box[1] + 66), a2, F(26, "mb"), col(WHT, a), "la", 2)
        if t > tf:
            alvo = ((box[0] + box[2]) / 2, box[3] if box[1] < cy else box[1])
            p = ramp(t, tf + 0.2, 1.2)
            some = 1 - ease(ramp(t, tf + 2.0, 1.2))
            dashed(d, (cx, cy), alvo, col(RED, some), 3, prog=0.62 * p)
    disc(d, (cx, cy), 14, RED)
    pulso(d, (cx, cy), t, 0, rmax=46)
    txt(d, (cx, cy + 52), "VOCÊ", F(24, "mb"), RED, "mm", 4)
    if t > tf + 2.2:
        txt(d, (cx, cy - 70), "SEM LIGAÇÃO", F(24, "mb"), col(RED, ramp(t, tf + 2.2, 0.5)), "mm", 4)


def c_espalha(d, t, B, arg):
    oc, orr = 22, 30
    raio = 2 + (t - 0.8) * 7.0
    dia = 1 + int(max(0, t - 0.8) * 4.5)
    txt(d, (X0, 180), "DIA", F(22), GRY, "la", 4)
    txt(d, (X0 + 70, 180), f"{dia:02d}", F(22, "mb"), RED, "la", 4)
    for i, (x, y, c, r) in enumerate(GRADE):
        dist = math.hypot((c - oc), (r - orr) * 1.0) + FASE[i] * 7
        if t > 0.8 and dist < raio:
            a = 0.55 + 0.45 * cl((raio - dist) / 6)
            d.rectangle([x - 3, y - 3, x + 3, y + 3], fill=col(RED, a))
        else:
            d.rectangle([x - 2, y - 2, x + 2, y + 2], fill=DIM)


def telefone(d, box, a=1.0):
    d.rounded_rectangle(box, radius=34, outline=col(WHT, a), width=3)
    cx = (box[0] + box[2]) / 2
    d.line([(cx - 34, box[1] + 26), (cx + 34, box[1] + 26)], fill=col(GRY, a), width=5)


def c_boot(d, t, B, arg):
    ts = cue(B, "sys", 0)
    f = F(30)
    txt(d, (X0, 220), typed("> SISTEMA DE VIGILÂNCIA SANITÁRIA", ramp(t, ts + 0.1, 1.6)), f, WHT, "la", 2)
    if t > ts + 2.4:
        txt(d, (X0, 268), "> ONLINE", F(30, "mb"), WHT if blink(t, 1.2) or t > ts + 4 else DIM, "la", 2)
    if t > ts + 3.2:
        s = 9 + int(t - ts - 3.2)
        txt(d, (X0, 316), f"> DENÚNCIA 004 · VIVA HÁ 00:00:{s:02d}", F(30, "mb"), RED, "la", 2)
    tp = cue(B, "protocolo")
    if t > tp + 2.5:
        tt = t - tp - 2.5
        txt(d, (X0, 470), "PROTOCOLO", F(26), col(GRY, ramp(tt, 0, 0.4)), "la", 6)
        rnd = random.Random(int(t * 20))
        s = ""
        for i, ch in enumerate(PROTO):
            s += ch if (tt > 0.35 + i * 0.16 or ch == "-") else str(rnd.randint(0, 9))
        txt(d, (X0 - 4, 520), s, F(112, "mb"), WHT, "la", 2)
    tc = cue(B, "celular")
    if t > tc:
        a = ease(ramp(t, tc, 0.6))
        telefone(d, (1280, 250, 1540, 760), a)
        p = ramp(t, tc + 0.8, 1.2)
        dashed(d, (1130, 590), (1270, 590), col(GRY, a), 2, prog=p)
        if t > tc + 2.0:
            b = ease(ramp(t, tc + 2.0, 0.4))
            d.rounded_rectangle([1304, 420, 1516, 540], radius=14, outline=col(WHT, b), width=2)
            txt(d, (1320, 442), "SEU PROTOCOLO", F(17), col(GRY, b), "la", 2)
            txt(d, (1320, 482), PROTO, F(26, "mb"), col(WHT, b), "la", 0)
        if t > tc + 5.0:
            txt(d, (X0, 700), "ACOMPANHÁVEL · COBRÁVEL", F(26, "mb"), col(RED, ramp(t, tc + 5.0, 0.5)), "la", 4)


RUAS = [[(380, 470), (760, 500), (1100, 440), (1540, 480)], [(520, 240), (640, 520), (600, 860)],
        [(900, 230), (860, 540), (1010, 860)], [(380, 700), (800, 660), (1250, 740), (1540, 690)],
        [(1260, 230), (1200, 560), (1330, 860)]]


def no(d, pos, a1, a2, a, cor=WHT, lado="l"):
    disc(d, pos, 9, col(cor, a))
    ring(d, pos, 18, col(cor, a * 0.6), 2)
    dx, anc = (30, "l") if lado == "l" else (-30, "r")
    txt(d, (pos[0] + dx, pos[1] - 18), a1, F(19), col(GRY, a), anc + "m", 3)
    txt(d, (pos[0] + dx, pos[1] + 14), a2, F(24, "mb"), col(cor, a), anc + "m", 1)


def c_mapa(d, t, B, arg):
    tp, to, ts, tc = cue(B, "pino", 0), cue(B, "outras"), cue(B, "sys"), cue(B, "caderno")
    for rua in RUAS:
        d.line(rua, fill=(40, 40, 42), width=2)
    P = (860, 540)
    if t > tp + 1.6:
        a = ease(ramp(t, tp + 1.6, 0.4))
        disc(d, P, 12, col(RED, a))
        pulso(d, P, t, tp + 1.6, rmax=70)
        txt(d, (P[0], P[1] + 56), "ESTABELECIMENTO 02.118", F(22, "mb"), col(WHT, ramp(t, tp + 2.6, 0.5)), "mm", 2)
        txt(d, (P[0], P[1] + 88), "CENTRO · RUA E NÚMERO", F(18), col(GRY, ramp(t, tp + 3.0, 0.5)), "mm", 3)
    nos = [
        ((1150, 330), "DENÚNCIA 001", "ESTAVA NA GAVETA 2", to + 2.6, WHT, "l"),
        ((1210, 500), "DENÚNCIA 002", "ESTAVA NA GAVETA 5", to + 3.4, WHT, "l"),
        ((1130, 740), "ALVARÁ", "VENCIDO HÁ 212 DIAS", ts + 2.0, RED, "l"),
        ((640, 330), "ÚLTIMA INSPEÇÃO", "SEM REGISTRO", ts + 7.0, RED, "r"),
    ]
    vivos = []
    for pos, a1, a2, tn, cor, lado in nos:
        if t > tn:
            seg(d, P, pos, ease(ramp(t, tn, 0.7)), col(cor, 0.8), 2)
            no(d, pos, a1, a2, ease(ramp(t, tn + 0.5, 0.4)), cor, lado)
            vivos.append((pos, tn))
    for i in range(len(vivos)):
        for j in range(i + 1, len(vivos)):
            tn = max(vivos[i][1], vivos[j][1]) + 1.2
            seg(d, vivos[i][0], vivos[j][0], ease(ramp(t, tn, 1.0)), (70, 26, 24), 1)
    if t > tc:
        pos = (610, 760)
        a = ease(ramp(t, tc + 3.2, 0.6))
        dashed(d, P, pos, col(GRY, a * 0.8), 2, prog=0.55)
        disc(d, pos, 9, col(DIM, a))
        txt(d, (pos[0] - 30, pos[1] - 18), "DENÚNCIA 003", F(19), col(GRY, a), "rm", 3)
        txt(d, (pos[0] - 30, pos[1] + 14), "CADERNO · NUNCA ACHADA", F(24, "mb"), col(GRY, a), "rm", 1)


def c_historia(d, t, B, arg):
    y, xa, xb = 540, 420, 1500
    p = ease(ramp(t, 0.3, 3.5))
    d.line([(xa, y), (xa + (xb - xa) * p, y)], fill=GRY, width=3)
    ev = [(0.0, "MARÇO", "ALVARÁ VENCE", WHT), (0.36, "JUNHO", "DENÚNCIA 001", WHT),
          (0.68, "AGOSTO", "DENÚNCIA 002", WHT), (1.0, "HOJE", "VOCÊ", RED)]
    for i, (fr, a1, a2, cor) in enumerate(ev):
        if p < fr - 0.001:
            continue
        x = xa + (xb - xa) * fr
        a = ease(ramp(t, 0.3 + 3.5 * fr, 0.5)) if fr < 1 else ease(ramp(t, 3.8, 0.4))
        disc(d, (x, y), 11 if cor == RED else 8, col(cor, a))
        sy = -1 if i % 2 == 0 else 1
        d.line([(x, y + sy * 16), (x, y + sy * 70)], fill=col(DIM, a), width=2)
        txt(d, (x, y + sy * 100), a1, F(20), col(GRY, a), "mm", 4)
        txt(d, (x, y + sy * 140), a2, F(28, "mb"), col(cor, a), "mm", 2)
        if cor == RED:
            pulso(d, (x, y), t, 3.8, rmax=50)
    txt(d, (xa, 250), "CADASTRO ÚNICO DO ESTABELECIMENTO 02.118", F(22), col(GRY, ramp(t, 0.2, 0.6)), "la", 4)


FATORES = [("TIPO DE ATIVIDADE", "ALIMENTAÇÃO", .85), ("PÚBLICO ATENDIDO", "ALTO", .70),
           ("TEMPO SEM INSPEÇÃO", "SEM REGISTRO", 1.0), ("RECLAMAÇÕES", "3 NO ENDEREÇO", .80),
           ("VULNERÁVEIS POR PERTO", "ESCOLA A 200 m", .75)]
T_PERG = [0.0, 2.1, 4.6, 7.6, 9.9]


def c_fatores(d, t, B, arg):
    tp = cue(B, "perguntas")
    soma = 0.0
    for i, (nome, det, v) in enumerate(FATORES):
        y = 250 + i * 112
        a = ease(ramp(t, 0.4 + i * 0.25, 0.5))
        txt(d, (X0, y), nome, F(24), col(GRY, a), "la", 3)
        d.rectangle([X0, y + 44, X0 + 640, y + 58], fill=col((34, 34, 36), a))
        p = ease(ramp(t, tp + T_PERG[i] + 0.6, 1.2))
        soma += v * p
        if p > 0:
            d.rectangle([X0, y + 44, X0 + 640 * v * p, y + 58], fill=WHT)
            txt(d, (X0 + 660, y + 51), det, F(20, "mb"), col(WHT, p), "lm", 2)
    nota = int(round(soma / sum(v for _, _, v in FATORES) * 87))
    cor = RED if nota >= 70 else WHT
    txt(d, (1430, 400), "PONTUAÇÃO DE RISCO", F(22), GRY, "mm", 4)
    txt(d, (1430, 540), f"{nota:02d}", F(230, "sb"), cor, "mm")
    if nota >= 70:
        txt(d, (1430, 690), "ALTO", F(44, "mb"), RED, "mm", 10)
    txt(d, (1430, 780), "O SISTEMA CALCULA E MOSTRA.", F(19), col(GRY, ramp(t, 3.0, 0.6)), "mm", 3)
    txt(d, (1430, 812), "QUEM DECIDE É A FISCAL.", F(19, "mb"), col(WHT, ramp(t, 3.6, 0.6)), "mm", 3)


FILA = ["HOSPITAL · RENOVAÇÃO", "BANCA DE REVISTA · ALVARÁ ATRASADO", "SALÃO · TAXA NÃO RENOVADA",
        "FARMÁCIA · ROTINA", "PADARIA · ROTINA", "ESCOLA · ROTINA", "AÇOUGUE · RETORNO",
        "CLÍNICA · ROTINA", "MERCADO · ROTINA", "LANCHONETE · ROTINA"]


def c_fila(d, t, B, arg):
    ts, tb = cue(B, "sys", 0), cue(B, "sobe")
    txt(d, (X0, 190), "FILA DE INSPEÇÃO · ORDENADA POR RISCO", F(22), GRY, "la", 4)
    p = ease(ramp(t, tb + 0.3, 5.5))
    passo, y0 = 56, 250
    n = len(FILA)
    pos_voce = (n + 0.6) + (1 - (n + 0.6)) * p  # termina na posição 1 (segunda linha)
    for i, nome in enumerate(FILA):
        desce = ease(cl(i + 1 - pos_voce))
        slot = i + (1 if desce > 0.5 else 0)
        y = y0 + (i + desce) * passo
        a = ease(ramp(t, 0.2 + i * 0.08, 0.4))
        txt(d, (X0, y + 18), f"{slot + 1:03d}", F(22), col(GRY, a), "lm", 2)
        d.rectangle([X0 + 80, y + 4, X0 + 80 + 420 - i * 26, y + 32], outline=col(GRY, a * 0.8), width=2)
        txt(d, (X0 + 540, y + 18), nome, F(22), col(GRY, a), "lm", 2)
    y = y0 + pos_voce * passo
    num = int(round(340 + (2 - 340) * p))
    if p <= 0:
        txt(d, (X0 + 40, y - 14), "·  ·  ·", F(22), DIM, "mm")
    d.rectangle([X0 - 10, y - 8, X1, y + 44], fill=(0, 0, 0))
    d.rectangle([X0 + 80, y + 4, X0 + 80 + 440, y + 32], fill=RED)
    txt(d, (X0, y + 18), f"{num:03d}", F(22, "mb"), RED, "lm", 2)
    txt(d, (X0 + 540, y + 18), "VOCÊ · PROTOCOLO " + PROTO, F(22, "mb"), RED, "lm", 2)
    if t > ts + 0.6:
        txt(d, (X1, 190), "RISCO: ALTO", F(22, "mb"), col(RED, ramp(t, ts + 0.6, 0.4)), "ra", 4)


def moldura_tablet(d, a=1.0):
    d.rounded_rectangle([520, 170, 1400, 880], radius=36, outline=col(WHT, a), width=3)
    d.rounded_rectangle([548, 198, 1372, 852], radius=14, outline=col(DIM, a), width=2)


def c_tablet(d, t, B, arg):
    ta, td = cue(B, "abre", 0), cue(B, "decide")
    a = ease(ramp(t, 0.2, 0.6))
    moldura_tablet(d, a)
    txt(d, (590, 240), "07:15", F(26, "mb"), col(WHT, a), "la", 2)
    txt(d, (1330, 240), "RENATA · FISCAL SANITÁRIA", F(20), col(GRY, a), "ra", 3)
    d.line([(590, 290), (1330, 290)], fill=col(DIM, a), width=2)
    if t < ta + 2.0:
        return
    b = ease(ramp(t, ta + 2.0, 0.5))
    txt(d, (590, 330), "PRIMEIRA DA FILA", F(20), col(GRY, b), "la", 4)
    txt(d, (590, 372), "PROTOCOLO " + PROTO, F(36, "mb"), col(WHT, b), "la", 1)
    txt(d, (1330, 380), "RISCO ALTO", F(24, "mb"), col(RED, b), "ra", 3)
    linhas = ["“meu filho almoçou no restaurante da praça…”", "ALVARÁ VENCIDO HÁ 212 DIAS",
              "2 DENÚNCIAS ANTERIORES NO ENDEREÇO", "ÚLTIMA INSPEÇÃO: SEM REGISTRO"]
    lendo = int((t - td) / 1.1) if t > td else -1
    for i, l in enumerate(linhas):
        y = 470 + i * 58
        lido = lendo >= i
        if lendo == i:
            d.rectangle([578, y - 24, 1342, y + 24], fill=(34, 34, 36))
        txt(d, (590, y), l, F(24, "mb" if lido else "m"), col(WHT if lido else GRY, b), "lm", 1)
    bt = [590, 740, 1330, 812]
    if t > td + 4.6:
        d.rounded_rectangle(bt, radius=10, fill=WHT)
        txt(d, (960, 776), "INSPEÇÃO HOJE · 09:30", F(26, "mb"), (10, 10, 10), "mm", 3)
    else:
        d.rounded_rectangle(bt, radius=10, outline=col(GRY, b), width=2)
        txt(d, (960, 776), "IR ATÉ O LOCAL", F(26), col(GRY, b), "mm", 3)


ITENS = [("PIA PARA HIGIENE DAS MÃOS", True), ("CONTROLE DE PRAGAS", True), ("VALIDADE DOS PRODUTOS", False),
         ("SEPARAÇÃO DE CRU E COZIDO", True), ("HIGIENE DOS MANIPULADORES", True),
         ("TEMPERATURA DE CONSERVAÇÃO", None)]
T_ITENS = [2.4, 4.4, 5.9, 7.6, 10.6]


def c_roteiro(d, t, B, arg):
    ts, ti = cue(B, "sys", 0), cue(B, "itens")
    moldura_tablet(d)
    txt(d, (590, 240), "ROTEIRO DE INSPEÇÃO", F(24, "mb"), WHT, "la", 3)
    # ícone de sinal riscado
    for k in range(4):
        d.rectangle([1250 + k * 16, 258 - k * 9, 1260 + k * 16, 262], fill=DIM)
    d.line([(1244, 226), (1318, 268)], fill=RED, width=4)
    if t > ts + 1.6:
        txt(d, (1230, 246), "SEM CONEXÃO", F(18, "mb"), col(RED, ramp(t, ts + 1.6, 0.3)), "ra", 3)
    d.line([(590, 290), (1330, 290)], fill=DIM, width=2)
    feitos = 0
    for i, (nome, ok) in enumerate(ITENS):
        y = 345 + i * 72
        tk = ti + T_ITENS[i] if i < len(T_ITENS) else 1e9
        feito = t > tk
        feitos += feito
        d.rectangle([590, y - 18, 626, y + 18], outline=WHT if feito else GRY, width=2)
        if feito:
            a = ease(ramp(t, tk, 0.25))
            if ok:
                d.line([(597, y), (606, y + 10), (620, y - 10)], fill=col(WHT, a), width=4)
            else:
                d.line([(597, y - 11), (619, y + 11)], fill=col(RED, a), width=4)
                d.line([(619, y - 11), (597, y + 11)], fill=col(RED, a), width=4)
            d.rectangle([1140, y - 18, 1176, y + 18], outline=col(GRY, a), width=2)
            disc(d, (1158, y), 6, col(GRY, a))
            txt(d, (1330, y), f"09:{41 + i * 3}", F(20), col(GRY, a), "rm", 1)
        cor = (WHT if ok is not False else RED) if feito else GRY
        if ok is None and blink(t, 1.0):
            cor = WHT
        txt(d, (650, y), nome, F(24), cor, "lm", 1)
    txt(d, (590, 808), f"ITEM {min(26, 1 + feitos):02d} DE 26", F(20), GRY, "lm", 3)
    if t > ts + 3.0:
        txt(d, (1330, 808), "SALVO NO APARELHO · FOTO · HORA · LUGAR", F(18), col(GRY, ramp(t, ts + 3, 0.5)), "rm", 2)


def termometro(d, temp, x=640, y0=250, y1=830, lim=5.0):
    def ty(v):
        return y1 - (v + 5) / 25 * (y1 - y0)
    d.rounded_rectangle([x - 26, y0 - 20, x + 26, y1 + 20], radius=26, outline=GRY, width=3)
    for v in range(-5, 21, 5):
        d.line([(x + 40, ty(v)), (x + 58, ty(v))], fill=DIM, width=2)
        txt(d, (x + 70, ty(v)), f"{v}", F(18), DIM, "lm")
    cor = RED if temp > lim else WHT
    d.rounded_rectangle([x - 14, ty(temp), x + 14, y1 + 8], radius=12, fill=cor)
    dashed(d, (x - 110, ty(lim)), (x + 520, ty(lim)), WHT, 2)
    txt(d, (x + 530, ty(lim)), "LIMITE 5 °C", F(22, "mb"), WHT, "lm", 3)
    return cor


def c_termometro(d, t, B, arg):
    ta, ts = cue(B, "abre", 0), cue(B, "sys")
    txt(d, (X0, 190), "GELADEIRA 01 · ALIMENTO PRONTO", F(22), GRY, "la", 4)
    p = ease(ramp(t, ta + 2.4, 3.6))
    temp = -2 + 16 * p
    cor = termometro(d, temp)
    txt(d, (1300, 470), f"{temp:.0f}°", F(250, "sb"), cor, "mm")
    if t > ts + 3.2:
        a = ramp(t, ts + 3.2, 0.4)
        txt(d, (1300, 640), "9 GRAUS ACIMA DO LIMITE", F(26, "mb"), col(RED, a), "mm", 3)
    txt(d, (X1, 880), "LIMITE DE REFERÊNCIA: RDC ANVISA 216/2004", F(16), DIM, "ra", 2)


ASSIN = [(0, 0), (18, -34), (34, 8), (52, -40), (70, 6), (96, -22), (120, 2), (160, -14), (220, -6)]


def c_auto(d, t, B, arg):
    td, tcp = cue(B, "doc", 0), cue(B, "copia")
    a = ease(ramp(t, td + 0.2, 0.5))
    d.rectangle([X0 + 40, 180, 880, 870], outline=col(WHT, a), width=3)
    txt(d, (440, 232), "AUTO DE INFRAÇÃO", F(28, "mb"), col(WHT, a), "la", 3)
    txt(d, (440, 276), "Nº 0087 · " + PROTO, F(18), col(GRY, a), "la", 2)
    for i, fr in enumerate([.9, .75, .82, .5, .88, .64]):
        p = ease(ramp(t, td + 0.7 + i * 0.22, 0.5))
        y = 350 + i * 44
        d.line([(440, y), (440 + 400 * fr * p, y)], fill=GRY, width=4)
    txt(d, (440, 650), "CONSERVAÇÃO A 14 °C · LIMITE 5 °C", F(19, "mb"), col(RED, ramp(t, td + 2.0, 0.5)), "la", 1)
    d.line([(440, 800), (840, 800)], fill=DIM, width=2)
    ps = ramp(t, td + 2.6, 1.3)
    pts = [(520 + x, 780 + y) for x, y in ASSIN]
    k = ps * (len(pts) - 1)
    if k > 0:
        vis = pts[: int(k) + 1]
        if int(k) + 1 < len(pts):
            q0, q1 = pts[int(k)], pts[int(k) + 1]
            fr = k - int(k)
            vis.append((q0[0] + (q1[0] - q0[0]) * fr, q0[1] + (q1[1] - q0[1]) * fr))
        if len(vis) > 1:
            d.line(vis, fill=WHT, width=3, joint="curve")
    txt(d, (440, 826), "ASSINADO NA TELA", F(16), col(GRY, ramp(t, td + 3.6, 0.4)), "la", 3)
    if t > tcp:
        linhas = [("CÓPIA ENTREGUE AO RESPONSÁVEL", WHT, 0.4), ("O QUE CORRIGIR", GRY, 2.6),
                  ("1 · CONSERTAR A REFRIGERAÇÃO", WHT, 3.0), ("2 · DESCARTAR PRODUTOS VENCIDOS", WHT, 3.5),
                  ("PRAZO", GRY, 4.6), ("15 DIAS", RED, 4.9)]
        ys = [300, 420, 470, 520, 640, 700]
        for (s, cor, dt), y in zip(linhas, ys):
            b = ease(ramp(t, tcp + dt, 0.4))
            grande = s == "15 DIAS"
            txt(d, (980, y), s, F(64 if grande else 24, "sb" if grande else ("mb" if cor != GRY else "m")),
                col(cor, b), "la", 2 if not grande else 4)
        seg(d, (880, 310), (960, 310), ease(ramp(t, tcp + 0.2, 0.5)), GRY, 2)


def c_prazo(d, t, B, arg):
    tl, ta, ts = cue(B, "lembra", 0), cue(B, "agenda"), cue(B, "sys")
    n, cw, gp = 15, 60, 14
    x0, y = 960 - (n * cw + (n - 1) * gp) // 2, 330
    txt(d, (x0, 270), "PRAZO PARA CORREÇÃO · 15 DIAS", F(22), GRY, "la", 4)
    dias = (t - tl - 1.0) / max(0.1, (ta + 2.6 - tl - 1.0)) * n
    for i in range(n):
        box = [x0 + i * (cw + gp), y, x0 + i * (cw + gp) + cw, y + cw]
        ultimo = i == n - 1
        if dias > i + 1 and not ultimo:
            d.rectangle(box, fill=col(WHT, 0.8))
        elif ultimo and dias >= n - 1:
            d.rectangle(box, fill=WHT if t > ts + 1.0 else RED)
        else:
            d.rectangle(box, outline=RED if ultimo and t > ta else GRY, width=2)
        txt(d, ((box[0] + box[2]) / 2, y + cw + 24), f"{i + 1:02d}", F(16), DIM, "mm")
    cx = x0 + (n - 1) * (cw + gp) + cw / 2
    if t > ta:
        if t < ts + 1.0:
            pulso(d, (cx, y + cw / 2), t, ta, rmax=54)
        txt(d, (x0 + n * (cw + gp) - gp, 270), "REINSPEÇÃO NA AGENDA", F(22, "mb"),
            col(RED if t < ts + 1.0 else WHT, ramp(t, ta + 0.2, 0.4)), "ra", 3)
    if t > ts + 1.4:
        p = ease(ramp(t, ts + 1.8, 1.8))
        temp = 14 - 11 * p
        a = ramp(t, ts + 1.4, 0.4)
        txt(d, (660, 520), "TEMPERATURA", F(22), col(GRY, a), "mm", 4)
        txt(d, (660, 680), f"{temp:.0f}°", F(200, "sb"), col(RED if temp > 5 else WHT, a), "mm")
    if t > ts + 4.6:
        p = ease(ramp(t, ts + 4.8, 1.6))
        a = ramp(t, ts + 4.6, 0.4)
        txt(d, (1260, 520), "ITENS CONFORMES", F(22), col(GRY, a), "mm", 4)
        txt(d, (1260, 680), f"{int(26 * p):02d}/26", F(150, "sb"), col(WHT, a), "mm")


random.seed(5)
CENTROS = [(14, 12, 6), (40, 30, 8), (62, 10, 5), (70, 36, 6), (24, 38, 5)]
P_VOCE = 30 * GC + 40


def _quente(c, r):
    return max(math.exp(-((c - cx) ** 2 + (r - cy) ** 2) / (2 * s * s)) for cx, cy, s in CENTROS)


CALOR = [_quente(c, r) for (_, _, c, r) in GRADE]
VISITADO = [random.random() < 0.16 for _ in GRADE]
NA_CIDADE = [math.hypot((c - 40) / 40, (r - 23) / 23) < 0.98 + 0.12 * math.sin(c * 0.5) * math.cos(r * 0.7)
             for (_, _, c, r) in GRADE]


def c_painel(d, t, B, arg):
    tm, ti, tb = cue(B, "mapa", 0), cue(B, "indicadores"), cue(B, "branco")
    rev = ramp(t, tm + 3.5, 4.0)
    cores = ramp(t, tm + 9.0, 1.5)
    vx, vy = GRADE[P_VOCE][0], GRADE[P_VOCE][1]
    for i, (x, y, c, r) in enumerate(GRADE):
        if not NA_CIDADE[i] or RANK[i] > rev:
            continue
        cor = DIM
        if CALOR[i] > 0.45 + 0.3 * FASE[i]:
            cor = mix(DIM, RED, cores * (0.75 + 0.25 * math.sin(t * 1.2 + FASE[i] * 6.28)))
        elif VISITADO[i]:
            cor = mix(DIM, WHT, ramp(t, tm + 12.0, 1.5))
        sz = 3 if cor != DIM else 2
        d.rectangle([x - sz, y - sz, x + sz, y + sz], fill=cor)
    ind = [("ALVARÁS VENCENDO EM 30 DIAS", "128", 4.6), ("ENDEREÇOS COM DENÚNCIA REPETIDA", "23", 8.2),
           ("SEM INSPEÇÃO HÁ MAIS DE 1 ANO", "412", 10.8)]
    for k, (nome, val, dt) in enumerate(ind):
        a = ease(ramp(t, ti + dt, 0.5))
        if a > 0:
            x = X0 + k * 400
            d.rectangle([x, 150, x + 370, 228], fill=(7, 7, 8), outline=col(DIM, a), width=2)
            txt(d, (x + 18, 174), nome, F(17), col(GRY, a), "lm", 0)
            txt(d, (x + 18, 204), val, F(28, "mb"), col(WHT, a), "lm", 2)
    if t > tb:
        p = ease(ramp(t, tb + 3.0, 0.8))
        cor = mix(RED, WHT, p)
        disc(d, (vx, vy), 9, cor)
        ring(d, (vx, vy), 26, cor, 3)
        if p < 1:
            pulso(d, (vx, vy), t, tb, rmax=60)
        txt(d, (vx + 44, vy), "VOCÊ", F(22, "mb"), cor, "lm", 3)
    elif cores > 0.5:
        disc(d, (vx, vy), 5, RED)


MSG = ["Protocolo " + PROTO, "Inspeção realizada.", "Irregularidade encontrada", "e corrigida. Obrigado por avisar."]


def c_mensagem(d, t, B, arg):
    tm = cue(B, "msg", 0)
    a = ease(ramp(t, 0.2, 0.6))
    telefone(d, (690, 170, 1230, 880), a)
    txt(d, (960, 250), "VIGILÂNCIA SANITÁRIA", F(20, "mb"), col(GRY, a), "mm", 4)
    d.line([(730, 290), (1190, 290)], fill=col(DIM, a), width=2)
    # a mensagem que ela mandou
    d.rounded_rectangle([860, 330, 1190, 440], radius=16, outline=col(DIM, a), width=2)
    for i in range(4):
        d.line([(884, 356 + i * 20), (884 + [270, 210, 230, 150][i], 356 + i * 20)], fill=col(DIM, a), width=4)
    if t > tm + 2.4:
        b = ease(ramp(t, tm + 2.4, 0.4))
        d.rounded_rectangle([730, 490, 1150, 690], radius=16, outline=col(WHT, b), width=2)
        tot = sum(len(m) for m in MSG)
        k = int(tot * ramp(t, tm + 3.0, 6.0))
        for i, m in enumerate(MSG):
            s = m[: max(0, min(len(m), k))]
            k -= len(m)
            txt(d, (754, 524 + i * 40), s, F(20, "mb" if i == 0 else "m"), WHT, "lm")


def c_fim(d, t, B, arg):
    ts, tl = cue(B, "sys", 0), cue(B, "leu")
    if t > tl + 0.5:
        a = ease(ramp(t, tl + 0.5, 0.5))
        txt(d, (960, 540), "ALGUÉM LEU.", F(150, "sb"), col(WHT, a), "mm", 8)
        return
    some = 1 - ease(ramp(t, tl, 0.5))
    txt(d, (X0, 250), "DENÚNCIA 004", F(28), col(GRY, some), "la", 4)
    if t > ts + 1.0:
        txt(d, (X0, 296), "ENCERRADA", F(28, "mb"), col(RED, some), "la", 4)
    if t > ts + 2.4:
        txt(d, (X0 + 240, 296), "· MOTIVO: RESOLVIDA", F(28, "mb"), col(WHT, some), "la", 4)
    bloco_texto(d, 1.0, t, cor=col(GRY, some), cursor=False)
    if blink(t, 0.9) and some > 0.9:
        d.rectangle([X0, 420 + 4 * 76 + 4, X0 + 22, 420 + 4 * 76 + 50], fill=RED)


def c_creditos(d, t, B, arg):
    a = ease(ramp(t, 0.3, 0.8)) * (1 - ease(ramp(t, B["dur"] - 1.2, 1.0)))
    txt(d, (960, 330), "SISTEMA DE VIGILÂNCIA SANITÁRIA", F(56, "sb"), col(WHT, a), "mm", 8)
    txt(d, (960, 410), "EM DESENVOLVIMENTO", F(28, "mb"), col(RED, a), "mm", 10)
    d.line([(760, 480), (1160, 480)], fill=col(DIM, a), width=2)
    linhas = ["ESTE VÍDEO É UM CENÁRIO, NÃO UM REGISTRO.",
              "A CIDADE, A FISCAL, O RESTAURANTE, OS PROTOCOLOS E OS NÚMEROS SÃO INVENTADOS.",
              "REFERÊNCIAS REAIS: LEI 9.782/1999 · LEI 6.437/1977 · RDC ANVISA 216/2004.",
              "NARRAÇÃO E TRILHA SINTÉTICAS."]
    for i, l in enumerate(linhas):
        txt(d, (960, 560 + i * 48), l, F(21), col(GRY, a), "mm", 2)


CENAS = {k[2:]: v for k, v in globals().items() if k.startswith("c_")}


# ─────────────────────────── composição ───────────────────────────
def legenda(t):
    for it in TL["itens"]:
        if it["voz"] != "-" and it["ini"] <= t < it["fim"] + 0.25:
            partes, atual = [], ""
            for frase in it["texto"].replace("? ", "?|").replace(". ", ".|").replace(": ", ":|").split("|"):
                if atual and len(atual) + len(frase) > 74:
                    partes.append(atual)
                    atual = frase
                else:
                    atual = (atual + " " + frase).strip()
            partes.append(atual)
            tot = sum(len(p) for p in partes)
            fr, ac = (t - it["ini"]) / (it["fim"] - it["ini"]), 0
            for p in partes:
                ac += len(p)
                if fr <= ac / tot:
                    return it["voz"], p
            return it["voz"], partes[-1]
    return None, ""


def quadro(q):
    t = q / FPS
    B = next((b for b in BLOCOS if b["ini"] <= t < b["fim"]), BLOCOS[-1])
    tl = t - B["ini"]
    nome, _, arg = B["cena"].partition(":")
    cena = Image.new("RGB", (W, H), (0, 0, 0))
    d = ImageDraw.Draw(cena)
    CENAS[nome](d, tl, B, arg)
    fade = min(ease(ramp(tl, 0, 0.35)), 1 - ease(ramp(tl, B["dur"] - 0.35, 0.35)))
    if nome not in ("titulo", "creditos") and fade < 1:
        cena = ImageEnhance.Brightness(cena).enhance(fade)
    brilho = cena.resize((W // 6, H // 6), Image.BILINEAR).filter(ImageFilter.GaussianBlur(5))
    brilho = ImageEnhance.Brightness(brilho.resize((W, H), Image.BILINEAR)).enhance(0.75)
    im = ImageChops.add(ImageChops.add(BG, cena), brilho)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 96], fill=(0, 0, 0))
    d.rectangle([0, 984, W, H], fill=(0, 0, 0))
    # rodapé: capítulo + linha de onda guiada pela voz
    if nome not in ("titulo", "creditos"):
        cap = max((int(b["cena"].split(":")[1]) for b in BLOCOS
                   if b["cena"].startswith("titulo") and b["ini"] <= t), default=0)
        txt(d, (X0, 918), CAPITULOS[cap].upper(), F(18), GRY, "la", 5)
        pts = []
        npt = 150
        for j in range(npt + 1):
            qq = q - (npt - j)
            e = ENV[qq] if 0 <= qq < len(ENV) else 0
            x = X0 + (X1 - X0) * j / npt
            pts.append((x, 956 + 13 * e * math.sin(qq * 0.55)))
        d.line(pts, fill=(170, 170, 170), width=2)
        disc(d, pts[-1], 5, WHT)
    voz, s = legenda(t)
    if s:
        if voz == "s":
            txt(d, (960, 1032), ">> " + s.upper(), F(24, "mb"), RED, "mm", 2)
        else:
            txt(d, (960, 1032), s, F(30, "s"), (205, 205, 205), "mm")
    # abertura e encerramento em preto
    g = min(ramp(t, 0, 0.8), ramp(TOTAL - t, 0, 1.5))
    if g < 1:
        im = ImageEnhance.Brightness(im).enhance(g)
    return im


def trecho(a, b, destino):
    ff = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
         "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", destino],
        stdin=subprocess.PIPE)
    for q in range(a, b):
        ff.stdin.write(quadro(q).tobytes())
    ff.stdin.close()
    ff.wait()


if __name__ == "__main__":
    if "--still" in sys.argv:
        for s in sys.argv[sys.argv.index("--still") + 1].split(","):
            quadro(int(float(s) * FPS)).save(os.path.join(OUT, f"still_{float(s):06.1f}.png"))
        sys.exit()
    NQ, NP = int(TOTAL * FPS), os.cpu_count() or 4
    cortes = [NQ * k // NP for k in range(NP + 1)]
    partes = [os.path.join(OUT, f"parte{k}.mp4") for k in range(NP)]
    procs = [Process(target=trecho, args=(cortes[k], cortes[k + 1], partes[k])) for k in range(NP)]
    [p.start() for p in procs]
    [p.join() for p in procs]
    lista = os.path.join(OUT, "partes.txt")
    open(lista, "w").write("".join(f"file '{p}'\n" for p in partes))
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lista, "-i", os.path.join(OUT, "mix.wav"),
         "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart",
         "-metadata", f"title={TITULO}", os.path.join(OUT, "video.mp4")], check=True)
    for p in partes:
        os.remove(p)
    print("ok", os.path.join(OUT, "video.mp4"))
