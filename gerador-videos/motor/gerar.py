#!/usr/bin/env python3
"""Gerador de vídeos: roteiro (.roteiro) -> voz -> linha do tempo -> animação -> MP4 (longo 16:9, short 9:16, story 9:16).

  python3 gerar.py ../roteiros/tema.roteiro                 # tudo: longo, short, story, capa, publicacao.md
  python3 gerar.py x.roteiro --so short                     # só um formato (longo,short,story,capa)
  python3 gerar.py x.roteiro --folha                        # folha de contato (1 quadro por cena) para conferir antes de renderizar
"""
import argparse, copy, hashlib, json, os, re, subprocess, sys, wave
import numpy as np
import som

AQUI = os.path.dirname(os.path.abspath(__file__))
SR = som.SR
FORMATOS = {'longo': (1280, 720), 'short': (720, 1280), 'story': (720, 1280), 'capa': (1280, 720)}
ELENCO_PADRAO = {
    'voce': 'pele=clara cabelo=castanho/curto roupa=#e8452c simbolo=⚡ extra=faixa voz=+2',
    'mae': 'pele=clara cabelo=ruivo/coque roupa=#b78cf2 voz=+6',
    'pai': 'pele=media cabelo=preto/curto roupa=#4aa3f0 extra=bigode voz=-2',
    'vovo': 'pele=clara cabelo=branco/calvo roupa=#e9c46a extra=oculos,bigode voz=-4 ritmo=1.12',
    'vovo2': 'pele=clara cabelo=grisalho/coque roupa=#f29cc0 extra=oculos voz=+4 ritmo=1.1',
    'irma': 'pele=clara cabelo=castanho/rabo roupa=#ff7ac4 altura=0.8 voz=+8',
    'amigo': 'pele=escura cabelo=preto/cacheado roupa=#2bc48a voz=+1',
    'amiga': 'pele=morena cabelo=preto/longo roupa=#ffb300 voz=+6',
    'medico': 'pele=morena cabelo=preto/curto roupa=#2bb3a3 extra=jaleco,oculos simbolo=🩺 voz=-1',
    'medica': 'pele=media cabelo=castanho/coque roupa=#2bb3a3 extra=jaleco simbolo=🩺 voz=+5',
    'cientista': 'pele=clara cabelo=grisalho/espetado roupa=#7b5cf0 extra=jaleco,oculos voz=+0 ritmo=0.96',
    'professor': 'pele=media cabelo=castanho/topete roupa=#3b7d5b extra=oculos,gravata voz=-1',
    'chefe': 'pele=clara cabelo=preto/curto roupa=#39406b extra=gravata voz=-3',
    'vilao': 'pele=cinza cabelo=roxo/espetado roupa=#3a1c5c voz=-5',
    'robo': 'pele=cinza cabelo=preto/careca roupa=#8fa2b8 simbolo=⚙️ voz=-6 ritmo=0.94',
    # elenco fixo da série "O Léo sem filtro"
    'leo': 'pele=morena cabelo=preto/cacheado roupa=#1fa3a3 simbolo=♾️ voz=+3 ritmo=1.0 animo=0.2',
    'theo': 'pele=media cabelo=preto/curto roupa=#1b2a57 calca=#7a2233 simbolo=🧸 altura=0.85 voz=+7 ritmo=0.95',
    'beto': 'pele=clara cabelo=castanho/topete roupa=#f28b30 extra=gravata,bigode voz=-1 ritmo=0.92',
    'carla': 'pele=media cabelo=ruivo/longo roupa=#b78cf2 voz=+7 ritmo=0.9',
    'tia': 'pele=clara cabelo=loiro/coque roupa=#ff7ac4 extra=oculos voz=+6 ritmo=0.92',
    'duda': 'pele=escura cabelo=preto/espetado roupa=#2bc48a voz=+1 ritmo=0.9',
}
DESTAQUES = ['#ffd84a', '#5df27a', '#56d8ff', '#ff7ac4', '#ff9a3c']


# ----------------------------------------------------------------------------- roteiro
def kv(txt):
    d = {}
    for tok in txt.split():
        if '=' in tok:
            k, v = tok.split('=', 1)
            try: v = float(v) if re.fullmatch(r'-?\d+(\.\d+)?', v) else v
            except ValueError: pass
            d[k] = v
        elif tok: d[tok] = True
    return d


def ler(caminho):
    meta, elenco, secoes, sec, cena, modo = {}, {k: kv(v) for k, v in ELENCO_PADRAO.items()}, {}, None, None, 'meta'
    for n, bruto in enumerate(open(caminho, encoding='utf-8'), 1):
        l = bruto.strip()
        if not l or l.startswith('//'): continue
        try:
            if l.startswith('==='):
                p = l.strip('= ').split(); sec = {'nome': p[0].lower(), 'op': kv(' '.join(p[1:])), 'cenas': [], 'caps': [], 'etapas': []}
                secoes[sec['nome']] = sec; cena = None; modo = 'cenas'; chip = None; continue
            if modo == 'meta':
                if l == 'elenco:': modo = 'elenco'; continue
                k, v = l.split(':', 1); meta[k.strip()] = v.strip(); continue
            if modo == 'elenco':
                k, v = l.split(':', 1); elenco[k.strip()] = {**elenco.get(k.strip(), {}), **kv(v)}; continue
            if l.startswith('##'):
                sec['caps'].append((len(sec['cenas']), l.strip('# '))); continue
            if l.startswith('['):
                corpo = l.strip('[] '); herda = corpo.startswith('=') and cena is not None
                op = kv(corpo.lstrip('= ')); nomes = [k for k, v in op.items() if v is True]
                nova = {'fundo': cena['fundo'] if herda else 'palco', 'cor': cena.get('cor') if herda else None, 'clima': cena.get('clima') if herda else None,
                        'atores': copy.deepcopy(cena['atores']) if herda else [], 'objs': copy.deepcopy(cena['objs']) if herda else [], 'hud': [], 'falas': [], 'sfx': [],
                        'musica': cena['musica'] if cena else sec['op'].get('musica', 'alegre'), 'chip': cena.get('chip') if cena else None, 'etapa': cena.get('etapa') if cena else None, 'linha': n}
                if herda:
                    for x in nova['atores'] + nova['objs']:
                        for k in ('entra', 'atraso', 'ate', 'ateY'): x.pop(k, None)
                        if x.get('anim') in ('cai', 'explode', 'voa', 'voa_e', 'sobe', 'some', 'cresce', 'encolhe', 'persegue'): x.pop('anim')
                        if x.get('mov') in ('voa', 'cresce', 'encolhe'): x.pop('mov')
                if nomes: nova['fundo'] = nomes[0]
                for k in ('cor', 'clima', 'cam', 'trans', 'musica', 'pausa'):
                    if k in op: nova[k] = op[k]
                if nova.get('clima') == 'nenhum': nova['clima'] = None
                cena = nova; sec['cenas'].append(cena); continue
            if cena is None: raise ValueError('linha de cena antes de abrir uma cena com [fundo]')
            if l[0] in '+-':
                alvo, _, resto = l[1:].partition(' '); rem = l[0] == '-'
                if alvo.startswith('"'):
                    m = re.match(r'[+-]"([^"]*)"\s*(.*)', l); o = {'texto': m.group(1), **kv(m.group(2))}
                    cena['objs'] = [x for x in cena['objs'] if x.get('texto') != o['texto']]
                    if not rem: cena['objs'].append(o)
                elif alvo in elenco:
                    ex = next((a for a in cena['atores'] if a['quem'] == alvo), None)
                    if rem: cena['atores'] = [a for a in cena['atores'] if a['quem'] != alvo]
                    elif ex: ex.update(kv(resto))
                    else: cena['atores'].append({'quem': alvo, **kv(resto)})
                elif alvo == '*' and rem: cena['atores'], cena['objs'] = [], []
                else:
                    if re.fullmatch(r'[a-z_0-9]+', alvo): raise ValueError(f'"{alvo}" não está no elenco')
                    ex = next((o for o in cena['objs'] if o.get('emoji') == alvo), None)
                    if rem: cena['objs'] = [o for o in cena['objs'] if o.get('emoji') != alvo]
                    elif ex and 'novo' not in resto.split(): ex.update(kv(resto))
                    else: cena['objs'].append({'emoji': alvo, **{k: v for k, v in kv(resto).items() if k != 'novo'}})
                continue
            if l.startswith('!'):
                tipo, _, resto = l[1:].partition(' ')
                op = {}
                while True:
                    m = re.search(r'\s(\w+)=(\S+)$', ' ' + resto)
                    if not m: break
                    op.update(kv(m.group(0))); resto = (' ' + resto)[:m.start()].strip()
                p = [x.strip() for x in resto.split('|')]
                if tipo == 'dia':
                    if p[0] in ('fim', '0'): cena['chip'] = None; continue
                    rot = ('DIA ' + p[0]) if p[0].isdigit() else p[0]
                    cena['hud'].append({'tipo': 'dia', 'rotulo': rot, 'sub': p[1] if len(p) > 1 else '', 'icone': p[2] if len(p) > 2 else None, **op}); cena['chip'] = rot
                elif tipo == 'regra': cena['hud'].append({'tipo': 'regra', 'n': p[0], 'texto': p[1], **op})
                elif tipo == 'contador':
                    de, ate = [float(x.replace('.', '').replace(',', '.')) for x in p[1].split('>')]
                    cena['hud'].append({'tipo': 'contador', 'rotulo': p[0], 'de': de, 'ate': ate, 'suf': (' ' + p[2]) if len(p) > 2 and p[2] else '', **op})
                elif tipo == 'barra':
                    de, ate = [float(x) for x in p[1].split('>')]; cena['hud'].append({'tipo': 'barra', 'rotulo': p[0], 'de': de, 'ate': ate, **op})
                elif tipo == 'placa': cena['hud'].append({'tipo': 'placa', 'titulo': p[0], 'sub': p[1] if len(p) > 1 else '', **op})
                elif tipo == 'aviso': cena['hud'].append({'tipo': 'aviso', 'texto': p[0], 'icone': p[1] if len(p) > 1 else None, **op})
                elif tipo == 'botao': cena['hud'].append({'tipo': 'botao', 'tecla': p[0], 'texto': p[1], **op})
                elif tipo == 'onom': cena['hud'].append({'tipo': 'onom', 'texto': p[0], **op})
                elif tipo == 'etapa':
                    if p[0] not in sec['etapas']: sec['etapas'].append(p[0])
                    cena['etapa'] = sec['etapas'].index(p[0])
                elif tipo == 'sfx': cena['sfx'].append({'nome': p[0], **op})
                else: raise ValueError('HUD desconhecido: !' + tipo)
                continue
            if l.startswith('~'): cena['falas'].append({'quem': 'n', 'txt': l}); continue
            m = re.match(r'([A-ZÃÕÁÉÍÓÚÂÊÔÇ0-9_]+):\s*(.+)', l)
            if m:
                quem = m.group(1).lower()
                if quem != 'n' and quem not in elenco: raise ValueError(f'quem fala ("{quem}") não está no elenco')
                cena['falas'].append({'quem': quem, 'txt': m.group(2)}); continue
            raise ValueError('linha não reconhecida')
        except Exception as e:
            sys.exit(f'ERRO no roteiro, linha {n}: {e}\n   {l}')
    return meta, elenco, secoes


# ----------------------------------------------------------------------------- voz
_voz = None
MARCA = None  # marca d'água: {'texto': ...} ou {'img': data-URI}
ANIMO = 0.0  # 0 = narração sóbria (padrão); 1 = jovial (meta 'animo: 1')
VOGAIS = set('aeiouɐɛɔɪʊəyɨøœɑæ')


def tokens(txt):
    """'*Seu quintal* tem 18{dezoito} ovos!' -> [{t, fala:[...], dest}]"""
    out, dest = [], False
    for bruto in txt.split():
        ini = bruto.startswith('*'); fim = bruto.rstrip('.,;:!?…').endswith('*')
        if ini: dest = True
        w = bruto.replace('*', '')
        m = re.match(r'(.*?)\{(.*?)\}(.*)', w)
        mostra, fala = (m.group(1) + m.group(3), m.group(2).replace('_', ' ') + m.group(3)) if m else (w, w)
        if mostra or fala: out.append({'t': mostra, 'fala': fala.split(), 'dest': dest, 'fimdest': dest and fim})
        if fim: dest = False
    return out


def sintetizar(falado, def_voz, cache):
    """-> (áudio mono 44.1k, [(ini, fim)] por palavra falada)"""
    global _voz
    semi, ritmo, animo = float(def_voz.get('voz', 0)), float(def_voz.get('ritmo', 1.0)), float(def_voz.get('animo', ANIMO))
    h = hashlib.md5(json.dumps([falado, semi, ritmo, animo, 6]).encode()).hexdigest()[:16]; arq = os.path.join(cache, h + '.npz')
    if os.path.exists(arq):
        z = np.load(arq); return z['a'], z['w'].tolist()
    if _voz is None:
        from piper import PiperVoice
        _voz = PiperVoice.load(os.path.join(AQUI, 'vozes', 'pt_BR-faber-medium.onnx'))
    from piper import SynthesisConfig
    partes, pal, t = [], [], 0.0
    for ch in _voz.synthesize(falado, SynthesisConfig(length_scale=1.10 * ritmo, noise_scale=0.667 + 0.2 * animo, noise_w_scale=0.8 + 0.18 * animo)):
        a = ch.audio_float_array; sr = ch.sample_rate; e = np.abs(a) > 0.02 * (np.max(np.abs(a)) + 1e-9); idx = np.flatnonzero(e)
        i0, i1 = (max(0, idx[0] - int(0.02 * sr)), min(len(a), idx[-1] + int(0.07 * sr))) if len(idx) else (0, len(a))
        a = a[i0:i1]; d = len(a) / sr
        grupos, cur, pausa = [], 0.0, 0.0  # pesos por palavra fonética
        pesos = []
        for f in ch.phonemes + [' ']:
            if f == ' ':
                if cur > 0: pesos.append([cur, pausa]); cur, pausa = 0.0, 0.0
            elif f in ',;:—': pausa += 2.4
            elif f in '.!?…': pass
            elif f in 'ˈˌ̃': cur += 0.0
            elif f == 'ː': cur += 0.5
            else: cur += 1.0 if (f[0] in VOGAIS) else 0.62
        tot = sum(p + q for p, q in pesos) or 1; u = t + 0.02
        for p, q in pesos:
            dp = (d - 0.09) * p / tot; pal.append((round(u, 3), round(u + dp, 3))); u += dp + (d - 0.09) * q / tot
        partes.append(a); t += d + 0.13; partes.append(np.zeros(int(0.13 * sr), dtype=np.float32))
    bruto = np.concatenate(partes[:-1]) if partes else np.zeros(1, dtype=np.float32)
    tmp = os.path.join(cache, h); w = wave.open(tmp + '_r.wav', 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(22050)
    w.writeframes((np.clip(bruto, -1, 1) * 32767).astype('<i2').tobytes()); w.close()
    fator = 0.94 * 2 ** (semi / 12)  # timbre aprovado (0.94) + deslocamento do personagem
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', tmp + '_r.wav', '-af', f'asetrate=22050*{fator:.5f},aresample=22050,atempo={1 / fator:.5f},highpass=f=60,bass=g={3 - 2.5 * min(1, animo):.1f}:f=120,treble=g={2.5 * min(1, animo):.1f}:f=3500,acompressor=threshold=-20dB:ratio=3:attack=8:release=160,volume=1.7',
                    '-ar', str(SR), '-ac', '1', tmp + '_v.wav'], check=True)
    w = wave.open(tmp + '_v.wav'); a = np.frombuffer(w.readframes(w.getnframes()), '<i2').astype(np.float32) / 32768; w.close()
    os.remove(tmp + '_r.wav'); os.remove(tmp + '_v.wav'); np.savez(arq, a=a, w=np.array(pal)); return a, pal


def limpa_fala(p):  # texto para o sintetizador: sem caixa alta (evita soletrar) e sem símbolos
    p = re.sub(r'[“”"()\[\]]', '', p)
    return p.lower() if (p.isupper() and len(re.sub(r'\W', '', p)) > 1) else p


# ----------------------------------------------------------------------------- linha do tempo
def montar(nome, sec, elenco, cache):
    t, clips, caps, eventos, climas, ndest = 0.2, [], [], [], [], 0
    emojis = {'⏱️', '☀️', '📢'}
    def resolve(v, cena_a, inis, fim):
        if isinstance(v, str):
            if v.startswith('fala'): return max(0, inis[min(len(inis), int(v[4:])) - 1] - cena_a) if inis else 0
            if v == 'fim': return max(0, fim - cena_a - 0.9)
        return float(v or 0)
    for ci, c in enumerate(sec['cenas']):
        c['a'] = round(t, 3); inis = []; falas_ator = {}
        if not climas or climas[-1][1] != c['musica']: climas.append((t, c['musica']))
        if ci: eventos.append((t - 0.04, {'flash': 'whoosh', 'onda': 'whoosh', 'zoom': 'whoosh', 'escuro': 'impacto'}.get(c.get('trans'), 'corte')))
        t += 0.05
        for f in c['falas']:
            if f['txt'].startswith('~'): t += float(f['txt'][1:]); continue
            tk = tokens(f['txt']); falado = ' '.join(limpa_fala(w) for x in tk for w in x['fala'])
            a, pal = sintetizar(falado, elenco.get('n', {}) if f['quem'] == 'n' else elenco[f['quem']], cache)
            d = len(a) / SR; nfal = sum(len(x['fala']) for x in tk)
            if len(pal) != nfal:  # fallback: proporcional ao tamanho das palavras
                print(f'   (aviso) tempo de palavras estimado na linha: {falado[:60]}')
                tam = [len(w) + 1.5 for x in tk for w in x['fala']]; s = sum(tam); u = 0.02; pal = []
                for q in tam: pal.append((u, u + (d - 0.1) * q / s)); u += (d - 0.1) * q / s
            grito = f['txt'].rstrip('*').endswith('!') and any(x['t'].isupper() and len(re.sub(r'\W', '', x['t'])) > 2 for x in tk)
            if grito: eventos.append((t, 'impacto'))
            k = 0; grupo = []
            def fecha():
                nonlocal grupo
                if grupo: caps.append({'a': round(grupo[0]['a'], 3), 'b': round(grupo[-1]['b'] + 0.12, 3), 'grito': grito, 'p': [{'t': g['t'], 'c': g['c']} for g in grupo]}); grupo = []
            for x in tk:
                ini, fim = pal[k][0], pal[k + len(x['fala']) - 1][1]; k += len(x['fala'])
                if not x['t']: continue
                puro = re.sub(r'[,.;:]+$', '', x['t']); cor = None
                if x['dest']: cor = DESTAQUES[ndest % 5]
                elif puro.isupper() and len(re.sub(r'\W', '', puro)) > 1: cor = '#ff5a5a' if grito else '#ffd84a'
                elif re.search(r'\d', puro): cor = '#ffd84a'
                if grupo and (len(grupo) >= 2 or len(' '.join(g['t'] for g in grupo) + puro) > 13): fecha()
                grupo.append({'t': puro, 'c': cor, 'a': t + ini, 'b': t + fim})
                if x['fimdest']: ndest += 1
                if re.search(r'[,.;:!?…]$', x['t']): fecha()
            fecha()
            inis.append(t); clips.append((t, a)); falas_ator.setdefault(f['quem'], []).append([round(t, 3), round(t + d, 3)])
            t += d + 0.14
        t = max(t, c['a'] + float(c.get('pausa', 0.7 if not c['falas'] else 0)))
        t += 0.06; c['b'] = round(t, 3)
        for x in c['atores']:
            x['fala'] = falas_ator.get(x['quem'], [])
            for k in ('atraso',):
                if k in x: x[k] = resolve(x[k], c['a'], inis, t)
            for e in (x.get('segura'), x.get('chapeu'), elenco[x['quem']].get('simbolo'), elenco[x['quem']].get('chapeu')):
                if e: emojis.add(e)
        for o in c['objs']:
            if 'atraso' in o: o['atraso'] = resolve(o['atraso'], c['a'], inis, t)
            if o.get('emoji'): emojis.add(o['emoji'])
            if o.get('anim') == 'cai': eventos.append((c['a'] + o.get('atraso', 0) + 0.45, 'pop'))
            elif o.get('atraso'): eventos.append((c['a'] + o['atraso'], 'pop'))
        if any(o.get('brilho') for o in c['objs']) and not (ci and any(o.get('brilho') for o in sec['cenas'][ci - 1]['objs'])): eventos.append((c['a'] + 0.05, 'brilho'))
        for x in c['hud']:
            x['em'] = resolve(x.get('em'), c['a'], inis, t)
            for e in (x.get('icone'), x.get('tecla')):
                if e and re.search(r'[^\w\s]', e) and not e.isascii(): emojis.add(e)
            s = {'dia': 'fanfarra', 'regra': 'ding', 'placa': 'brilho', 'aviso': 'alerta', 'contador': 'conta', 'barra': 'conta', 'botao': 'carrega', 'onom': 'bonk'}[x['tipo']]
            eventos.append((c['a'] + x['em'], s))
        for s in c['sfx']: eventos.append((c['a'] + resolve(s.get('em'), c['a'], inis, t), s['nome']))
    total = t + (0.25 if nome != 'longo' else 0.9); sec['cenas'][-1]['b'] = round(total, 3)
    caps.sort(key=lambda q: q['a'])
    for q, prox in zip(caps, caps[1:]):
        if prox['a'] - q['b'] < 0.3: q['b'] = prox['a']
    voz = np.zeros(int(total * SR) + SR)
    for s, a in clips: i = int(s * SR); voz[i:i + len(a)] += a
    W, H = FORMATOS[nome]
    limpa = [{k: v for k, v in c.items() if k not in ('falas', 'sfx', 'musica', 'linha', 'pausa')} for c in sec['cenas']]
    dados = {'W': W, 'H': H, 'fps': 30, 'escala': 1.5, 'formato': nome, 'total': round(total, 3), 'elenco': elenco, 'cenas': limpa, 'caps': caps, 'emojis': sorted(emojis),
             'fixo': {'tipo': 'cronometro', 'etapas': sec['etapas']} if sec['op'].get('cronometro') else None}
    dados['marca'] = MARCA
    return dados, voz[:int(total * SR)], climas, eventos


def marca(meta):
    """Marca d'água: 'marca:' / 'marca_imagem:' no roteiro, ou os padrões gerador-videos/marca/marca.png|.txt."""
    import base64
    if meta.get('marca') == 'nenhuma': return None
    pasta = os.path.join(AQUI, '..', 'marca'); m = {'pos': meta.get('marca_pos', ''), 'op': float(meta.get('marca_opacidade', 0.7))}
    img = meta.get('marca_imagem') and os.path.join(AQUI, '..', meta['marca_imagem'])
    if not img and not meta.get('marca'):
        img = next((os.path.join(pasta, f) for f in ('marca.png', 'marca.svg', 'marca.jpg', 'marca.webp') if os.path.exists(os.path.join(pasta, f))), None)
    if img:
        tipo = {'png': 'image/png', 'svg': 'image/svg+xml', 'jpg': 'image/jpeg', 'webp': 'image/webp'}[img.rsplit('.', 1)[1].lower()]
        return {**m, 'img': f'data:{tipo};base64,' + base64.b64encode(open(img, 'rb').read()).decode()}
    txt = meta.get('marca') or (open(os.path.join(pasta, 'marca.txt'), encoding='utf-8').read().strip() if os.path.exists(os.path.join(pasta, 'marca.txt')) else '')
    return {**m, 'texto': txt} if txt else None


def roda(*cmd, **k): return subprocess.run([str(c) for c in cmd], check=True, cwd=AQUI, **k)
def hms(s): return f'{int(s) // 60:02d}:{int(s) % 60:02d}'


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('roteiro'); ap.add_argument('--so', default='longo,short,story,capa'); ap.add_argument('--folha', action='store_true'); ap.add_argument('--nucleos', type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ar = ap.parse_args(); meta, elenco, secoes = ler(ar.roteiro)
    global MARCA; MARCA = marca(meta)
    global ANIMO; ANIMO = float(meta.get('animo', 0)); elenco['n'] = kv(meta.get('voz_narrador', ''))
    slug = meta.get('slug') or os.path.splitext(os.path.basename(ar.roteiro))[0]
    saida = os.path.join(AQUI, '..', 'saida', slug); tmp = os.path.join(saida, 'tmp'); cache = os.path.join(AQUI, '..', 'saida', '_cache_voz'); os.makedirs(tmp, exist_ok=True); os.makedirs(cache, exist_ok=True)
    resumo = {}
    for nome in [x for x in ar.so.split(',') if x in secoes]:
        sec = secoes[nome]; dados, voz, climas, eventos = montar(nome, sec, elenco, cache)
        dj = os.path.join(tmp, f'dados_{nome}.js'); open(dj, 'w', encoding='utf-8').write('window.DADOS=' + json.dumps(dados, ensure_ascii=False) + ';')
        n = len(dados['cenas']); print(f'[{nome}] {dados["total"]:.1f}s · {n} cenas · {dados["total"] / n:.1f}s por cena · {len(dados["caps"])} legendas')
        resumo[nome] = {'total': dados['total'], 'capitulos': [(dados['cenas'][i]['a'] if i else 0, tit) for i, tit in sec['caps']]}
        if nome == 'capa':
            roda('node', 'render.js', dj, 'quadros', '1.2', tmp); os.replace(os.path.join(tmp, 'q00001.2.jpg'), os.path.join(saida, 'capa.jpg')); continue
        if ar.folha:
            pasta = os.path.join(tmp, 'folha_' + nome); subprocess.run(['rm', '-rf', pasta])
            ts = ','.join(f'{c["a"] + (c["b"] - c["a"]) * 0.62:.2f}' for c in dados['cenas']); roda('node', 'render.js', dj, 'quadros', ts, pasta)
            col, lin = (5, 4) if nome == 'longo' else (8, 2); larg = 384 if nome == 'longo' else 225
            roda('ffmpeg', '-v', 'error', '-y', '-pattern_type', 'glob', '-i', os.path.join(pasta, '*.jpg'), '-vf', f'scale={larg}:-1,tile={col}x{lin}', os.path.join(saida, f'folha_{nome}_%02d.jpg'))
            print('   folha de contato em', os.path.normpath(saida)); continue
        w = wave.open(os.path.join(tmp, nome + '.wav'), 'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(som.mixar(voz, dados['total'], climas, eventos), -1, 1) * 32767).astype('<i2').tobytes()); w.close()
        quadros = int(round(dados['total'] * dados['fps'])); k = min(ar.nucleos, max(1, quadros // 300)); cortes = [quadros * i // k for i in range(k + 1)]
        procs = [subprocess.Popen(['node', 'render.js', dj, 'video', str(cortes[i]), str(cortes[i + 1]), os.path.join(tmp, f'{nome}_{i}.mp4')], cwd=AQUI) for i in range(k)]
        if any(p.wait() for p in procs): sys.exit('falha na renderização')
        open(os.path.join(tmp, 'lista.txt'), 'w').write(''.join(f"file '{nome}_{i}.mp4'\n" for i in range(k)))
        final = os.path.join(saida, f'{slug}-{nome}.mp4')
        roda('ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', os.path.join(tmp, 'lista.txt'), '-i', os.path.join(tmp, nome + '.wav'), '-c:v', 'libx264', '-preset', 'medium', '-crf', '21', '-tune', 'animation', '-pix_fmt', 'yuv420p', '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-movflags', '+faststart', '-shortest', final)
        print('   pronto:', os.path.normpath(final))
    if not ar.folha and resumo:
        caps = resumo.get('longo', {}).get('capitulos', []); tit = meta.get('titulo', slug)
        md = [f'# {tit}', '', '## Vídeo longo (YouTube)', f'**Título:** {tit}', '', '**Descrição:**', meta.get('descricao', ''), '']
        if meta.get('comentario'): md += [f'Comente **{meta["comentario"]}** {meta.get("comentario_motivo", "se você chegou até o final!")}', '']
        md += [f'{hms(a)} {t}' for a, t in caps] + ['', meta.get('hashtags', ''), '', '## Short / Reels / TikTok', f'**Título:** {meta.get("titulo_short", tit)}', f'**Legenda:** {meta.get("legenda_short", meta.get("descricao", ""))} {meta.get("hashtags", "")}', '',
               '## Story', f'**Texto do adesivo/enquete:** {meta.get("enquete_story", "Você sabia disso? 👀")}', f'**Link:** vídeo completo no canal', '', '## Comentário fixado', meta.get('comentario_fixado', f'Qual foi a parte que mais te surpreendeu? Comente {meta.get("comentario", "")} 👇'), '']
        for k, v in resumo.items(): md.append(f'- {k}: {v["total"]:.0f}s')
        open(os.path.join(saida, 'publicacao.md'), 'w', encoding='utf-8').write('\n'.join(md) + '\n')


if __name__ == '__main__':
    main()
