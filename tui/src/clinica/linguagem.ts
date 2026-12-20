/**
 * Linguagem, interação e fluência: medidas abertas (Seção 8).
 * Entradas vêm já transcritas e com falante identificado (canal A + diarização).
 */

export type Falante = "crianca" | "adulto";

export interface Enunciado {
  falante: Falante;
  texto: string;
  inicioSeg: number;
  fimSeg: number;
  /** Confiança da transcrição e da identificação do falante (0–1). */
  confianca: number;
}

const LIMIAR = 0.7;

function palavras(texto: string): string[] {
  return texto
    .toLowerCase()
    .replace(/[^\p{L}\p{N}\s'-]/gu, " ")
    .split(/\s+/)
    .filter(Boolean);
}

/**
 * Extensão média do enunciado em palavras (EME-p).
 * Usa só enunciados da criança com confiança suficiente; exclui
 * imitações imediatas do adulto e "sim/não" isolados, como de costume.
 */
export function extensaoMediaEnunciado(enunciados: Enunciado[]): { emeP: number; enunciados: number } {
  const validos: string[][] = [];
  let ultimaFalaAdulto = "";
  for (const e of enunciados) {
    if (e.confianca < LIMIAR) continue;
    if (e.falante === "adulto") {
      ultimaFalaAdulto = palavras(e.texto).join(" ");
      continue;
    }
    const p = palavras(e.texto);
    if (p.length === 0) continue;
    if (p.length === 1 && ["sim", "nao", "não", "é", "uhum"].includes(p[0]!)) continue;
    if (ultimaFalaAdulto && p.join(" ") === ultimaFalaAdulto) continue; // imitação imediata
    validos.push(p);
  }
  const total = validos.reduce((s, p) => s + p.length, 0);
  return { emeP: validos.length ? Math.round((100 * total) / validos.length) / 100 : 0, enunciados: validos.length };
}

/** Vocabulário diferente usado pela criança (types) e total (tokens). */
export function vocabulario(enunciados: Enunciado[]): { diferentes: number; total: number } {
  const todas = enunciados
    .filter((e) => e.falante === "crianca" && e.confianca >= LIMIAR)
    .flatMap((e) => palavras(e.texto));
  return { diferentes: new Set(todas).size, total: todas.length };
}

export interface IndiceInteracao {
  turnosDeConversa: number;
  iniciativasDaCrianca: number;
  /** Mediana de segundos que o adulto espera depois da fala da criança antes de falar. */
  esperaMedianaAdultoSeg: number;
  /** Proporção do tempo de fala ocupado pelo adulto. */
  dominanciaAdulto: number;
}

/**
 * Turnos: troca adulto→criança ou criança→adulto em até 5 s (medida usada
 * em estudos de "conversational turns").
 */
export function indiceInteracao(enunciados: Enunciado[]): IndiceInteracao {
  const e = enunciados.filter((x) => x.confianca >= LIMIAR).sort((a, b) => a.inicioSeg - b.inicioSeg);
  let turnos = 0;
  let iniciativas = 0;
  const esperas: number[] = [];
  let tempoAdulto = 0;
  let tempoCrianca = 0;
  for (let i = 0; i < e.length; i++) {
    const atual = e[i]!;
    const dur = Math.max(0, atual.fimSeg - atual.inicioSeg);
    if (atual.falante === "adulto") tempoAdulto += dur;
    else tempoCrianca += dur;
    const ant = e[i - 1];
    if (!ant) {
      if (atual.falante === "crianca") iniciativas++;
      continue;
    }
    const intervalo = atual.inicioSeg - ant.fimSeg;
    if (ant.falante !== atual.falante && intervalo <= 5) turnos++;
    if (atual.falante === "crianca" && (ant.falante === "crianca" || intervalo > 5)) iniciativas++;
    if (ant.falante === "crianca" && atual.falante === "adulto") esperas.push(Math.max(0, intervalo));
  }
  esperas.sort((a, b) => a - b);
  const mediana = esperas.length ? esperas[Math.floor(esperas.length / 2)]! : 0;
  const totalFala = tempoAdulto + tempoCrianca;
  return {
    turnosDeConversa: turnos,
    iniciativasDaCrianca: iniciativas,
    esperaMedianaAdultoSeg: Math.round(mediana * 10) / 10,
    dominanciaAdulto: totalFala ? Math.round((100 * tempoAdulto) / totalFala) / 100 : 0,
  };
}

/* ------------------------------------------------------------------ */
/* Fluência                                                            */
/* ------------------------------------------------------------------ */
export type TipoDisfluencia =
  // comuns (típicas)
  | "hesitacao"
  | "interjeicao"
  | "revisao"
  | "repeticao_de_palavra"
  | "repeticao_de_frase"
  // gagueiras (atípicas)
  | "repeticao_de_som"
  | "repeticao_de_silaba"
  | "prolongamento"
  | "bloqueio";

const GAGUEIRAS: ReadonlySet<TipoDisfluencia> = new Set(["repeticao_de_som", "repeticao_de_silaba", "prolongamento", "bloqueio"]);

export interface EventoDisfluencia {
  tipo: TipoDisfluencia;
  tensao: boolean;
  confianca: number;
}

export interface MedidaFluencia {
  silabasFaladas: number;
  percentualSilabasGaguejadas: number;
  percentualDisfluenciasComuns: number;
  tensaoObservada: boolean;
  eventosConsiderados: number;
}

export function medirFluencia(silabasFaladas: number, eventos: EventoDisfluencia[]): MedidaFluencia {
  const ok = eventos.filter((e) => e.confianca >= LIMIAR);
  const gag = ok.filter((e) => GAGUEIRAS.has(e.tipo)).length;
  const comuns = ok.length - gag;
  const pct = (x: number) => (silabasFaladas ? Math.round((1000 * x) / silabasFaladas) / 10 : 0);
  return {
    silabasFaladas,
    percentualSilabasGaguejadas: pct(gag),
    percentualDisfluenciasComuns: pct(comuns),
    tensaoObservada: ok.some((e) => e.tensao && GAGUEIRAS.has(e.tipo)),
    eventosConsiderados: ok.length,
  };
}

/**
 * Referência aproximada de EME-p esperada por idade (meses). REVISAR com
 * especialistas; usada apenas para priorizar linguagem no plano, nunca para rótulo.
 */
export function emeEsperada(idadeMeses: number): number {
  if (idadeMeses < 24) return 1;
  if (idadeMeses < 30) return 1.5;
  if (idadeMeses < 36) return 2.2;
  if (idadeMeses < 48) return 3;
  if (idadeMeses < 60) return 4;
  if (idadeMeses < 120) return 4.5;
  // narrativa de 10 a 17 anos. REVISAR com dados de referência brasileiros.
  if (idadeMeses < 156) return 7;
  return 8;
}
