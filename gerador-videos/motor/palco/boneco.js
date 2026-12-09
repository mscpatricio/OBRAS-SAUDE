// Personagens ("bonecos") paramétricos em SVG — desenho original do gerador.
// viewBox 0..200 x 0..300, pés em y=290. Tudo que anima tem classe própria e é movido por palco.js.
const CONTORNO = '#2a1a3e';
const PELES = { clara: '#ffd9b8', media: '#eab98f', morena: '#c98d5e', escura: '#8a5a3a', cinza: '#cfd6e4', verde: '#9be37a' };
const CABELOS = { castanho: '#7a4a25', preto: '#2b2230', loiro: '#f2c14e', ruivo: '#d9622b', grisalho: '#c9cbd6', branco: '#f4f4f8', azul: '#3b82f6', rosa: '#ff6fb1', roxo: '#8b5cf6' };
const POSES = { // ângulos dos braços [esq, dir] em graus (0 = para baixo)
  parado: [8, -8], cima: [158, -158], aponta: [10, -98], aponta_e: [98, -10], acena: [8, -150], pensa: [10, -138],
  corre: [0, 0], anda: [0, 0], deitado: [20, -20], comemora: [150, -150], medo: [120, -120], cruza: [38, -38],
  segura: [165, -165], cai: [140, -110], empurra: [80, -80], treme: [14, -14], senta: [12, -12],
};
function escurece(hex, f) {
  const n = parseInt(hex.slice(1), 16), r = n >> 16, g = (n >> 8) & 255, b = n & 255;
  const c = v => Math.max(0, Math.min(255, Math.round(v * f)));
  return '#' + [c(r), c(g), c(b)].map(v => v.toString(16).padStart(2, '0')).join('');
}
function emojiSrc(e) {
  let cps = [...e].map(c => c.codePointAt(0).toString(16));
  if (!cps.includes('200d')) cps = cps.filter(c => c !== 'fe0f');
  return (window.EMOJI_DIR || 'node_modules/@twemoji/svg') + '/' + cps.join('-') + '.svg';
}
function olhos(expr, olha) {
  const dx = olha === 'esq' ? -5 : olha === 'dir' ? 5 : 0, S = `stroke="${CONTORNO}" stroke-width="4" stroke-linecap="round" fill="none"`;
  const olho = (cx, ry, pr, dy = 0) => `<ellipse cx="${cx}" cy="72" rx="13" ry="${ry}" fill="#fff" stroke="${CONTORNO}" stroke-width="3.5"/><circle cx="${cx + dx}" cy="${73 + dy}" r="${pr}" fill="${CONTORNO}"/><circle cx="${cx + dx + 2.5}" cy="${70 + dy}" r="${pr * 0.32}" fill="#fff"/>`;
  const par = (ry, pr, dy) => olho(78, ry, pr, dy) + olho(122, ry, pr, dy);
  const fech = `<path d="M65 73 Q78 82 91 73" ${S}/><path d="M109 73 Q122 82 135 73" ${S}/>`;
  const sorr = `<path d="M65 76 Q78 62 91 76" ${S}/><path d="M109 76 Q122 62 135 76" ${S}/>`;
  const palp = (h) => `<rect x="62" y="54" width="32" height="${h}" class="palp"/><rect x="106" y="54" width="32" height="${h}" class="palp"/><path d="M64 ${54 + h} h28 M108 ${54 + h} h28" ${S}/>`;
  let ab, pisca = true;
  switch (expr) {
    case 'riso': case 'dorme': ab = expr === 'riso' ? sorr : fech; pisca = false; break;
    case 'choque': ab = par(18, 4.5); break;
    case 'medo': ab = par(17, 5, 1); break;
    case 'sono': ab = par(14, 6, 3) + palp(16); break;
    case 'esperto': ab = par(14, 6) + palp(11); break;
    case 'dor': ab = `<path d="M67 64 L89 73 L67 82 M133 64 L111 73 L133 82" ${S}/>`; pisca = false; break;
    case 'pensa': ab = olho(78, 14, 6, -5) + olho(122, 14, 6, -5); break;
    default: ab = par(15, 6.5);
  }
  return `<g class="olhosA">${ab}</g>` + (pisca ? `<g class="olhosF" style="display:none">${fech}</g>` : '');
}
function sobrancelhas(expr) {
  const S = `stroke="${CONTORNO}" stroke-width="5" stroke-linecap="round"`;
  const l = (a, b, c, d, e, f, g, h) => `<path d="M${a} ${b} L${c} ${d} M${e} ${f} L${g} ${h}" ${S}/>`;
  switch (expr) {
    case 'choque': return l(66, 42, 90, 40, 110, 40, 134, 42);
    case 'medo': case 'triste': return l(66, 50, 90, 42, 110, 42, 134, 50);
    case 'raiva': return l(66, 42, 92, 52, 108, 52, 134, 42);
    case 'esperto': return l(66, 50, 90, 50, 110, 42, 134, 38);
    case 'sono': case 'dorme': return l(66, 49, 90, 50, 110, 50, 134, 49);
    case 'dor': return l(66, 48, 90, 54, 110, 54, 134, 48);
    default: return l(66, 47, 90, 45, 110, 45, 134, 47);
  }
}
function boca(expr) {
  const S = `stroke="${CONTORNO}" stroke-width="4.5" stroke-linecap="round" stroke-linejoin="round"`;
  const aberta = `<path d="M82 98 Q100 128 118 98 Z" fill="#7a1f2b" ${S}/><path d="M91 112 Q100 106 109 112 Q100 120 91 112Z" fill="#ff7a8a"/>`;
  switch (expr) {
    case 'feliz': case 'riso': return aberta;
    case 'choque': return `<ellipse cx="100" cy="106" rx="10" ry="13" fill="#7a1f2b" ${S}/>`;
    case 'medo': return `<path d="M82 108 q6 -8 12 0 t12 0 t12 0" fill="none" ${S}/>`;
    case 'raiva': return `<rect x="84" y="98" width="32" height="14" rx="5" fill="#fff" ${S}/><path d="M92 98 v14 M100 98 v14 M108 98 v14" stroke="${CONTORNO}" stroke-width="2.5"/>`;
    case 'triste': return `<path d="M86 111 Q100 98 114 111" fill="none" ${S}/>`;
    case 'dor': return `<ellipse cx="100" cy="106" rx="13" ry="9" fill="#7a1f2b" ${S}/>`;
    case 'esperto': return `<path d="M87 104 Q103 111 115 98" fill="none" ${S}/>`;
    case 'sono': return `<ellipse cx="100" cy="106" rx="6" ry="4.5" fill="#7a1f2b" ${S}/>`;
    case 'dorme': return `<path d="M92 105 h16" fill="none" ${S}/>`;
    case 'pensa': return `<path d="M90 106 h18" fill="none" ${S}/>`;
    default: return `<path d="M86 100 Q100 114 114 100" fill="none" ${S}/>`;
  }
}
function cabelo(tipo, cor) {
  const S = `fill="${cor}" stroke="${CONTORNO}" stroke-width="4.5" stroke-linejoin="round"`;
  const topo = `<path d="M36 62 Q30 4 100 4 Q170 4 164 62 Q150 30 118 34 Q104 44 84 34 Q52 30 36 62 Z" ${S}/>`;
  let atras = '', frente = topo;
  switch (tipo) {
    case 'careca': frente = ''; break;
    case 'calvo': frente = `<ellipse cx="36" cy="74" rx="11" ry="18" ${S}/><ellipse cx="164" cy="74" rx="11" ry="18" ${S}/>`; break;
    case 'longo': atras = `<rect x="28" y="30" width="144" height="130" rx="34" ${S}/>`; break;
    case 'coque': atras = `<circle cx="100" cy="2" r="22" ${S}/>`; break;
    case 'rabo': atras = `<ellipse cx="172" cy="78" rx="16" ry="40" ${S} transform="rotate(-14 172 78)"/>`; break;
    case 'cacheado': frente = [[44, 44], [64, 22], [90, 12], [116, 12], [140, 24], [158, 46], [36, 66], [164, 68]].map(([x, y]) => `<circle cx="${x}" cy="${y}" r="20" ${S}/>`).join('') + `<path d="M46 50 Q100 0 154 50 Q100 30 46 50Z" fill="${cor}"/>`; break;
    case 'espetado': frente = `<path d="M34 64 L30 28 L52 40 L56 4 L80 28 L100 -6 L120 28 L146 4 L148 40 L170 28 L166 64 Q150 34 100 36 Q50 34 34 64 Z" ${S}/>`; break;
    case 'topete': frente = topo + `<path d="M70 20 Q96 -22 140 6 Q118 8 112 30 Z" ${S}/>`; break;
  }
  return { atras, frente };
}
// def: {pele, cabelo:'cor/tipo', roupa:'#hex', calca, simbolo:'⚡', extra:'oculos,bigode', chapeu:'👑', voz}
function boneco(def, a) {
  const pele = PELES[def.pele] || def.pele || PELES.clara;
  const [cc, ct] = (def.cabelo || 'castanho/curto').split('/');
  const corCab = CABELOS[cc] || cc, cab = cabelo(ct || 'curto', corCab);
  const roupa = def.roupa || '#e8452c', calca = def.calca || escurece(roupa, 0.55), ex = (def.extra || '').split(',');
  const jaleco = ex.includes('jaleco'), manga = jaleco ? '#fff' : roupa;
  const S = `stroke="${CONTORNO}" stroke-width="5" stroke-linejoin="round"`;
  const braco = (cls, x) => `<g class="${cls}" data-px="${x}" data-py="142"><g transform="translate(${x} 142)"><rect x="-14" y="-10" width="28" height="80" rx="14" fill="${manga}" ${S}/><circle cx="0" cy="72" r="15" fill="${pele}" ${S}/><path d="M-6 -2 v46" stroke="#fff" stroke-opacity=".35" stroke-width="5" stroke-linecap="round"/></g></g>`;
  const perna = (cls, x) => `<g class="${cls}" data-px="${x + 17}" data-py="212"><rect x="${x}" y="204" width="34" height="74" rx="10" fill="${calca}" ${S}/><rect x="${x - 4}" y="268" width="44" height="22" rx="10" fill="#fff" ${S}/></g>`;
  let rosto = '';
  if (ex.includes('faixa')) rosto += `<rect x="38" y="34" width="124" height="15" rx="4" fill="#ff4d5e" ${S}/><path d="M42 41.5 h116" stroke="#fff" stroke-width="3"/>`;
  rosto += `<ellipse cx="62" cy="94" rx="10" ry="6" fill="#ff8fa3" opacity=".55"/><ellipse cx="138" cy="94" rx="10" ry="6" fill="#ff8fa3" opacity=".55"/>`;
  rosto += sobrancelhas(a.expr) + olhos(a.expr, a.olha);
  if (ex.includes('barba')) rosto += `<path d="M40 88 Q42 134 100 134 Q158 134 160 88 Q150 104 124 100 Q100 92 76 100 Q50 104 40 88Z" fill="${corCab}" ${S}/>`;
  rosto += `<g class="bocaA">${boca(a.expr)}</g><g class="bocaF" style="display:none"><ellipse cx="100" cy="106" rx="11" ry="10" fill="#7a1f2b" stroke="${CONTORNO}" stroke-width="4.5"/></g>`;
  if (ex.includes('bigode')) rosto += `<path d="M76 96 Q88 86 100 94 Q112 86 124 96 Q112 102 100 97 Q88 102 76 96Z" fill="${corCab}" stroke="${CONTORNO}" stroke-width="3.5"/>`;
  if (ex.includes('oculos')) rosto += `<rect x="60" y="56" width="36" height="32" rx="12" fill="#bfe8ff" fill-opacity=".35" stroke="${CONTORNO}" stroke-width="4.5"/><rect x="104" y="56" width="36" height="32" rx="12" fill="#bfe8ff" fill-opacity=".35" stroke="${CONTORNO}" stroke-width="4.5"/><path d="M96 70 h8" stroke="${CONTORNO}" stroke-width="4.5"/>`;
  if (a.expr === 'medo' || a.expr === 'dor') rosto += `<path d="M150 40 q9 14 0 20 q-9 -6 0 -20Z" fill="#7fd4ff" stroke="${CONTORNO}" stroke-width="3"/>`;
  if (a.expr === 'triste') rosto += `<path d="M68 90 q7 12 0 17 q-7 -5 0 -17Z" fill="#7fd4ff" stroke="${CONTORNO}" stroke-width="3"/>`;
  let torso = `<rect x="56" y="124" width="88" height="96" rx="20" fill="${jaleco ? '#fff' : roupa}" ${S}/>`;
  if (jaleco) torso += `<path d="M84 126 L100 160 L116 126Z" fill="${roupa}" ${S}/><path d="M100 160 v58" stroke="${CONTORNO}" stroke-width="3.5"/>`;
  if (ex.includes('gravata')) torso += `<path d="M93 126 h14 l-3 14 l8 44 l-12 14 l-12 -14 l8 -44Z" fill="#c1272d" ${S}/>`;
  torso += `<path d="M68 140 v52" stroke="#fff" stroke-opacity=".35" stroke-width="6" stroke-linecap="round"/>`;
  if (def.simbolo) torso += `<image href="${emojiSrc(def.simbolo)}" x="${jaleco ? 112 : 78}" y="${jaleco ? 170 : 148}" width="${jaleco ? 24 : 44}" height="${jaleco ? 24 : 44}"/>`;
  const chapeu = (a.chapeu || def.chapeu) ? `<image href="${emojiSrc(a.chapeu || def.chapeu)}" x="52" y="-58" width="96" height="96"/>` : '';
  const seg = a.segura ? `<image class="seg" href="${emojiSrc(a.segura)}" x="30" y="-150" width="140" height="140"/>` : '';
  return `<svg class="boneco" viewBox="0 0 200 300" overflow="visible">
<ellipse class="sombra" cx="100" cy="291" rx="72" ry="11" fill="#000" opacity=".22"/>
<g class="corpo">${cab.atras}${perna('pernaE', 62)}${perna('pernaD', 104)}${braco('bracoE', 56)}${torso}${braco('bracoD', 144)}
<g class="cabeca"><rect x="38" y="12" width="124" height="120" rx="42" fill="${pele}" ${S}/><path d="M52 40 q4 -14 18 -18" stroke="#fff" stroke-opacity=".5" stroke-width="6" stroke-linecap="round" fill="none"/>${rosto.replace(/class="palp"/g, `fill="${pele}"`)}${cab.frente}${chapeu}</g>${seg}</g></svg>`;
}
