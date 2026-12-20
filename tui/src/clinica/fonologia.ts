/**
 * Sons da fala: segmentos do português brasileiro, alinhamento alvo × produção,
 * PCC / PCC-R, inventário fonético e processos fonológicos.
 *
 * Notação: IPA. Uma produção distorcida é marcada com "*" no fim do segmento
 * (ex.: "s*" = /s/ com distorção, conta como certo no PCC-R e errado no PCC).
 *
 * As idades abaixo são aproximações da literatura brasileira (ex.: Lamprecht
 * et al., 2004; Wertzner, 2004) e estão marcadas para revisão por especialistas
 * (ver versao.ts). Nenhum estímulo ou tabela normativa de teste comercial foi
 * copiado (Seção 8).
 */
import { REGRAS } from "./versao.js";

export type Ponto = "bilabial" | "labiodental" | "alveolar" | "palatal" | "velar" | "posterior";
export type Modo = "plosiva" | "fricativa" | "africada" | "nasal" | "lateral" | "tepe";

export interface Traco {
  ponto: Ponto;
  modo: Modo;
  sonora: boolean;
}

export const CONSOANTES: Record<string, Traco> = {
  p: { ponto: "bilabial", modo: "plosiva", sonora: false },
  b: { ponto: "bilabial", modo: "plosiva", sonora: true },
  t: { ponto: "alveolar", modo: "plosiva", sonora: false },
  d: { ponto: "alveolar", modo: "plosiva", sonora: true },
  k: { ponto: "velar", modo: "plosiva", sonora: false },
  g: { ponto: "velar", modo: "plosiva", sonora: true },
  f: { ponto: "labiodental", modo: "fricativa", sonora: false },
  v: { ponto: "labiodental", modo: "fricativa", sonora: true },
  s: { ponto: "alveolar", modo: "fricativa", sonora: false },
  z: { ponto: "alveolar", modo: "fricativa", sonora: true },
  ʃ: { ponto: "palatal", modo: "fricativa", sonora: false },
  ʒ: { ponto: "palatal", modo: "fricativa", sonora: true },
  tʃ: { ponto: "palatal", modo: "africada", sonora: false },
  dʒ: { ponto: "palatal", modo: "africada", sonora: true },
  m: { ponto: "bilabial", modo: "nasal", sonora: true },
  n: { ponto: "alveolar", modo: "nasal", sonora: true },
  ɲ: { ponto: "palatal", modo: "nasal", sonora: true },
  l: { ponto: "alveolar", modo: "lateral", sonora: true },
  ʎ: { ponto: "palatal", modo: "lateral", sonora: true },
  ɾ: { ponto: "alveolar", modo: "tepe", sonora: true },
  // "R forte": todas as realizações regionais caem na mesma classe.
  ʁ: { ponto: "posterior", modo: "fricativa", sonora: true },
  x: { ponto: "posterior", modo: "fricativa", sonora: false },
  h: { ponto: "posterior", modo: "fricativa", sonora: false },
  χ: { ponto: "posterior", modo: "fricativa", sonora: false },
  r: { ponto: "alveolar", modo: "tepe", sonora: true },
  ɻ: { ponto: "alveolar", modo: "tepe", sonora: true },
};

const R_FORTE = new Set(["ʁ", "x", "h", "χ", "r"]);
const LIQUIDAS = new Set(["l", "ʎ", "ɾ", "ʁ", "x", "h", "χ", "r", "ɻ"]);
const GLIDES = new Set(["j", "w"]);
const SEGMENTOS_ORDENADOS = Object.keys(CONSOANTES).sort((a, b) => b.length - a.length);

export function ehConsoante(seg: string): boolean {
  return seg.replace(/\*$/, "") in CONSOANTES;
}

/** Quebra uma transcrição IPA em segmentos (africadas juntas; "*" fica grudado). */
export function segmentar(transcricao: string): string[] {
  const s = transcricao.normalize("NFC").replace(/[.ˈˌ\s]/g, "");
  const out: string[] = [];
  let i = 0;
  while (i < s.length) {
    let token = "";
    for (const seg of SEGMENTOS_ORDENADOS) {
      if (s.startsWith(seg, i)) {
        token = seg;
        break;
      }
    }
    if (!token) {
      // vogal ou glide: pega o caractere base + diacríticos combinantes
      token = s[i] ?? "";
      let j = i + 1;
      while (j < s.length && /[\u0300-\u036f]/.test(s[j] ?? "")) token += s[j++];
      i = j;
    } else {
      i += token.length;
    }
    if (s[i] === "*") {
      token += "*";
      i++;
    }
    out.push(token);
  }
  return out;
}

export type Posicao = "onset" | "onset_complexo" | "coda";

/** Posição silábica aproximada de cada consoante do alvo. */
export function posicoes(segs: string[]): (Posicao | null)[] {
  return segs.map((seg, i) => {
    if (!ehConsoante(seg)) return null;
    const prox = segs[i + 1];
    const ant = segs[i - 1];
    // segunda consoante de encontro (pl, pɾ, bl, bɾ, tɾ, dɾ, kl, kɾ, gl, gɾ, fl, fɾ, vɾ)
    if ((seg === "l" || seg === "ɾ") && ant && ehConsoante(ant) && !LIQUIDAS.has(ant) && prox && !ehConsoante(prox)) {
      return "onset_complexo";
    }
    // primeira consoante de encontro (p de "prato"): conta como início de sílaba
    if (prox && (prox === "l" || prox === "ɾ") && !LIQUIDAS.has(seg)) {
      const depois = segs[i + 2];
      if (depois && !ehConsoante(depois)) return "onset";
    }
    if (prox === undefined || ehConsoante(prox)) return "coda";
    return "onset";
  });
}

/* ------------------------------------------------------------------ */
/* Variação regional (Seção 5, pilar 4: sotaque não é erro)            */
/* ------------------------------------------------------------------ */
export interface Falar {
  id: string;
  nome: string;
  /** /S/ em coda realizado como chiado [ʃ ʒ] conta como certo. */
  sEmCodaChiado: boolean;
  /** /ʎ/ realizado como [j] ("muié") conta como variação. */
  lhIotizado: boolean;
  /** /t d/ diante de [i] sem africada (Nordeste) e com africada são ambos certos. */
}

export const FALARES: Record<string, Falar> = {
  geral: { id: "geral", nome: "Geral", sEmCodaChiado: false, lhIotizado: false },
  nortista: { id: "nortista", nome: "Norte e falares amazônicos", sEmCodaChiado: true, lhIotizado: false },
  carioca: { id: "carioca", nome: "Rio de Janeiro", sEmCodaChiado: true, lhIotizado: false },
  nordestino: { id: "nordestino", nome: "Nordeste", sEmCodaChiado: false, lhIotizado: false },
  caipira: { id: "caipira", nome: "Interior do Sudeste e Centro-Oeste", sEmCodaChiado: false, lhIotizado: true },
  sulista: { id: "sulista", nome: "Sul", sEmCodaChiado: false, lhIotizado: false },
};

/** Diz se a produção é variação aceita para aquele alvo nesta posição. */
export function ehVariacao(alvo: string, produzido: string | null, pos: Posicao | null, falar: Falar, fimDePalavra: boolean): boolean {
  if (produzido === null) {
    // /R/ final apagado ("falá") é geral no PB.
    return pos === "coda" && fimDePalavra && (alvo === "ɾ" || R_FORTE.has(alvo));
  }
  const p = produzido.replace(/\*$/, "");
  if (p === alvo) return false;
  if (R_FORTE.has(alvo) && R_FORTE.has(p)) return true;
  if (pos === "coda" && (alvo === "ɾ" || R_FORTE.has(alvo)) && (R_FORTE.has(p) || p === "ɻ" || p === "ɾ")) return true;
  if (pos === "coda" && alvo === "l" && p === "w") return true; // "sau" para sal
  if ((alvo === "t" && p === "tʃ") || (alvo === "d" && p === "dʒ")) return true;
  if ((alvo === "tʃ" && p === "t") || (alvo === "dʒ" && p === "d")) return true;
  if (pos === "coda" && falar.sEmCodaChiado && ((alvo === "s" && p === "ʃ") || (alvo === "z" && p === "ʒ"))) return true;
  if (pos === "coda" && ((alvo === "s" && p === "z") || (alvo === "z" && p === "s"))) return true; // sonorização contextual
  if (falar.lhIotizado && alvo === "ʎ" && p === "j") return true;
  return false;
}

/* ------------------------------------------------------------------ */
/* Alinhamento                                                         */
/* ------------------------------------------------------------------ */
function custoSubstituicao(a: string, b: string): number {
  const x = a.replace(/\*$/, "");
  const y = b.replace(/\*$/, "");
  if (x === y) return 0;
  const ca = CONSOANTES[x];
  const cb = CONSOANTES[y];
  if (!ca && !cb) return 0.6; // vogal por vogal
  if (!ca || !cb) return GLIDES.has(x) || GLIDES.has(y) ? 0.9 : 1.8; // consoante × vogal
  let c = 0.2;
  if (ca.ponto !== cb.ponto) c += 0.3;
  if (ca.modo !== cb.modo) c += 0.3;
  if (ca.sonora !== cb.sonora) c += 0.1;
  return c;
}

/** Alinha por distância de edição com custo por traços. */
export function alinhar(alvo: string[], prod: string[]): Array<[string | null, string | null]> {
  const n = alvo.length;
  const m = prod.length;
  const d: number[][] = Array.from({ length: n + 1 }, () => new Array<number>(m + 1).fill(0));
  for (let i = 1; i <= n; i++) d[i]![0] = i;
  for (let j = 1; j <= m; j++) d[0]![j] = j;
  for (let i = 1; i <= n; i++) {
    for (let j = 1; j <= m; j++) {
      d[i]![j] = Math.min(
        d[i - 1]![j]! + 1,
        d[i]![j - 1]! + 1,
        d[i - 1]![j - 1]! + custoSubstituicao(alvo[i - 1]!, prod[j - 1]!),
      );
    }
  }
  const pares: Array<[string | null, string | null]> = [];
  let i = n;
  let j = m;
  while (i > 0 || j > 0) {
    if (i > 0 && j > 0 && d[i]![j] === d[i - 1]![j - 1]! + custoSubstituicao(alvo[i - 1]!, prod[j - 1]!)) {
      pares.push([alvo[i - 1]!, prod[j - 1]!]);
      i--;
      j--;
    } else if (i > 0 && d[i]![j] === d[i - 1]![j]! + 1) {
      pares.push([alvo[i - 1]!, null]);
      i--;
    } else {
      pares.push([null, prod[j - 1]!]);
      j--;
    }
  }
  return pares.reverse();
}

/* ------------------------------------------------------------------ */
/* Comparação por palavra e processos                                  */
/* ------------------------------------------------------------------ */
export type Resultado = "correto" | "variacao" | "distorcido" | "substituido" | "omitido";

export type Processo =
  | "reducao_de_encontro_consonantal"
  | "apagamento_de_coda"
  | "apagamento_de_consoante_inicial"
  | "plosivacao"
  | "frontalizacao_de_velares"
  | "frontalizacao_de_palatais"
  | "posteriorizacao"
  | "ensurdecimento"
  | "sonorizacao"
  | "simplificacao_de_liquidas"
  | "substituicao_outra";

export interface Comparacao {
  alvo: string;
  produzido: string | null;
  posicao: Posicao;
  resultado: Resultado;
  processo?: Processo;
}

export interface Producao {
  /** Palavra-alvo em IPA (ex.: "ˈkaza"). */
  alvo: string;
  /** O que o ouvido clínico transcreveu (IPA). */
  produzido: string;
  /** Confiança do ouvido clínico (0–1). */
  confianca: number;
}

function classificar(alvo: string, prod: string | null, pos: Posicao): Processo {
  if (prod === null) {
    if (pos === "onset_complexo") return "reducao_de_encontro_consonantal";
    if (pos === "coda") return "apagamento_de_coda";
    return "apagamento_de_consoante_inicial";
  }
  const p = prod.replace(/\*$/, "");
  const a = CONSOANTES[alvo];
  const b = CONSOANTES[p];
  if (LIQUIDAS.has(alvo) && (LIQUIDAS.has(p) || GLIDES.has(p))) return "simplificacao_de_liquidas";
  if (!a || !b) return "substituicao_outra";
  if (a.ponto === "velar" && (b.ponto === "alveolar" || b.ponto === "bilabial")) return "frontalizacao_de_velares";
  if (a.ponto === "palatal" && b.ponto === "alveolar" && a.modo === b.modo) return "frontalizacao_de_palatais";
  if ((a.ponto === "alveolar" || a.ponto === "bilabial" || a.ponto === "labiodental") && b.ponto === "velar") return "posteriorizacao";
  if ((a.modo === "fricativa" || a.modo === "africada") && b.modo === "plosiva") return "plosivacao";
  if (a.ponto === b.ponto && a.modo === b.modo && a.sonora && !b.sonora) return "ensurdecimento";
  if (a.ponto === b.ponto && a.modo === b.modo && !a.sonora && b.sonora) return "sonorizacao";
  return "substituicao_outra";
}

export function compararPalavra(p: Producao, falar: Falar = FALARES.geral!): Comparacao[] {
  const alvo = segmentar(p.alvo);
  const prod = segmentar(p.produzido);
  const pos = posicoes(alvo);
  const pares = alinhar(alvo, prod);
  const out: Comparacao[] = [];
  let k = 0; // índice no alvo
  for (const [a, b] of pares) {
    if (a === null) continue; // acréscimo: não entra no PCC
    const posicao = pos[k];
    const fim = k === alvo.length - 1;
    k++;
    if (!ehConsoante(a) || posicao === null || posicao === undefined) continue;
    let resultado: Resultado;
    if (b !== null && b === a) resultado = "correto";
    else if (b !== null && b.replace(/\*$/, "") === a && b.endsWith("*")) resultado = "distorcido";
    else if (ehVariacao(a, b, posicao, falar, fim)) resultado = "variacao";
    else if (b === null) resultado = "omitido";
    else resultado = "substituido";
    const c: Comparacao = { alvo: a, produzido: b, posicao, resultado };
    if (resultado === "omitido" || resultado === "substituido") c.processo = classificar(a, b, posicao);
    out.push(c);
  }
  return out;
}

/* ------------------------------------------------------------------ */
/* PCC, PCC-R                                                          */
/* ------------------------------------------------------------------ */
export interface IndicesConsoantes {
  total: number;
  pcc: number;
  pccR: number;
  /** Produções descartadas por confiança baixa (Seção 5, pilar 3). */
  descartadas: number;
}

export const LIMIAR_CONFIANCA = 0.7;

export function calcularPCC(producoes: Producao[], falar: Falar = FALARES.geral!): IndicesConsoantes {
  let total = 0;
  let certos = 0;
  let certosR = 0;
  let descartadas = 0;
  for (const p of producoes) {
    if (p.confianca < LIMIAR_CONFIANCA) {
      descartadas++;
      continue;
    }
    for (const c of compararPalavra(p, falar)) {
      total++;
      if (c.resultado === "correto" || c.resultado === "variacao") {
        certos++;
        certosR++;
      } else if (c.resultado === "distorcido") {
        certosR++;
      }
    }
  }
  const pct = (x: number) => (total === 0 ? 0 : Math.round((1000 * x) / total) / 10);
  return { total, pcc: pct(certos), pccR: pct(certosR), descartadas };
}

/* ------------------------------------------------------------------ */
/* Inventário e processos ativos                                       */
/* ------------------------------------------------------------------ */
/** Idade aproximada (meses) em que ~75% das crianças já produzem o som. REVISAR. */
export const IDADE_AQUISICAO_MESES: Record<string, number> = {
  "p:onset": 24, "b:onset": 24, "t:onset": 24, "d:onset": 24, "k:onset": 24, "g:onset": 24,
  "m:onset": 24, "n:onset": 24, "ɲ:onset": 30, "f:onset": 30, "v:onset": 30,
  "s:onset": 36, "z:onset": 36, "ʃ:onset": 42, "ʒ:onset": 42, "tʃ:onset": 36, "dʒ:onset": 36,
  "l:onset": 42, "ʎ:onset": 54, "ɾ:onset": 54, "ʁ:onset": 48,
  "s:coda": 42, "z:coda": 42, "ɾ:coda": 54, "l:coda": 36,
  "l:onset_complexo": 60, "ɾ:onset_complexo": 60,
};

/** Idade aproximada (meses) até a qual o processo é esperado. 0 = atípico em qualquer idade. REVISAR. */
export const IDADE_SUPERACAO_PROCESSO: Record<Processo, number> = {
  plosivacao: 30,
  frontalizacao_de_velares: 36,
  ensurdecimento: 36,
  sonorizacao: 36,
  apagamento_de_consoante_inicial: 30,
  apagamento_de_coda: 48,
  frontalizacao_de_palatais: 54,
  simplificacao_de_liquidas: 54,
  reducao_de_encontro_consonantal: 60,
  posteriorizacao: 0,
  substituicao_outra: 48,
};

export type StatusSom = "adquirido" | "em_aquisicao" | "ausente" | "incerto";

export interface ItemInventario {
  som: string;
  posicao: Posicao;
  tentativas: number;
  acertos: number;
  status: StatusSom;
  esperadoParaIdade: boolean;
}

export interface ProcessoAtivo {
  processo: Processo;
  ocorrencias: number;
  oportunidades: number;
  percentual: number;
  esperadoParaIdade: boolean;
  atipico: boolean;
}

export interface MapaFonologico {
  idadeMeses: number;
  falar: string;
  indices: IndicesConsoantes;
  inventario: ItemInventario[];
  processos: ProcessoAtivo[];
  regrasVersao: string;
}

/** Mínimo de oportunidades para julgar um som; abaixo disso fica "incerto". */
export const MIN_OPORTUNIDADES = 3;

export function mapear(producoes: Producao[], idadeMeses: number, falar: Falar = FALARES.geral!): MapaFonologico {
  const confiaveis = producoes.filter((p) => p.confianca >= LIMIAR_CONFIANCA);
  const porSom = new Map<string, { t: number; a: number }>();
  const porProcesso = new Map<Processo, number>();
  let oportunidades = 0;
  for (const p of confiaveis) {
    for (const c of compararPalavra(p, falar)) {
      oportunidades++;
      const chave = `${c.alvo}:${c.posicao}`;
      const s = porSom.get(chave) ?? { t: 0, a: 0 };
      s.t++;
      if (c.resultado === "correto" || c.resultado === "variacao" || c.resultado === "distorcido") s.a++;
      porSom.set(chave, s);
      if (c.processo) porProcesso.set(c.processo, (porProcesso.get(c.processo) ?? 0) + 1);
    }
  }
  const inventario: ItemInventario[] = [...porSom.entries()].map(([chave, { t, a }]) => {
    const [som, posicao] = chave.split(":") as [string, Posicao];
    const taxa = a / t;
    const status: StatusSom =
      t < MIN_OPORTUNIDADES ? "incerto" : taxa >= 0.8 ? "adquirido" : taxa >= 0.4 ? "em_aquisicao" : "ausente";
    const idade = IDADE_AQUISICAO_MESES[chave] ?? 60;
    return { som, posicao, tentativas: t, acertos: a, status, esperadoParaIdade: idadeMeses >= idade };
  });
  const processos: ProcessoAtivo[] = [...porProcesso.entries()].map(([processo, ocorrencias]) => {
    const limite = IDADE_SUPERACAO_PROCESSO[processo];
    return {
      processo,
      ocorrencias,
      oportunidades,
      percentual: Math.round((1000 * ocorrencias) / Math.max(1, oportunidades)) / 10,
      esperadoParaIdade: limite > 0 && idadeMeses < limite,
      atipico: limite === 0,
    };
  });
  return {
    idadeMeses,
    falar: falar.id,
    indices: calcularPCC(producoes, falar),
    inventario: inventario.sort((x, y) => x.som.localeCompare(y.som)),
    processos: processos.sort((x, y) => y.ocorrencias - x.ocorrencias),
    regrasVersao: REGRAS.versao,
  };
}
