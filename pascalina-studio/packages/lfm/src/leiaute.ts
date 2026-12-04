// Calcula onde cada componente aparece no designer. O .lfm ja traz Left/Top/Width/Height
// calculados pelo Lazarus; aqui so se recalcula o que depende de Align e das paginas de abas,
// para o desenho acompanhar as edicoes feitas no proprio designer.

import { descricaoDe } from './catalogo';
import { identDe, inteiroDe, valorDe } from './operacoes';
import type { ObjetoLfm } from './tipos';

export interface Retangulo {
  /** Posicao relativa a area cliente do pai. */
  x: number;
  y: number;
  l: number;
  a: number;
}

/** Altura da faixa de abas de um TPageControl no desenho. */
export const ALTURA_ABAS = 28;
/** Altura da barra de menu desenhada acima da area cliente do formulario. */
export const ALTURA_MENU = 24;

const igual = (a: string, b: string): boolean => a.toLowerCase() === b.toLowerCase();

export function ehVisual(obj: ObjetoLfm): boolean {
  const desc = descricaoDe(obj.classe);
  if (desc) return desc.visual;
  // componente fora do catalogo: e visual se tiver largura gravada
  return valorDe(obj, 'Width') !== undefined;
}

/** Pagina visivel de um TPageControl: a de ActivePage, ou a primeira. */
export function paginaAtiva(pageControl: ObjetoLfm): ObjetoLfm | null {
  const paginas = pageControl.filhos.filter((f) => igual(f.classe, 'TTabSheet'));
  const ativa = identDe(pageControl, 'ActivePage');
  return paginas.find((p) => igual(p.nome, ativa)) ?? paginas[0] ?? null;
}

/** Retangulos dos filhos visuais de um componente cuja area cliente mede largura x altura. */
export function leiauteDosFilhos(pai: ObjetoLfm, largura: number, altura: number): Map<ObjetoLfm, Retangulo> {
  const mapa = new Map<ObjetoLfm, Retangulo>();
  if (igual(pai.classe, 'TPageControl')) {
    const ativa = paginaAtiva(pai);
    if (ativa) mapa.set(ativa, { x: 0, y: ALTURA_ABAS, l: largura, a: Math.max(0, altura - ALTURA_ABAS) });
    return mapa;
  }

  // area que sobra para os alinhados, consumida na ordem da LCL: topo, base, esquerda, direita, cliente
  let x0 = 0;
  let y0 = 0;
  let x1 = largura;
  let y1 = altura;
  const visuais = pai.filhos.filter(ehVisual);
  const com = (alinhamento: string): ObjetoLfm[] => visuais.filter((f) => igual(identDe(f, 'Align', 'alNone'), alinhamento));

  for (const f of com('alTop')) {
    const a = inteiroDe(f, 'Height');
    mapa.set(f, { x: x0, y: y0, l: x1 - x0, a });
    y0 += a;
  }
  for (const f of com('alBottom')) {
    const a = inteiroDe(f, 'Height');
    y1 -= a;
    mapa.set(f, { x: x0, y: y1, l: x1 - x0, a });
  }
  for (const f of com('alLeft')) {
    const l = inteiroDe(f, 'Width');
    mapa.set(f, { x: x0, y: y0, l, a: y1 - y0 });
    x0 += l;
  }
  for (const f of com('alRight')) {
    const l = inteiroDe(f, 'Width');
    x1 -= l;
    mapa.set(f, { x: x1, y: y0, l, a: y1 - y0 });
  }
  for (const f of com('alClient')) mapa.set(f, { x: x0, y: y0, l: Math.max(0, x1 - x0), a: Math.max(0, y1 - y0) });

  for (const f of visuais) {
    if (mapa.has(f)) continue;
    mapa.set(f, { x: inteiroDe(f, 'Left'), y: inteiroDe(f, 'Top'), l: inteiroDe(f, 'Width'), a: inteiroDe(f, 'Height') });
  }
  return mapa;
}
