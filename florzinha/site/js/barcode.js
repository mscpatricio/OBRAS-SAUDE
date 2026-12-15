// Gera códigos de barras em SVG (EAN-13, EAN-8 e Code 128), sem bibliotecas.
// Só as barras: o número legível fica em HTML abaixo, para não deformar ao esticar.

const L = ['0001101', '0011001', '0010011', '0111101', '0100011', '0110001', '0101111', '0111011', '0110111', '0001011'];
const R = L.map((p) => p.replace(/./g, (b) => (b === '0' ? '1' : '0')));
const G = R.map((p) => [...p].reverse().join(''));
const PARITY = ['LLLLLL', 'LLGLGG', 'LLGGLG', 'LLGGGL', 'LGLLGG', 'LGGLLG', 'LGGGLL', 'LGLGLG', 'LGLGGL', 'LGGLGL'];

/** Dígito verificador EAN/UPC para os dígitos informados (sem o verificador). */
export function eanCheck(body) {
  const d = [...body].map(Number).reverse();
  const sum = d.reduce((a, n, i) => a + n * (i % 2 === 0 ? 3 : 1), 0);
  return (10 - (sum % 10)) % 10;
}
export const isValidEan = (code) => /^(\d{8}|\d{12,13})$/.test(code) && eanCheck(code.slice(0, -1)) === Number(code.at(-1));

function ean13(code) {
  const first = Number(code[0]);
  let bits = '101';
  for (let i = 1; i <= 6; i++) bits += (PARITY[first][i - 1] === 'L' ? L : G)[Number(code[i])];
  bits += '01010';
  for (let i = 7; i <= 12; i++) bits += R[Number(code[i])];
  return { bits: bits + '101', quiet: 9 };
}
function ean8(code) {
  let bits = '101';
  for (let i = 0; i < 4; i++) bits += L[Number(code[i])];
  bits += '01010';
  for (let i = 4; i < 8; i++) bits += R[Number(code[i])];
  return { bits: bits + '101', quiet: 7 };
}

// Code 128: larguras (barra, espaço, barra, espaço, barra, espaço) de cada símbolo 0–106
const C128 = ('212222 222122 222221 121223 121322 131222 122213 122312 132212 221213 221312 231212 112232 122132 122231 113222 '
  + '123122 123221 223211 221132 221231 213212 223112 312131 311222 321122 321221 312212 322112 322211 212123 212321 232121 '
  + '111323 131123 131321 112313 132113 132311 211313 231113 231311 112133 112331 132131 113123 113321 133121 313121 211331 '
  + '231131 213113 213311 213131 311123 311321 331121 312113 312311 332111 314111 221411 431111 111224 111422 121124 121421 '
  + '141122 141221 112214 112412 122114 122411 142112 142211 241211 221114 413111 241112 134111 111242 121142 121241 114212 '
  + '124112 124211 411212 421112 421211 212141 214121 412121 111143 111341 131141 114113 114311 411113 411311 113141 114131 '
  + '311141 411131 211412 211214 211232 2331112').split(' ');
const widthsToBits = (w) => [...w].map((n, i) => (i % 2 === 0 ? '1' : '0').repeat(Number(n))).join('');

function code128(text) {
  const vals = [...text].map((ch) => ch.charCodeAt(0) - 32);
  if (vals.some((v) => v < 0 || v > 94)) throw new Error('Caractere não suportado no código de barras.');
  const START_B = 104;
  const check = (START_B + vals.reduce((a, v, i) => a + v * (i + 1), 0)) % 103;
  const bits = [START_B, ...vals, check, 106].map((v) => widthsToBits(C128[v])).join('');
  return { bits, quiet: 10 };
}

/** Escolhe a simbologia: EAN válido vira EAN; o resto, Code 128. UPC-A (12) vira EAN-13 com 0 à frente. */
export function encode(code) {
  const c = String(code || '').trim();
  if (/^\d{12}$/.test(c) && isValidEan(c)) return { ...ean13('0' + c), type: 'ean13', text: c };
  if (/^\d{13}$/.test(c) && isValidEan(c)) return { ...ean13(c), type: 'ean13', text: c };
  if (/^\d{8}$/.test(c) && isValidEan(c)) return { ...ean8(c), type: 'ean8', text: c };
  return { ...code128(c), type: 'code128', text: c };
}

/** SVG com as barras. A largura é proporcional aos módulos; a altura estica livremente. */
export function barcodeSVG(code, { height = 50 } = {}) {
  const { bits, quiet } = encode(code);
  const W = bits.length + quiet * 2;
  let d = '';
  for (let i = 0; i < bits.length;) {
    if (bits[i] === '1') { let j = i; while (bits[j] === '1') j++; d += `M${quiet + i} 0h${j - i}v${height}h-${j - i}z`; i = j; } else i++;
  }
  return `<svg class="bc" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${height}" preserveAspectRatio="none" shape-rendering="crispEdges" aria-hidden="true"><path d="${d}" fill="#000"/></svg>`;
}
