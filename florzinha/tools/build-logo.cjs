// Gera a identidade visual da Florzinha Cosméticos (SVGs com o texto convertido em curvas).
// Mistura o selo original da loja (círculo pink, margarida dourada com miolo verde e o nome em volta)
// com o traço moderno do sistema (pétalas em gota sobrepostas e transparentes, fonte geométrica Outfit).
// Uso: NODE_PATH=<node_modules com opentype.js e @fontsource/outfit> node tools/build-logo.cjs
const fs = require('fs');
const path = require('path');
const opentype = require('opentype.js');

const OUT = path.join(__dirname, '..', 'site', 'img');
const load = (w) => {
  const b = fs.readFileSync(require.resolve(`@fontsource/outfit/files/outfit-latin-${w}-normal.woff`));
  return opentype.parse(b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength));
};
const F600 = load(600);
const F700 = load(700);

const C = {
  pink: '#DE2F87', pinkHi: '#F0559C', berry: '#B01F62', plum: '#3A1230',
  goldHi: '#FFE58C', gold: '#F9CD4E', goldDeep: '#E9A92A', leaf: '#6C9C47', leafDeep: '#557F37', blush: '#FFF4F6',
};
let uid = 0;

// ---------------------------------------------------------------- margarida
// Pétala larga de ponta arredondada (como a margarida original), base perto do miolo e ponta em r = 47.
const PETAL = 'M0-10C-6.5-11-10.5-28-10-36C-9.5-43.5-4.5-47 0-47C4.5-47 9.5-43.5 10-36C10.5-28 6.5-11 0-10Z';
function daisy({ x = 0, y = 0, scale = 1, petals = 12, mono = null, center = C.leaf, rot = 0 } = {}) {
  const id = 'd' + (++uid);
  const step = 360 / petals;
  const layer = (fill, opacity, offset, s) => {
    let p = '';
    for (let i = 0; i < petals; i++) p += `<path d="${PETAL}" transform="rotate(${(i * step + offset + rot).toFixed(2)}) scale(${s})" fill="${fill}" fill-opacity="${opacity}"/>`;
    return p;
  };
  const defs = mono ? '' : `<defs>`
    + `<radialGradient id="${id}a" cx="0" cy="0" r="46" gradientUnits="userSpaceOnUse"><stop offset=".25" stop-color="${C.goldDeep}"/><stop offset=".6" stop-color="${C.gold}"/><stop offset="1" stop-color="${C.goldHi}"/></radialGradient>`
    + `<radialGradient id="${id}c" cx="-4" cy="-5" r="16" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#86B35C"/><stop offset="1" stop-color="${C.leafDeep}"/></radialGradient>`
    + `</defs>`;
  const front = mono ? layer(mono, 0.9, 0, 1) : layer(`url(#${id}a)`, 0.97, 0, 1);
  const mid = center === 'none' ? '' : `<circle r="13.5" fill="${mono ? center : `url(#${id}c)`}"/>`;
  return `<g transform="translate(${x} ${y}) scale(${scale})">${defs}<g${mono ? '' : ' style="isolation:isolate"'}>${front}</g>${mid}</g>`;
}

// florzinha de 5 pétalas (o símbolo moderno anterior), usada como enfeite
const PETAL5 = 'M0 2C-15-9-17.5-33 0-44C17.5-33 15-9 0 2Z';
function flower5({ x = 0, y = 0, scale = 1, fill = C.gold, center = null }) {
  let p = '';
  for (let i = 0; i < 5; i++) p += `<path d="${PETAL5}" transform="rotate(${i * 72})" fill="${fill}" fill-opacity=".92"/>`;
  return `<g transform="translate(${x} ${y}) scale(${scale})">${p}${center ? `<circle r="7.5" fill="${center}"/>` : ''}</g>`;
}

// ---------------------------------------------------------------- texto em curvas
function glyphs(font, text, size, tracking) {
  const k = size / font.unitsPerEm;
  const out = []; let x = 0;
  for (const ch of text) {
    const g = font.charToGlyph(ch); const adv = g.advanceWidth * k;
    out.push({ ch, g, adv, x }); x += adv + tracking;
  }
  return { list: out, width: x - tracking, k };
}
function line(font, text, size, tracking, fill) {
  const gs = glyphs(font, text, size, tracking);
  return { svg: `<path d="${gs.list.map((o) => o.g.getPath(o.x, 0, size).toPathData(2)).join('')}" fill="${fill}"/>`, width: gs.width };
}
// texto em arco: em cima lê no sentido horário (base para dentro); embaixo lê da esquerda para a direita (base para fora)
function arc(font, text, size, tracking, radius, where, fill) {
  const gs = glyphs(font, text, size, tracking);
  let d = '';
  for (const o of gs.list) {
    const s = o.x + o.adv / 2 - gs.width / 2;   // distância do meio do texto
    const a = (s / radius) * 180 / Math.PI;
    const p = o.g.getPath(-o.adv / 2, 0, size);
    const t = where === 'top' ? `rotate(${a.toFixed(3)}) translate(0 ${-radius})` : `rotate(${(-a).toFixed(3)}) translate(0 ${radius})`;
    d += `<path d="${p.toPathData(2)}" transform="${t}"/>`;
  }
  return `<g fill="${fill}">${d}</g>`;
}

// wordmark "florzinha": o pingo do i vira uma margarida
function wordmark(size, fill, dotFill) {
  const k = size / F600.unitsPerEm;
  const xh = (F600.tables.os2.sxHeight || 500) * k;
  const tracking = -0.01 * size;
  let x = 0; let d = ''; let dot = null;
  for (const ch of 'florzinha') {
    const g = F600.charToGlyph(ch); const pth = g.getPath(x, 0, size); const adv = g.advanceWidth * k;
    if (ch === 'i') {
      const subs = []; let cur = [];
      for (const c of pth.commands) { if (c.type === 'M' && cur.length) { subs.push(cur); cur = []; } cur.push(c); }
      if (cur.length) subs.push(cur);
      pth.commands = subs.filter((sub) => Math.max(...sub.filter((c) => c.y !== undefined).map((c) => c.y)) > -xh - 1).flat();
      dot = { cx: x + adv / 2, cy: -xh - size * 0.21 };
    }
    d += pth.toPathData(2); x += adv + tracking;
  }
  const w = x - tracking;
  const mini = daisy({ x: dot.cx, y: dot.cy, scale: size * 0.0042, mono: dotFill, center: C.gold });
  return { svg: `<path d="${d}" fill="${fill}"/>${mini}`, width: w, xh };
}

// ---------------------------------------------------------------- selos
const pinkDefs = (id) => `<defs><linearGradient id="${id}" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="${C.pinkHi}"/><stop offset=".55" stop-color="${C.pink}"/><stop offset="1" stop-color="${C.berry}"/></linearGradient></defs>`;

// emblema completo (como o selo original): círculo, margarida, FLORZINHA em cima, COSMÉTICOS embaixo
function emblem(R = 100) {
  const id = 'e' + (++uid);
  const top = arc(F700, 'FLORZINHA', R * 0.205, R * 0.07, R * 0.7, 'top', C.goldHi);
  const bottom = arc(F700, 'COSMÉTICOS', R * 0.14, R * 0.045, R * 0.81, 'bottom', C.goldHi);
  return pinkDefs(id)
    + `<circle r="${R}" fill="url(#${id})"/>`
    + `<circle r="${R * 0.93}" fill="none" stroke="${C.goldHi}" stroke-opacity=".55" stroke-width="${R * 0.012}"/>`
    + top + bottom
    + flower5({ x: -R * 0.735, y: R * 0.2, scale: R * 0.0016, fill: C.goldHi })
    + flower5({ x: R * 0.735, y: R * 0.2, scale: R * 0.0016, fill: C.goldHi })
    + daisy({ y: R * 0.03, scale: R * 0.0108 });
}
// selo simples (sem texto), para tamanhos pequenos
function seal(R = 50) {
  const id = 's' + (++uid);
  return pinkDefs(id) + `<circle r="${R}" fill="url(#${id})"/>`
    + `<circle r="${R * 0.9}" fill="none" stroke="${C.goldHi}" stroke-opacity=".5" stroke-width="${R * 0.02}"/>`
    + daisy({ scale: R * 0.0166 });
}

const svg = (w, h, body) => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${w} ${h}" width="${w}" height="${h}" role="img" aria-label="Florzinha Cosméticos">${body}</svg>\n`;
const write = (name, s) => { fs.writeFileSync(path.join(OUT, name), s); console.log('ok', name); };

// 1. Emblema (logo principal, quadrado) e selo simples
write('logo-vertical.svg', svg(240, 240, `<g transform="translate(120 120)">${emblem(118)}</g>`));
write('emblema.svg', svg(240, 240, `<g transform="translate(120 120)">${emblem(118)}</g>`));
write('selo.svg', svg(100, 100, `<g transform="translate(50 50)">${seal(49)}</g>`));
// 2. Margarida solta (enfeite da vitrine)
write('marca.svg', svg(100, 100, daisy({ x: 50, y: 50, scale: 1.06 })));
write('marca-branca.svg', svg(100, 100, daisy({ x: 50, y: 50, scale: 1.06, mono: '#FFFFFF', center: C.gold })));

// 3. Logo horizontal: selo + "florzinha" + COSMÉTICOS
function horizontal(name, textFill, tagFill, dotFill) {
  const size = 60; const wm = wordmark(size, textFill, dotFill);
  const tag = line(F700, 'COSMÉTICOS', 16, 5.6, tagFill);
  const R = 44; const pad = 6; const gap = 16;
  const tx = pad + R * 2 + gap;
  const textW = Math.max(wm.width, tag.width);
  const W = Math.ceil(tx + textW + pad); const H = 100;
  const base = 54;
  const body = `<g transform="translate(${pad + R} 50)">${seal(R)}</g>`
    + `<g transform="translate(${tx} ${base})">${wm.svg}</g>`
    + `<g transform="translate(${(tx + 2).toFixed(2)} ${base + 27})">${tag.svg}</g>`;
  write(name + '.svg', svg(W, H, body));
}
horizontal('logo', C.plum, C.pink, C.pink);
horizontal('logo-branca', '#FFFFFF', C.goldHi, '#FFFFFF');

// 4. Ícone do app (quadrado, sem transparência: o iOS arredonda sozinho) e favicon
const sq = (id) => `<defs><linearGradient id="${id}" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="${C.pinkHi}"/><stop offset=".55" stop-color="${C.pink}"/><stop offset="1" stop-color="${C.berry}"/></linearGradient></defs>`;
write('icone.svg', svg(512, 512, sq('bg') + `<rect width="512" height="512" fill="url(#bg)"/>`
  + `<circle cx="256" cy="256" r="214" fill="none" stroke="${C.goldHi}" stroke-opacity=".45" stroke-width="6"/>`
  + daisy({ x: 256, y: 256, scale: 4.05 })));
write('favicon.svg', svg(64, 64, sq('bg') + `<rect width="64" height="64" rx="15" fill="url(#bg)"/>` + daisy({ x: 32, y: 32, scale: 0.6 })));
