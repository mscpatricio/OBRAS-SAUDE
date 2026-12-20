/**
 * Ciclos de reavaliação (Seção 4.6): blocos de 4 semanas contados a partir do
 * primeiro plano. Monta, a partir do que foi registrado nas consultas, a
 * entrada do motor de decisão (clinica/decisao.ts).
 *
 * Função pura sobre os registros: não lê nem grava o repositório.
 */
import type { Sessao, TarefaCasa, Tentativa } from "../armazenamento/repositorio.js";
import type { Ciclo, SondaAlvo } from "../clinica/decisao.js";
import type { Plano } from "../clinica/plano.js";

export const DIAS_POR_CICLO = 28;
/** Uma sonda só vale com pelo menos este número de tentativas julgadas com segurança. */
export const MIN_TENTATIVAS_POR_SONDA = 10;
/** Um alvo só tem dado para decidir com pelo menos este número de sondas no ciclo. */
export const MIN_SONDAS_POR_CICLO = 2;

export interface RegistrosDoJovem {
  planos: Array<Plano & { id: string; em: string }>;
  sessoes: Sessao[];
  tentativas: Tentativa[];
  tarefas: TarefaCasa[];
}

const DIA_MS = 86_400_000;
const dataISO = (ms: number) => new Date(ms).toISOString().slice(0, 10);

export function inicioDosCiclos(r: RegistrosDoJovem): string | undefined {
  return r.planos[0]?.em.slice(0, 10);
}

/** Quantos ciclos inteiros já terminaram até `hoje` (AAAA-MM-DD). */
export function ciclosConcluidos(r: RegistrosDoJovem, hoje: string): number {
  const inicio = inicioDosCiclos(r);
  if (!inicio) return 0;
  return Math.max(0, Math.floor((Date.parse(hoje) - Date.parse(inicio)) / DIA_MS / DIAS_POR_CICLO));
}

/** Plano em vigor no primeiro dia do ciclo (o último salvo até aquele dia). */
function planoDoCiclo(r: RegistrosDoJovem, inicio: string): (Plano & { id: string; em: string }) | undefined {
  return [...r.planos].reverse().find((p) => p.em.slice(0, 10) <= inicio) ?? r.planos[0];
}

/**
 * Sonda: % de "certo" entre as tentativas SEM PISTA e julgadas com segurança
 * (o ouvido clínico acima do limiar), numa consulta que é dia de medir.
 * "nao_julgado" nunca entra na conta.
 */
export function sondaDaSessao(tentativas: Tentativa[], alvoId: string): number | undefined {
  const validas = tentativas.filter((t) => t.alvoId === alvoId && t.julgamento !== "nao_julgado" && /^(nenhuma|sem pista)?$/i.test(t.pista.trim()));
  if (validas.length < MIN_TENTATIVAS_POR_SONDA) return undefined;
  return Math.round((100 * validas.filter((t) => t.julgamento === "certo").length) / validas.length);
}

export function montarCiclos(r: RegistrosDoJovem, hoje: string): Ciclo[] {
  const inicio = inicioDosCiclos(r);
  if (!inicio) return [];
  const n = ciclosConcluidos(r, hoje);
  const ciclos: Ciclo[] = [];
  for (let i = 0; i < n; i++) {
    const de = dataISO(Date.parse(inicio) + i * DIAS_POR_CICLO * DIA_MS);
    const ate = dataISO(Date.parse(inicio) + (i + 1) * DIAS_POR_CICLO * DIA_MS); // exclusivo
    const noCiclo = (data: string) => data >= de && data < ate;
    const plano = planoDoCiclo(r, de);
    const sessoes = r.sessoes.filter((s) => noCiclo(s.data));
    const feitas = new Set(sessoes.filter((s) => s.estado === "encerrada").map((s) => s.data));
    const tarefas = r.tarefas.filter((t) => noCiclo(t.data));
    const medir = sessoes.filter((s) => s.diaDeMedir && s.estado === "encerrada").sort((a, b) => a.data.localeCompare(b.data));

    const alvos: SondaAlvo[] = (plano?.alvos ?? []).map((alvo) => ({
      alvoId: alvo.id,
      sondas: medir
        .map((s) => sondaDaSessao(r.tentativas.filter((t) => t.sessaoId === s.id), alvo.id))
        .filter((x): x is number => x !== undefined),
    }));
    ciclos.push({
      numero: i + 1,
      consultasPrevistas: DIAS_POR_CICLO,
      consultasFeitas: feitas.size,
      tarefasPrevistas: tarefas.length,
      tarefasFeitas: tarefas.filter((t) => t.feita === true).length,
      alvos,
      dadosSuficientes: alvos.some((a) => a.sondas.length >= MIN_SONDAS_POR_CICLO),
    });
  }
  return ciclos;
}
