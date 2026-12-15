// Gera a identidade visual da Florzinha (SVGs com o texto convertido em curvas).
// Uso: NODE_PATH=<node_modules com opentype.js e @fontsource/outfit> node tools/build-logo.cjs
const fs = require('fs');
const path = require('path');
const opentype = require('opentype.js');

const OUT = path.join(__dirname, '..', 'site', 'img');
const fontFile = require.resolve('@fontsource/outfit/files/outfit-latin-600-normal.woff');
const buf = (f) => { const b = fs.readFileSync(f); return b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength); };
const font = opentype.parse(buf(fontFile));

const C = { rose: '#E8437F', berry: '#B4235A', coral: '#FF8E72', plum: '#3A1230', gold: '#FFC857', blush: '#FFF4F6' };

// Pétala: gota arredondada apontando para cima, com a base no centro (0,0).
const PETAL = 'M0 2C-15-9-17.5-33 0-44C17.5-33 15-9 0 2Z';
function flower({ id = 'f', petals = 5, mono = null, center = C.gold, scale = 1, x = 0, y = 0, rot = 0 }) {
  const step = 360 / petals;
  let p = '';
  for (let i = 0; i < petals; i++) {
    const fill = mono || `url(#${id}g)`;
    p += `<path d="${PETAL}" transform="rotate(${(i * step + rot).toFixed(2)})" fill="${fill}" fill-opacity="${mono ? 0.92 : 0.9}"/>`;
  }
  const defs = mono ? '' : `<defs><linearGradient id="${id}g" x1="0" y1="-44" x2="0" y2="2" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="${C.coral}"/><stop offset=".55" stop-color="${C.rose}"/><stop offset="1" stop-color="${C.berry}"/></linearGradient></defs>`;
  const blend = mono ? '' : ' style="mix-blend-mode:multiply"';
  return `<g transform="translate(${x} ${y}) scale(${scale})">${defs}<g${blend}>${p}</g><circle r="7.5" fill="${center}"/></g>`;
}

// Wordmark "florzinha" em curvas; o pingo do i vira uma florzinha.
function wordmark(size, fill) {
  const text = 'florzinha';
  let x = 0; let d = ''; let dot = null;
  const tracking = -0.01 * size;
  const k = size / font.unitsPerEm;
  const xh = (font.tables.os2.sxHeight || 500) * k;
  for (const ch of text) {
    const g = font.charToGlyph(ch);
    const pth = g.getPath(x, 0, size);
    if (ch === 'i') {
      // separa os contornos do "i" e descarta o pingo (o contorno acima da altura-x)
      const subs = []; let cur = [];
      for (const c of pth.commands) { if (c.type === 'M' && cur.length) { subs.push(cur); cur = []; } cur.push(c); }
      if (cur.length) subs.push(cur);
      const keep = subs.filter((sub) => Math.max(...sub.filter((c) => c.y !== undefined).map((c) => c.y)) > -xh - 1);
      pth.commands = keep.flat();
    }
    d += pth.toPathData(2);
    const adv = g.advanceWidth * k;
    if (ch === 'i') dot = { cx: x + adv / 2, cy: -xh - size * 0.2 };
    x += adv + tracking;
  }
  return { svg: `<path d="${d}" fill="${fill}"/>`, width: x - tracking, dot, xh };
}

const svg = (w, h, body, extra = '') => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${w} ${h}" width="${w}" height="${h}" role="img" aria-label="Florzinha"${extra}>${body}</svg>\n`;
const write = (name, s) => { fs.writeFileSync(path.join(OUT, name), s); console.log('ok', name); };

// 1. Símbolo
write('marca.svg', svg(100, 100, flower({ id: 'm', x: 50, y: 50, scale: 1.02 })));
write('marca-branca.svg', svg(100, 100, flower({ id: 'mb', x: 50, y: 50, scale: 1.02, mono: '#FFFFFF', center: C.gold })));

// 2. Logo horizontal
function horizontal(name, textFill, mono) {
  const size = 64; const wm = wordmark(size, textFill);
  const markS = 0.95; const markW = 92 * markS; const gap = 14; const pad = 10;
  const W = pad + markW + gap + wm.width + pad; const H = 100;
  const baseY = 50 + wm.xh / 2 + 2;
  const tx = pad + markW + gap;
  const mini = flower({ id: name + 'i', x: tx + wm.dot.cx, y: baseY + wm.dot.cy, scale: 0.27, mono: mono || C.rose, center: mono ? 'none' : C.gold, rot: 0 });
  const body = flower({ id: name, x: pad + markW / 2, y: 50, scale: markS, mono, center: mono ? 'none' : C.gold })
    + `<g transform="translate(${tx.toFixed(2)} ${baseY.toFixed(2)})">${wm.svg}</g>` + mini;
  write(name + '.svg', svg(Math.ceil(W), H, body));
}
horizontal('logo', C.plum, null);
horizontal('logo-branca', '#FFFFFF', '#FFFFFF');

// 3. Logo empilhada (com assinatura)
(function stacked() {
  const size = 58; const wm = wordmark(size, C.plum);
  const W = Math.ceil(wm.width + 48); const H = 190;
  const tx = (W - wm.width) / 2; const baseY = 148;
  const tag = 'MAQUIAGEM & BELEZA';
  let tx2 = 0; let td = ''; const ts = 11.5; const ttrack = 3.4;
  for (const ch of tag) { const g = font.charToGlyph(ch); td += g.getPath(tx2, 0, ts).toPathData(2); tx2 += g.advanceWidth * (ts / font.unitsPerEm) + ttrack; }
  tx2 -= ttrack;
  const body = flower({ id: 's', x: W / 2, y: 52, scale: 1 })
    + `<g transform="translate(${tx.toFixed(2)} ${baseY})">${wm.svg}</g>`
    + flower({ id: 'si', x: tx + wm.dot.cx, y: baseY + wm.dot.cy, scale: 0.25, mono: C.rose })
    + `<g transform="translate(${((W - tx2) / 2).toFixed(2)} 176)"><path d="${td}" fill="${C.berry}"/></g>`;
  write('logo-vertical.svg', svg(W, H, body));
})();

// 4. Ícone do app (quadrado, sem transparência: o iOS arredonda sozinho)
write('icone.svg', svg(512, 512,
  `<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FF9A7A"/><stop offset=".5" stop-color="${C.rose}"/><stop offset="1" stop-color="${C.berry}"/></linearGradient></defs>`
  + `<rect width="512" height="512" fill="url(#bg)"/>`
  + flower({ id: 'ic', x: 256, y: 256, scale: 3.7, mono: '#FFFFFF', center: C.gold })));
// Favicon: símbolo com cantos arredondados
write('favicon.svg', svg(64, 64,
  `<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FF9A7A"/><stop offset=".5" stop-color="${C.rose}"/><stop offset="1" stop-color="${C.berry}"/></linearGradient></defs>`
  + `<rect width="64" height="64" rx="15" fill="url(#bg)"/>`
  + flower({ id: 'fv', x: 32, y: 32, scale: 0.5, mono: '#FFFFFF', center: C.gold })));
