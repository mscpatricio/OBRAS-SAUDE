/**
 * V2 (Seção 13): a família consegue usar? Baixa escolaridade, zona
 * ribeirinha, aparelho simples. Portão: sessões concluídas sem ajuda e
 * compreensão das receitas.
 *
 * Entrada: uma linha por sessão observada pela equipe de pesquisa.
 *   participante, tarefa, concluiu, ajuda, minutos, receita_compreendida,
 *   erros_criticos, regiao, escolaridade, aparelho[, sus_1 … sus_10]
 *
 *   tarefa: cadastro | avaliacao | consulta | tarefa_casa | modo_ponto | dados
 *   concluiu: sim | nao
 *   ajuda: nenhuma | leve | total (quem observa só ajuda quando o protocolo manda)
 *   receita_compreendida: sim | parcial | nao | vazio (explicar com as próprias palavras, "teach-back")
 *   erros_criticos: quantas vezes algo podia pôr o jovem em risco ou perder dados
 *   regiao: urbana | rural | ribeirinha; escolaridade: anos de estudo de quem cuida; aparelho: entrada | intermediario
 *   sus_1..sus_10: Escala de Usabilidade do Sistema, lida em voz alta, 1 a 5 (opcional)
 */
import { wilson, lerCSV } from "./concordancia.js";

/** Metas provisórias (REVISAR no protocolo do CEP). */
export const METAS_V2 = {
  /** Limite inferior do IC 95% da conclusão sem ajuda. */
  semAjudaMinimaIC: 0.7,
  /** Proporção de receitas explicadas corretamente. */
  compreensaoMinima: 0.8,
  /** Subgrupo com taxa abaixo do total por mais que isto é sinal de iniquidade. */
  distanciaMaximaSubgrupo: 0.15,
  /** Subgrupos menores que isto não são comparados. */
  subgrupoMinimo: 5,
} as const;

export type Ajuda = "nenhuma" | "leve" | "total";

export interface LinhaV2 {
  participante: string;
  tarefa: string;
  concluiu: boolean;
  ajuda: Ajuda;
  minutos?: number;
  receita?: "sim" | "parcial" | "nao";
  errosCriticos: number;
  regiao?: string;
  escolaridade?: number;
  aparelho?: string;
  sus?: number[];
}

export interface Taxa {
  k: number;
  n: number;
  p: number;
  ic: [number, number];
}

const taxa = (k: number, n: number): Taxa => ({ k, n, p: n ? k / n : Number.NaN, ic: wilson(k, n) });
const semAjuda = (l: LinhaV2) => l.concluiu && l.ajuda === "nenhuma";

/** Pontuação SUS (0–100). Itens ímpares: x−1; pares: 5−x; soma × 2,5. */
export function pontuacaoSUS(itens: number[]): number {
  if (itens.length !== 10 || itens.some((x) => !(x >= 1 && x <= 5))) return Number.NaN;
  return itens.reduce((s, x, i) => s + (i % 2 === 0 ? x - 1 : 5 - x), 0) * 2.5;
}

function mediana(xs: number[]): number {
  if (!xs.length) return Number.NaN;
  const o = [...xs].sort((a, b) => a - b);
  const m = Math.floor(o.length / 2);
  return o.length % 2 ? o[m]! : (o[m - 1]! + o[m]!) / 2;
}

export function faixaDeEscolaridade(anos?: number): string | undefined {
  if (anos === undefined || Number.isNaN(anos)) return undefined;
  return anos <= 4 ? "até 4 anos de estudo" : anos <= 8 ? "5 a 8 anos" : "9 anos ou mais";
}

export interface RelatorioV2 {
  sessoes: number;
  participantes: number;
  semAjuda: Taxa;
  concluidas: Taxa;
  /** Participantes que concluíram todas as suas sessões sem ajuda (não depende de quem teve mais sessões). */
  participantesSempreSemAjuda: Taxa;
  porTarefa: Record<string, { semAjuda: Taxa; minutosMediana: number }>;
  compreensao: { sim: number; parcial: number; nao: number; taxa: Taxa };
  sessoesComErroCritico: Taxa;
  sus?: { media: number; respondentes: number };
  /** Comparação por região, escolaridade e aparelho (Seção 15: equidade). */
  subgrupos: Array<{ dimensao: string; grupo: string; semAjuda: Taxa; abaixoDoTotal: boolean }>;
  metas: { semAjuda: boolean; compreensao: boolean; equidade: boolean };
}

export function avaliarV2(linhas: LinhaV2[], metas = METAS_V2): RelatorioV2 {
  const total = taxa(linhas.filter(semAjuda).length, linhas.length);

  const porParticipante = new Map<string, LinhaV2[]>();
  for (const l of linhas) porParticipante.set(l.participante, [...(porParticipante.get(l.participante) ?? []), l]);
  const sempre = [...porParticipante.values()].filter((ls) => ls.every(semAjuda)).length;

  const porTarefa: RelatorioV2["porTarefa"] = {};
  for (const t of [...new Set(linhas.map((l) => l.tarefa))].sort()) {
    const ls = linhas.filter((l) => l.tarefa === t);
    porTarefa[t] = {
      semAjuda: taxa(ls.filter(semAjuda).length, ls.length),
      minutosMediana: mediana(ls.flatMap((l) => (l.minutos === undefined ? [] : [l.minutos]))),
    };
  }

  const receitas = linhas.flatMap((l) => (l.receita ? [l.receita] : []));
  const conta = (v: string) => receitas.filter((r) => r === v).length;

  const susValores = linhas.flatMap((l) => (l.sus ? [pontuacaoSUS(l.sus)] : [])).filter((x) => !Number.isNaN(x));

  const subgrupos: RelatorioV2["subgrupos"] = [];
  const dimensoes: Array<[string, (l: LinhaV2) => string | undefined]> = [
    ["região", (l) => l.regiao],
    ["escolaridade de quem cuida", (l) => faixaDeEscolaridade(l.escolaridade)],
    ["aparelho", (l) => l.aparelho],
  ];
  for (const [dimensao, chave] of dimensoes) {
    const grupos = new Map<string, LinhaV2[]>();
    for (const l of linhas) {
      const g = chave(l);
      if (g) grupos.set(g, [...(grupos.get(g) ?? []), l]);
    }
    for (const [grupo, ls] of [...grupos].sort(([a], [b]) => a.localeCompare(b))) {
      const t = taxa(ls.filter(semAjuda).length, ls.length);
      const abaixo = ls.length >= metas.subgrupoMinimo && total.p - t.p > metas.distanciaMaximaSubgrupo;
      subgrupos.push({ dimensao, grupo, semAjuda: t, abaixoDoTotal: abaixo });
    }
  }

  const compreensao = taxa(conta("sim"), receitas.length);
  return {
    sessoes: linhas.length,
    participantes: porParticipante.size,
    semAjuda: total,
    concluidas: taxa(linhas.filter((l) => l.concluiu).length, linhas.length),
    participantesSempreSemAjuda: taxa(sempre, porParticipante.size),
    porTarefa,
    compreensao: { sim: conta("sim"), parcial: conta("parcial"), nao: conta("nao"), taxa: compreensao },
    sessoesComErroCritico: taxa(linhas.filter((l) => l.errosCriticos > 0).length, linhas.length),
    sus: susValores.length ? { media: susValores.reduce((a, b) => a + b, 0) / susValores.length, respondentes: susValores.length } : undefined,
    subgrupos,
    metas: {
      semAjuda: total.ic[0] >= metas.semAjudaMinimaIC,
      compreensao: compreensao.p >= metas.compreensaoMinima,
      equidade: !subgrupos.some((s) => s.abaixoDoTotal),
    },
  };
}

const simNao = (v?: string) => /^(sim|s|1|true)$/i.test((v ?? "").trim());

export function linhasV2(csv: string): LinhaV2[] {
  return lerCSV(csv).map((r, i) => {
    const ajuda = (r.ajuda ?? "").trim().toLowerCase();
    if (ajuda !== "nenhuma" && ajuda !== "leve" && ajuda !== "total") throw new Error(`linha ${i + 2}: ajuda deve ser nenhuma, leve ou total`);
    const receita = (r.receita_compreendida ?? "").trim().toLowerCase();
    if (receita && receita !== "sim" && receita !== "parcial" && receita !== "nao" && receita !== "não") {
      throw new Error(`linha ${i + 2}: receita_compreendida deve ser sim, parcial, nao ou vazio`);
    }
    const n = (v?: string) => (v === undefined || v.trim() === "" ? undefined : Number(v.replace(",", ".")));
    const sus = Array.from({ length: 10 }, (_, j) => n(r[`sus_${j + 1}`]));
    return {
      participante: r.participante ?? `linha-${i + 2}`,
      tarefa: (r.tarefa ?? "").trim() || "nao_informada",
      concluiu: simNao(r.concluiu),
      ajuda,
      minutos: n(r.minutos),
      receita: receita ? ((receita === "não" ? "nao" : receita) as LinhaV2["receita"]) : undefined,
      errosCriticos: n(r.erros_criticos) ?? 0,
      regiao: r.regiao?.trim() || undefined,
      escolaridade: n(r.escolaridade),
      aparelho: r.aparelho?.trim() || undefined,
      sus: sus.every((x) => x !== undefined) ? (sus as number[]) : undefined,
    };
  });
}
