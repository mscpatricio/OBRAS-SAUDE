// Palco determinístico: window.seek(ms) desenha o quadro exato daquele instante (usado por render.js).
const D = window.DADOS, W = D.W, H = D.H, VERT = H > W, U = Math.min(W, H) / 720 * (VERT ? 1.12 : 1);
const G = H * (VERT ? 0.80 : 0.86), BASE = Math.min(W, H), TOPO = D.formato === 'story' ? 0.15 : VERT ? 0.075 : 0.05;
window.EMOJI_DIR = '../node_modules/@twemoji/svg'; window.TOTAL = D.total;
const $ = id => document.getElementById(id), clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
const facil = x => 1 - (1 - clamp(x)) ** 3, mola = x => { x = clamp(x); return 1 + 2.2 * (x - 1) ** 3 + 1.2 * (x - 1) ** 2; };
const CORES = ['#ffd84a', '#5df27a', '#56d8ff', '#ff7ac4', '#ff9a3c'], CORP = ['#ff5fa2', '#2bc48a', '#3b82f6', '#f28b30', '#e04848', '#ffc93c'];
const palco = $('palco'); palco.style.width = W + 'px'; palco.style.height = H + 'px'; palco.style.setProperty('--u', U);
const fmt = n => Math.round(n).toLocaleString('pt-BR');
const img = e => `<img src="${emojiSrc(e)}">`;
const ehEmoji = s => /\p{Extended_Pictographic}/u.test(s);
let atual = -1, refs = null;

function montar(i) {
  const c = D.cenas[i]; atual = i;
  $('fundo').setAttribute('viewBox', `0 0 ${W} ${H}`); $('fundo').innerHTML = fundo(c.fundo, W, H, G, c.cor);
  const cl = { noite: 'background:rgba(14,18,82,.52);mix-blend-mode:multiply', escuro: 'background:rgba(0,0,10,.62)', alerta: 'background:radial-gradient(circle,transparent 35%,rgba(255,0,30,.6))', dourado: 'background:radial-gradient(circle,rgba(255,225,120,.5),transparent 72%)', sonho: 'background:radial-gradient(circle,transparent 40%,rgba(255,255,255,.85))', frio: 'background:rgba(120,190,255,.3);mix-blend-mode:multiply', por_do_sol: 'background:linear-gradient(rgba(255,120,60,.45),rgba(255,200,90,.15));mix-blend-mode:multiply' }[c.clima] || '';
  $('clima').style.cssText = cl;
  let h = ''; const hA = H * (VERT ? 0.29 : 0.47);
  c.atores.forEach((a, k) => {
    const def = D.elenco[a.quem] || {}, alt = hA * (a.t || 1) * (def.altura || 1), lar = alt * 2 / 3;
    h += `<div class="ator" id="a${k}" style="width:${lar}px;height:${alt}px;left:${-lar / 2}px;top:${G - alt + H * (VERT ? 0.03 : 0.045)}px;z-index:${a.z || 5}">${boneco(def, a)}${a.nome ? `<div class="tag">${String(a.nome).replace(/_/g, ' ')}</div>` : ''}</div>`;
  });
  c.objs.forEach((o, k) => {
    const tam = (o.t || 18) / 100 * BASE, cx = (o.x ?? 50) / 100 * W, cy = o.y != null ? o.y / 100 * H : G - tam * 0.42;
    if (o.texto) h += `<div class="adesivo obj" id="o${k}" data-cx="${cx}" data-cy="${cy}" style="left:0;top:0;font-size:${tam}px;color:${o.cor || '#fff'};z-index:${o.z || 6}">${o.texto}</div>`;
    else h += `<div class="obj" id="o${k}" data-cx="${cx}" data-cy="${cy}" style="width:${tam}px;height:${tam}px;left:${cx - tam / 2}px;top:${cy - tam / 2}px;z-index:${o.z || (o.frente ? 7 : 4)}">${o.brilho ? '<div class="brilho"></div><div class="halo"></div>' : ''}${img(o.emoji)}${o.brilho ? [0, 1, 2, 3, 4].map(j => `<div class="fa" style="left:${[-12, 92, 78, 4, 46][j]}%;top:${[8, 0, 80, 74, -22][j]}%">✦</div>`).join('') : ''}${o.anim === 'dorme' ? '<div class="zz">Z</div><div class="zz">z</div><div class="zz">z</div>' : ''}</div>`;
  });
  $('cena').innerHTML = h;
  // HUD da cena
  h = ''; let lin = TOPO + (D.fixo ? (VERT ? (c.etapa != null ? 0.175 : 0.125) : 0.2) : 0);
  const topoC = () => { const y = lin; lin += VERT ? 0.062 : 0.1; return y; };
  c.hud.forEach((x, k) => {
    const id = `id="h${k}"`;
    if (x.tipo === 'dia') h += `<div class="h pilula dia" ${id} style="left:${VERT ? 6 : 3.5}%;top:${(TOPO + (D.fixo ? 0.19 : 0.01)) * 100}%;transform-origin:0 0"><div class="l1"><span class="moeda">${img(x.icone || '☀️')}</span>${x.rotulo}</div>${x.sub ? `<div class="l2">${x.sub}</div>` : ''}</div>`;
    else if (x.tipo === 'regra') h += `<div class="h centro" ${id} style="top:${topoC() * 100}%"><div class="pilula regra"><span class="moeda">${x.n}</span>${x.texto}</div></div>`;
    else if (x.tipo === 'aviso') h += `<div class="h centro" ${id} style="top:${topoC() * 100}%"><div class="pilula aviso"><span class="moeda">${img(x.icone || '📢')}</span><span>${x.texto}</span></div></div>`;
    else if (x.tipo === 'contador') h += `<div class="h pilula cont" ${id} style="right:${VERT ? 5 : 3}%;top:${(VERT ? topoC() : TOPO + 0.01 + (c.hud.some(q => q.tipo === 'barra') && 0)) * 100}%;transform-origin:100% 0"><small>${x.rotulo}</small><b></b></div>`;
    else if (x.tipo === 'barra') h += `<div class="h pilula barra" ${id} style="${VERT ? 'left:5%' : 'right:3%'};top:${(VERT ? topoC() : TOPO + 0.01 + (c.hud.some(q => q.tipo === 'contador') ? 0.15 : 0)) * 100}%"><small><span>${x.rotulo}</span><span class="v"></span></small><i><u></u></i></div>`;
    else if (x.tipo === 'placa') h += `<div class="h centro" ${id} style="top:${x.y ?? (VERT ? 24 : 16)}%"><div class="placa"><h1>${x.titulo.split(' ').map((p, j) => `<span style="color:${CORP[(j + i) % 6]}">${p}</span>`).join(' ')}</h1>${x.sub ? `<h2>${x.sub}</h2>` : ''}</div></div>`;
    else if (x.tipo === 'botao') h += `<div class="h pilula botao" ${id} style="left:${x.x ?? 50}%;top:${x.y ?? 40}%"><span class="tecla">${ehEmoji(x.tecla) ? img(x.tecla) : `<span>${x.tecla}</span>`}</span>${x.texto}</div>`;
    else if (x.tipo === 'onom') h += `<div class="h onom" ${id} style="left:${x.x ?? 50}%;top:${x.y ?? 30}%;background:${x.cor || '#ffd21f'}">${x.texto}</div>`;
  });
  $('hud').innerHTML = h;
  // HUD fixo
  h = '';
  if (D.fixo && D.fixo.tipo === 'cronometro') h += `<div class="h" style="left:0;right:0;top:${TOPO * 100}%;display:flex;flex-direction:column;align-items:center;gap:${6 * U}px"><div class="pilula crono"><b>${img('⏱️')}<span id="relogio"></span></b><div class="pts">${D.fixo.etapas.map((_, j) => `<i style="background:${j <= (c.etapa ?? -1) ? CORES[j % 5] : ''}"></i>`).join('')}</div></div>${c.etapa != null && c.etapa >= 0 ? `<div class="pilula etapa">${D.fixo.etapas[c.etapa]}</div>` : ''}</div>`;
  if (c.chip) h += `<div class="h pilula chip" id="chip" style="left:${VERT ? 5 : 3}%;top:${(TOPO + (D.fixo ? 0.19 : 0.012)) * 100}%">${c.chip}</div>`;
  $('fixo').innerHTML = h;
  refs = { c, at: c.atores.map((a, k) => { const e = $('a' + k), q = s => e.querySelector(s); return { e, a, corpo: q('.corpo'), bE: q('.bracoE'), bD: q('.bracoD'), pE: q('.pernaE'), pD: q('.pernaD'), cab: q('.cabeca'), oA: q('.olhosA'), oF: q('.olhosF'), mA: q('.bocaA'), mF: q('.bocaF'), sombra: q('.sombra') }; }), ob: c.objs.map((o, k) => ({ e: $('o' + k), o })), hud: c.hud.map((x, k) => ({ e: $('h' + k), x })), gira: [...document.querySelectorAll('#fundo .gira')], der: [...document.querySelectorAll('#fundo .deriva,#fundo .sobe,#fundo .cai')], pis: [...document.querySelectorAll('#fundo .pisca')] };
}

function rot(g, ang) { if (g) g.setAttribute('transform', `rotate(${ang} ${g.dataset.px} ${g.dataset.py})`); }

function atualizar(t) {
  const { c } = refs, tau = t - c.a, dur = c.b - c.a, p = clamp(tau / dur);
  // câmera
  let z = 1, tx = 0, ty = 0, ox = 50, oy = 50; const cam = c.cam || (atual % 2 ? 'zoom' : 'afasta');
  if (cam === 'zoom') z = 1.02 + 0.09 * p; else if (cam === 'afasta') z = 1.11 - 0.09 * p;
  else if (cam === 'esq') { z = 1.1; tx = (0.5 - p) * W * 0.07; } else if (cam === 'dir') { z = 1.1; tx = (p - 0.5) * W * 0.07; }
  else if (cam === 'treme') { z = 1.08; tx = Math.sin(t * 61) * 9 * U; ty = Math.cos(t * 53) * 9 * U; }
  else if (cam === 'sobe') { z = 1.12; ty = (p - 0.5) * H * 0.08; } else if (cam === 'lento') z = 1.04 + 0.03 * p;
  else if (cam.startsWith('foco')) { const [, fx, fy, fz] = cam.split(/[:,]/); ox = +fx; oy = +fy; z = (+fz || 1.6) + 0.06 * p; }
  let soco = 0.05 * (1 - facil(tau / 0.22)); if (c.trans === 'zoom') soco = 0.5 * (1 - facil(tau / 0.4));
  $('mundo').style.transformOrigin = `${ox}% ${oy}%`; $('mundo').style.transform = `translate(${tx}px,${ty}px) scale(${z + soco})`;
  const ov = $('over');
  if (c.trans === 'flash' && tau < 0.35) ov.style.cssText = `background:#fff;opacity:${1 - tau / 0.35}`;
  else if (c.trans === 'onda' && tau < 0.45) ov.style.cssText = `background:linear-gradient(100deg,transparent 0 20%,${CORES[atual % 5]} 20% 60%,#fff 60% 80%,transparent 80%);transform:translateX(${(tau / 0.45 * 2.4 - 1.2) * 100}%)`;
  else if (c.trans === 'escuro' && tau < 0.5) ov.style.cssText = `background:#05030f;opacity:${1 - tau / 0.5}`;
  else ov.style.cssText = '';
  if (c.clima === 'alerta') $('clima').style.opacity = 0.55 + 0.45 * Math.sin(t * 9);
  refs.gira.forEach(g => g.setAttribute('transform', `rotate(${t * 9} ${g.dataset.cx} ${g.dataset.cy})`));
  refs.der.forEach(g => { const v = +g.dataset.v, cl = g.getAttribute('class'); g.setAttribute('transform', cl === 'deriva' ? `translate(${((t * v) % (W * 0.3)) - W * 0.15} ${Math.sin(t * 1.3 + v) * 8})` : cl === 'sobe' ? `translate(0 ${-((t * v) % (H * 0.4))})` : `translate(${Math.sin(t + v) * 12} ${(t * v) % (H * 0.4)})`); });
  refs.pis.forEach((g, k) => g.style.opacity = 0.45 + 0.55 * Math.abs(Math.sin(t * 2.2 + k * 1.7)));
  // atores
  refs.at.forEach(({ e, a, corpo, bE, bD, pE, pD, cab, oA, oF, mA, mF, sombra }, k) => {
    const loc = tau - (a.atraso || 0), pose = a.pose || 'parado', ang = POSES[pose] || POSES.parado;
    let x = a.x ?? 50, y = a.y || 0, sx = 1, sy = 1, r = 0, aE = ang[0], aD = ang[1], lE = 0, lD = 0, inc = 0, bob = Math.sin(t * 3.1 + k * 1.9) * 1.2;
    const dir = a.ate != null ? Math.sign(a.ate - x) : (a.vira ? -1 : 1);
    if (a.ate != null) x += (a.ate - x) * clamp(loc / Math.max(0.4, dur - (a.atraso || 0) - 0.1));
    if (loc < 0) { e.style.display = 'none'; return; } e.style.display = '';
    const en = mola(loc / 0.38), e0 = 1 - facil(loc / 0.3);
    if (a.entra === 'esq') x -= 70 * e0; else if (a.entra === 'dir') x += 70 * e0; else if (a.entra === 'baixo') y -= 80 * e0; else if (a.entra === 'cima') y += 110 * e0; else if (a.entra === 'pop') { sx *= en; sy *= en; }
    if (pose === 'corre' || pose === 'anda') { const w = pose === 'corre' ? 15 : 8, am = pose === 'corre' ? 42 : 22, s = Math.sin(t * w + k); lE = s * am; lD = -s * am; aE = -s * am * 1.3 + 10; aD = s * am * 1.3 - 10; inc = (pose === 'corre' ? 9 : 3) * dir; bob = Math.abs(Math.cos(t * w + k)) * -5; }
    else if (pose === 'acena') aD = -150 + Math.sin(t * 10) * 20;
    else if (pose === 'comemora') { y += Math.abs(Math.sin(t * 6.5 + k)) * 7; aE += Math.sin(t * 13) * 12; aD -= Math.sin(t * 13) * 12; }
    else if (pose === 'treme' || pose === 'medo') x += Math.sin(t * 70 + k) * 0.35;
    else if (pose === 'deitado') { r = -90 * (a.vira ? -1 : 1); y -= 6; }
    else if (pose === 'cai') { r = loc * 540; y += Math.max(0, 40 - 90 * (loc - 0.65) ** 2 * 2.2); }
    else if (pose === 'senta') { lE = -80; lD = -80; y -= 9; }
    else if (pose === 'pensa') aD += Math.sin(t * 2) * 4;
    else if (pose === 'empurra') inc = 12 * dir;
    if (a.mov === 'pula') y += Math.abs(Math.sin(t * 7 + k)) * 9; else if (a.mov === 'treme') x += Math.sin(t * 70 + k) * 0.4; else if (a.mov === 'flutua') y += 6 + Math.sin(t * 2.5) * 3; else if (a.mov === 'voa') { y += 30 * facil(loc / 0.5) + Math.sin(t * 3) * 3; r = 20 * dir; } else if (a.mov === 'gira') r = t * 360; else if (a.mov === 'cresce') { const q = 1 + 0.5 * p; sx *= q; sy *= q; } else if (a.mov === 'encolhe') { const q = 1 - 0.5 * p; sx *= q; sy *= q; } else if (a.mov === 'lento') { x += (p - 0.5) * 3; }
    const fala = (a.fala || []).some(([f0, f1]) => t >= f0 && t <= f1), abre = fala && Math.sin(t * 34) > -0.2;
    if (mF) { mF.style.display = abre ? '' : 'none'; mA.style.display = abre ? 'none' : ''; }
    if (oF) { const pisc = ((t + k * 0.7) % 3.3) < 0.12; oF.style.display = pisc ? '' : 'none'; oA.style.display = pisc ? 'none' : ''; }
    if (fala) { sy *= 1 + 0.02 * Math.sin(t * 17); }
    rot(bE, aE); rot(bD, aD); rot(pE, lE); rot(pD, lD);
    cab.setAttribute('transform', `rotate(${(fala ? Math.sin(t * 8.5) * 3 : Math.sin(t * 1.7 + k) * 1.5) + inc * 0.3} 100 130)`);
    corpo.setAttribute('transform', `translate(0 ${bob}) rotate(${inc} 100 290)`);
    sombra.style.display = (pose === 'deitado' || y > 3) ? 'none' : '';
    e.style.transformOrigin = pose === 'deitado' ? '50% 82%' : '50% 100%';
    e.style.transform = `translate(${x / 100 * W}px,${-y / 100 * H}px) rotate(${r}deg) scale(${sx * (a.vira ? -1 : 1)},${sy})`;
    const tag = e.querySelector('.tag'); if (tag) tag.style.transform = `translateX(-50%) scaleX(${a.vira ? -1 : 1}) rotate(${-r}deg)`;
  });
  // objetos
  refs.ob.forEach(({ e, o }, k) => {
    const loc = tau - (o.atraso || 0); if (loc < 0) { e.style.display = 'none'; return; } e.style.display = '';
    let dx = 0, dy = 0, s = o.entra === 'nada' ? 1 : mola(loc / 0.3), r = o.rot || 0, op = 1; const an = o.anim || (o.texto ? 'pulsa' : 'respira'), q = clamp(loc / Math.max(0.3, dur - (o.atraso || 0)));
    if (an === 'respira') s *= 1 + 0.03 * Math.sin(t * 3 + k); else if (an === 'flutua') dy = Math.sin(t * 2.6 + k) * 0.025 * H; else if (an === 'pulsa') s *= 1 + 0.09 * Math.sin(t * 8);
    else if (an === 'gira') r += t * 200; else if (an === 'treme') { dx = Math.sin(t * 80) * 5 * U; dy = Math.cos(t * 67) * 5 * U; }
    else if (an === 'cai') { const f = clamp(loc / 0.5); dy = -(1 - f * f) * H * 0.7; if (f >= 1) dy = -Math.abs(Math.sin((loc - 0.5) * 9)) * H * 0.04 * Math.exp(-(loc - 0.5) * 4); s = 1; }
    else if (an === 'sobe') dy = -q * H * 0.5; else if (an === 'voa') dx = (q - 0.5) * W * 1.3; else if (an === 'voa_e') dx = (0.5 - q) * W * 1.3;
    else if (an === 'cresce') s *= 0.5 + 1.1 * facil(q); else if (an === 'encolhe') s *= 1.2 - 0.9 * q; else if (an === 'pula') dy = -Math.abs(Math.sin(t * 7 + k)) * H * 0.06;
    else if (an === 'balanca') r += Math.sin(t * 5 + k) * 14; else if (an === 'dorme') { s *= 1 + 0.035 * Math.sin(t * 1.8); e.querySelectorAll('.zz').forEach((zz, j) => { const f = ((t * 0.55 + j / 3) % 1); zz.style.transform = `translate(${f * 60 * U}px,${-f * 90 * U}px) scale(${0.5 + f})`; zz.style.opacity = 1 - f; }); }
    else if (an === 'persegue') { dx = (q - 0.3) * W * 0.5; dy = -Math.abs(Math.sin(t * 12)) * H * 0.03; r = Math.sin(t * 12) * 6; } else if (an === 'pisca') op = Math.sin(t * 12) > 0 ? 1 : 0.25; else if (an === 'some') op = 1 - q;
    else if (an === 'explode') { s *= 1 + 2.4 * facil(loc / 0.5); op = 1 - clamp(loc / 0.5); } else if (an === 'orbita') { dx = Math.cos(t * 2.2 + k * 2) * W * 0.09; dy = Math.sin(t * 2.2 + k * 2) * H * 0.06; }
    if (o.ate != null) dx += (o.ate - (o.x ?? 50)) / 100 * W * q; if (o.ateY != null) dy += (o.ateY - (o.y ?? 50)) / 100 * H * q;
    const b = e.querySelector('.brilho'); if (b) { b.style.transform = `rotate(${t * 40}deg)`; e.querySelectorAll('.fa').forEach((f, j) => f.style.transform = `scale(${0.4 + Math.abs(Math.sin(t * 3 + j * 1.3))}) rotate(${t * 60}deg)`); }
    e.style.opacity = op;
    e.style.transform = o.texto ? `translate(${+e.dataset.cx + dx}px,${+e.dataset.cy + dy}px) translate(-50%,-50%) rotate(${r || -4}deg) scale(${s})` : `translate(${dx}px,${dy}px) rotate(${r}deg) scale(${s * (o.flip ? -1 : 1)},${s})`;
  });
  // HUD
  refs.hud.forEach(({ e, x }) => {
    const loc = tau - (x.em || 0); if (loc < 0) { e.style.display = 'none'; return; } e.style.display = '';
    if (x.tipo === 'dia') { const sai = clamp((loc - 2.3) / 0.3); e.style.transform = `translateX(${(mola(loc / 0.45) - 1) * 140}%) scale(${1 - 0.6 * sai})`; e.style.opacity = 1 - sai; const ch = $('chip'); if (ch) ch.style.opacity = sai; }
    else if (x.tipo === 'regra' || x.tipo === 'placa') e.style.transform = `scale(${mola(loc / 0.4)}) rotate(${x.tipo === 'placa' ? Math.sin(t * 2) * 1.2 : 0}deg)`;
    else if (x.tipo === 'aviso') e.style.transform = `translateY(${(mola(loc / 0.45) - 1) * 300}%)`;
    else if (x.tipo === 'contador') { const f = facil(loc / Math.min(2.4, Math.max(0.6, dur - (x.em || 0) - 0.5))), v = x.de + (x.ate - x.de) * f; e.querySelector('b').textContent = (x.pre || '') + fmt(v) + (x.suf || ''); e.style.transform = `scale(${mola(loc / 0.3) * (1 + (f < 1 ? 0.04 * Math.sin(t * 30) : 0))})`; }
    else if (x.tipo === 'barra') { const f = facil(loc / Math.min(2.4, Math.max(0.6, dur - 0.5))), v = x.de + (x.ate - x.de) * f; e.querySelector('u').style.cssText = `width:${v}%;background:${v > 60 ? '#5df27a' : v > 30 ? '#ffd84a' : '#ff4d5e'}`; e.querySelector('.v').textContent = Math.round(v) + '%'; e.style.transform = `scale(${mola(loc / 0.3)})`; }
    else if (x.tipo === 'botao') { const f = clamp(loc / Math.max(0.8, dur - (x.em || 0) - 0.4)); e.querySelector('.tecla').style.background = `conic-gradient(#5df27a ${f * 360}deg,rgba(255,255,255,.35) 0)`; e.style.transform = `translate(-50%,-50%) scale(${mola(loc / 0.3)})`; }
    else if (x.tipo === 'onom') { const fim = clamp((loc - 0.9) / 0.2); e.style.transform = `translate(-50%,-50%) rotate(${-8 + Math.sin(t * 40) * 2}deg) scale(${mola(loc / 0.22) * (1 + 0.3 * fim)})`; e.style.opacity = 1 - fim; }
  });
  const rel = $('relogio'); if (rel) { const m = Math.floor(t / 60), s = t % 60; rel.textContent = String(m).padStart(2, '0') + ':' + s.toFixed(2).padStart(5, '0'); }
  // legenda
  const cp = D.caps.find(q => t >= q.a && t < q.b), cap = $('cap');
  if (!cp) { cap.innerHTML = ''; cap.dataset.k = ''; return; }
  if (cap.dataset.k !== String(cp.a)) { cap.dataset.k = cp.a; cap.innerHTML = `<div style="top:${(D.formato === 'longo' ? 77 : 60) + (cp.grito ? -1 : 0)}%;${cp.grito ? `font-size:${92 * U}px` : ''}">${cp.p.map(w => `<span style="color:${w.c || '#fff'}">${w.t}</span>`).join(' ')}</div>`; }
  const d = cap.firstChild, lt = t - cp.a;
  d.style.transform = `scale(${0.72 + 0.28 * mola(lt / 0.16)}) rotate(${cp.grito ? Math.sin(t * 45) * 1.6 : 0}deg)`;
}

if (D.marca && D.formato !== 'capa') { // marca d'água fixa, fora das áreas cobertas pela interface dos aplicativos
  const m = $('marca'), pos = D.marca.pos || (VERT ? 'centro' : 'dir');
  m.innerHTML = D.marca.img ? `<img src="${D.marca.img}">` : D.marca.texto; m.style.opacity = D.marca.op;
  if (VERT) m.style.cssText += `;top:${pos === 'topo' ? (D.fixo ? 24 : 9) : 71}%;left:50%;transform:translateX(-50%)`;
  else m.style.cssText += `;bottom:3.5%;${pos === 'esq' ? 'left' : 'right'}:2.5%`;
}
window.seek = ms => { const t = Math.min(ms / 1000, D.total - 0.001); let i = D.cenas.findIndex(c => t >= c.a && t < c.b); if (i < 0) i = D.cenas.length - 1; if (i !== atual) montar(i); atualizar(t); };
window.pronto = Promise.all([document.fonts.load('40px Titulo'), document.fonts.load('800 40px Legenda'), document.fonts.load('700 40px Ui')]).then(() => seek(0));
