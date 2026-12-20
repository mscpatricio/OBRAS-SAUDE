/**
 * Validação (Seção 13).
 *
 * V0 — "A IA ouve certo?": concordância por consoante entre o ouvido clínico
 * e a transcrição de especialistas, em amostra cega; taxa de "não sei" e
 * calibração da confiança.
 *
 * V1 — "A avaliação autônoma acerta?": encaminhamento da IA × avaliação
 * presencial independente, com foco em sensibilidade (não deixar passar quem
 * precisa de atendimento).
 *
 * As metas abaixo são PADRÕES PROVISÓRIOS para o relatório: o protocolo
 * aprovado no CEP é quem define as metas de verdade (REVISAR).
 */
import { compararPalavra, FALARES, LIMIAR_CONFIANCA, type Resultado } from "../clinica/fonologia.js";

export const METAS_PADRAO = {
  kappaMinimo: 0.75,
  eceMaximo: 0.05,
  /** Limite inferior do IC 95% da sensibilidade de V1. */
  sensibilidadeMinimaIC: 0.9,
};

/* ------------------------------------------------------------------ */
/* Estatística                                                         */
/* ------------------------------------------------------------------ */

/** Kappa de Cohen (sem pesos) para pares de rótulos. */
export function kappa(pares: Array<[string, string]>): number {
  const n = pares.length;
  if (n === 0) return Number.NaN;
  const cats = [...new Set(pares.flat())];
  const po = pares.filter(([a, b]) => a === b).length / n;
  let pe = 0;
  for (const c of cats) {
    const pa = pares.filter(([a]) => a === c).length / n;
    const pb = pares.filter(([, b]) => b === c).length / n;
    pe += pa * pb;
  }
  return pe === 1 ? 1 : (po - pe) / (1 - pe);
}

/** Intervalo de Wilson (95%) para uma proporção k/n. */
export function wilson(k: number, n: number, z = 1.96): [number, number] {
  if (n === 0) return [Number.NaN, Number.NaN];
  const p = k / n;
  const d = 1 + (z * z) / n;
  const centro = (p + (z * z) / (2 * n)) / d;
  const meia = (z * Math.sqrt((p * (1 - p)) / n + (z * z) / (4 * n * n))) / d;
  return [Math.max(0, centro - meia), Math.min(1, centro + meia)];
}

/** Erro esperado de calibração: média ponderada de |acerto − confiança| por faixa. */
export function ece(itens: Array<{ confianca: number; acerto: boolean }>, faixas = 10): number {
  if (itens.length === 0) return Number.NaN;
  let soma = 0;
  for (let i = 0; i < faixas; i++) {
    const lo = i / faixas;
    const hi = (i + 1) / faixas;
    const f = itens.filter((x) => (i === faixas - 1 ? x.confianca >= lo && x.confianca <= hi : x.confianca >= lo && x.confianca < hi));
    if (!f.length) continue;
    const acc = f.filter((x) => x.acerto).length / f.length;
    const conf = f.reduce((s, x) => s + x.confianca, 0) / f.length;
    soma += (f.length / itens.length) * Math.abs(acc - conf);
  }
  return soma;
}

/* ------------------------------------------------------------------ */
/* V0                                                                  */
/* ------------------------------------------------------------------ */

export interface LinhaV0 {
  id: string;
  /** Palavra-alvo em IPA. */
  alvo: string;
  /** Transcrição do especialista (IPA), cega para a saída da IA. */
  especialista: string;
  /** Transcrição do ouvido clínico (IPA). */
  sistema: string;
  confianca: number;
  falar?: string;
}

/** Categoria clínica por consoante: o que importa para o plano. */
type Categoria = "adequado" | "distorcido" | "omitido" | "substituido";
const categoria = (r: Resultado): Categoria => (r === "correto" || r === "variacao" ? "adequado" : r);

export interface RelatorioV0 {
  palavras: number;
  julgadas: number;
  /** Fração de palavras em que a IA disse "não sei" (confiança abaixo do limiar). */
  taxaNaoSei: number;
  consoantesJulgadas: number;
  /** Concordância bruta de categoria por consoante, nas julgadas. */
  concordancia: number;
  kappa: number;
  /** Mesmo som produzido (não só a mesma categoria), nas julgadas. */
  mesmoSom: number;
  matriz: Record<Categoria, Record<Categoria, number>>;
  /** Calibração: confiança × "a palavra inteira bateu com o especialista", em todas as palavras. */
  ece: number;
  /** Acerto por palavra acima e abaixo do limiar: o limiar só se justifica se abaixo dele a IA erra mais. */
  acertoAcimaDoLimiar: number;
  acertoAbaixoDoLimiar: number;
  /** Erros que mudariam a conduta: IA diz adequado e o especialista não (deixa passar). */
  falsosAdequados: number;
  metas: { kappa: boolean; ece: boolean };
}

export function avaliarV0(linhas: LinhaV0[], metas = METAS_PADRAO): RelatorioV0 {
  const cats: Categoria[] = ["adequado", "distorcido", "omitido", "substituido"];
  const matriz = Object.fromEntries(cats.map((a) => [a, Object.fromEntries(cats.map((b) => [b, 0]))])) as RelatorioV0["matriz"];
  const pares: Array<[string, string]> = [];
  let mesmoSom = 0;
  let falsosAdequados = 0;
  const calib: Array<{ confianca: number; acerto: boolean }> = [];
  const porPalavra: Array<{ acima: boolean; acerto: boolean }> = [];

  for (const l of linhas) {
    const falar = FALARES[l.falar ?? "geral"] ?? FALARES.geral!;
    const esp = compararPalavra({ alvo: l.alvo, produzido: l.especialista, confianca: 1 }, falar);
    const ia = compararPalavra({ alvo: l.alvo, produzido: l.sistema, confianca: l.confianca }, falar);
    const bate = esp.length === ia.length && esp.every((c, i) => categoria(c.resultado) === categoria(ia[i]!.resultado));
    calib.push({ confianca: l.confianca, acerto: bate });
    const acima = l.confianca >= LIMIAR_CONFIANCA;
    porPalavra.push({ acima, acerto: bate });
    if (!acima) continue; // "não sei": a IA não julgou, não entra na concordância
    esp.forEach((c, i) => {
      const d = ia[i];
      if (!d) return;
      const a = categoria(c.resultado);
      const b = categoria(d.resultado);
      pares.push([a, b]);
      matriz[a][b]++;
      if (c.produzido === d.produzido) mesmoSom++;
      if (b === "adequado" && a !== "adequado") falsosAdequados++;
    });
  }
  const julgadas = porPalavra.filter((p) => p.acima).length;
  const taxa = (xs: Array<{ acerto: boolean }>) => (xs.length ? xs.filter((x) => x.acerto).length / xs.length : Number.NaN);
  const k = kappa(pares);
  const e = ece(calib);
  return {
    palavras: linhas.length,
    julgadas,
    taxaNaoSei: linhas.length ? 1 - julgadas / linhas.length : Number.NaN,
    consoantesJulgadas: pares.length,
    concordancia: pares.length ? pares.filter(([a, b]) => a === b).length / pares.length : Number.NaN,
    kappa: k,
    mesmoSom: pares.length ? mesmoSom / pares.length : Number.NaN,
    matriz,
    ece: e,
    acertoAcimaDoLimiar: taxa(porPalavra.filter((p) => p.acima)),
    acertoAbaixoDoLimiar: taxa(porPalavra.filter((p) => !p.acima)),
    falsosAdequados,
    metas: { kappa: k >= metas.kappaMinimo, ece: e <= metas.eceMaximo },
  };
}

/* ------------------------------------------------------------------ */
/* V1                                                                  */
/* ------------------------------------------------------------------ */

export interface LinhaV1 {
  id: string;
  /** A avaliação autônoma encaminhou (algum sinal do semáforo ou hipótese que pede presencial). */
  ia: boolean;
  /** A avaliação presencial independente indicou atendimento. */
  presencial: boolean;
}

export interface RelatorioV1 {
  n: number;
  sensibilidade: number;
  sensibilidadeIC: [number, number];
  especificidade: number;
  especificidadeIC: [number, number];
  vpp: number;
  vpn: number;
  /** Quem precisava e a IA deixou passar: cada caso precisa de revisão. */
  falsosNegativos: string[];
  meta: boolean;
}

export function avaliarV1(linhas: LinhaV1[], metas = METAS_PADRAO): RelatorioV1 {
  const vp = linhas.filter((l) => l.ia && l.presencial).length;
  const fn = linhas.filter((l) => !l.ia && l.presencial);
  const fp = linhas.filter((l) => l.ia && !l.presencial).length;
  const vn = linhas.filter((l) => !l.ia && !l.presencial).length;
  const sensIC = wilson(vp, vp + fn.length);
  return {
    n: linhas.length,
    sensibilidade: vp / (vp + fn.length),
    sensibilidadeIC: sensIC,
    especificidade: vn / (vn + fp),
    especificidadeIC: wilson(vn, vn + fp),
    vpp: vp / (vp + fp),
    vpn: vn / (vn + fn.length),
    falsosNegativos: fn.map((l) => l.id),
    meta: sensIC[0] >= metas.sensibilidadeMinimaIC,
  };
}

/* ------------------------------------------------------------------ */
/* CSV                                                                 */
/* ------------------------------------------------------------------ */

/** CSV simples com cabeçalho; separador vírgula ou ponto e vírgula; aspas duplas. */
export function lerCSV(texto: string): Array<Record<string, string>> {
  const linhas = texto.replace(/^\uFEFF/, "").split(/\r?\n/).filter((l) => l.trim());
  if (!linhas.length) return [];
  const sep = (linhas[0]!.match(/;/g)?.length ?? 0) > (linhas[0]!.match(/,/g)?.length ?? 0) ? ";" : ",";
  const campos = (l: string) => {
    const out: string[] = [];
    let atual = "";
    let aspas = false;
    for (let i = 0; i < l.length; i++) {
      const ch = l[i]!;
      if (ch === '"' && l[i + 1] === '"' && aspas) { atual += '"'; i++; }
      else if (ch === '"') aspas = !aspas;
      else if (ch === sep && !aspas) { out.push(atual); atual = ""; }
      else atual += ch;
    }
    out.push(atual);
    return out.map((x) => x.trim());
  };
  const cab = campos(linhas[0]!).map((c) => c.toLowerCase());
  return linhas.slice(1).map((l) => Object.fromEntries(campos(l).map((v, i) => [cab[i] ?? `col${i}`, v])));
}

const simNao = (v: string | undefined) => /^(1|s|sim|true|yes|y)$/i.test((v ?? "").trim());
const numero = (v: string | undefined) => Number(String(v ?? "").replace(",", "."));

export function linhasV0(csv: string): LinhaV0[] {
  return lerCSV(csv).map((r, i) => {
    const conf = numero(r.confianca);
    if (!r.alvo || r.especialista === undefined || r.sistema === undefined || Number.isNaN(conf)) {
      throw new Error(`linha ${i + 2}: faltam colunas (id, alvo, especialista, sistema, confianca)`);
    }
    return { id: r.id ?? String(i + 1), alvo: r.alvo, especialista: r.especialista, sistema: r.sistema, confianca: conf, falar: r.falar || undefined };
  });
}

export function linhasV1(csv: string): LinhaV1[] {
  return lerCSV(csv).map((r, i) => {
    if (r.ia === undefined || r.presencial === undefined) throw new Error(`linha ${i + 2}: faltam colunas (id, ia, presencial)`);
    return { id: r.id ?? String(i + 1), ia: simNao(r.ia), presencial: simNao(r.presencial) };
  });
}
