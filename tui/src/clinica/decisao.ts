/**
 * Reavaliação e decisão (Seção 4.6) e regra de estagnação (Seção 7).
 * Determinístico. Toda decisão guarda os dados que a motivaram e a versão das regras.
 */
import { REGRAS } from "./versao.js";
import type { Alerta } from "./semaforo.js";

export type TipoDecisao = "avancar" | "manter" | "mudar_estrategia" | "encerrar_com_manutencao" | "encaminhar";

export interface SondaAlvo {
  alvoId: string;
  /** % de acerto sem pista em palavras não treinadas, uma por sonda semanal, em ordem. */
  sondas: number[];
  /** % de acerto em conversa (generalização), se medido. */
  generalizacao?: number;
}

export interface Ciclo {
  numero: number;
  consultasPrevistas: number;
  consultasFeitas: number;
  tarefasPrevistas: number;
  tarefasFeitas: number;
  alvos: SondaAlvo[];
  /**
   * Há medida suficiente para julgar progresso (padrão: sim). Sem o ouvido
   * clínico, ou com poucas tentativas julgadas, fica falso: falta de dado
   * NUNCA conta como estagnação (regra da humildade).
   */
  dadosSuficientes?: boolean;
}

export interface EntradaDecisao {
  ciclos: Ciclo[]; // em ordem; o último é o que acabou de terminar
  alertasAtivos: Alerta[];
  /** Todos os alvos do plano atingiram o critério e o mapa está dentro do esperado para a idade. */
  perfilDentroDoEsperado: boolean;
}

export interface Decisao {
  tipo: TipoDecisao;
  justificativa: string[];
  alvosQueAvancam: string[];
  adesao: number;
  regrasVersao: string;
  dados: EntradaDecisao;
  /** Número do ciclo que motivou a decisão (quando veio da reavaliação de fim de ciclo). */
  ciclo?: number;
}

export const PARAMETROS = {
  criterioAcerto: 80,
  sondasSeguidasNoCriterio: 2,
  ganhoMinimoPorCiclo: 10, // pontos percentuais
  adesaoAdequada: 0.7,
  ciclosSemProgressoParaEncaminhar: 2,
} as const;

export function adesao(c: Ciclo): number {
  const consultas = c.consultasPrevistas ? c.consultasFeitas / c.consultasPrevistas : 0;
  const tarefas = c.tarefasPrevistas ? c.tarefasFeitas / c.tarefasPrevistas : consultas;
  return Math.round(100 * (0.7 * consultas + 0.3 * tarefas)) / 100;
}

function atingiuCriterio(a: SondaAlvo): boolean {
  const ult = a.sondas.slice(-PARAMETROS.sondasSeguidasNoCriterio);
  return ult.length === PARAMETROS.sondasSeguidasNoCriterio && ult.every((s) => s >= PARAMETROS.criterioAcerto);
}

function ganho(a: SondaAlvo): number {
  if (a.sondas.length < 2) return 0;
  return a.sondas[a.sondas.length - 1]! - a.sondas[0]!;
}

function cicloTeveProgresso(c: Ciclo): boolean {
  return c.alvos.some((a) => atingiuCriterio(a) || ganho(a) >= PARAMETROS.ganhoMinimoPorCiclo);
}

export function decidir(entrada: EntradaDecisao): Decisao {
  const just: string[] = [];
  const ciclo = entrada.ciclos[entrada.ciclos.length - 1];
  const base = { regrasVersao: REGRAS.versao, dados: entrada };

  // 1) Segurança primeiro.
  const encaminhamentos = entrada.alertasAtivos;
  if (encaminhamentos.length > 0) {
    just.push(`Há ${encaminhamentos.length} sinal(is) de segurança ativo(s): ${encaminhamentos.map((a) => a.codigo).join(", ")}.`);
    return { tipo: "encaminhar", justificativa: just, alvosQueAvancam: [], adesao: ciclo ? adesao(ciclo) : 0, ...base };
  }
  if (!ciclo) {
    return { tipo: "manter", justificativa: ["Ainda não há ciclo concluído."], alvosQueAvancam: [], adesao: 0, ...base };
  }

  const ad = adesao(ciclo);
  const suficiente = (c: Ciclo) => c.dadosSuficientes !== false;
  if (!suficiente(ciclo)) {
    just.push(
      "Não há medidas suficientes neste ciclo para dizer se a fala mudou (poucas tentativas julgadas com segurança). " +
        "Falta de dado não é falta de progresso: manter o plano e medir de novo.",
    );
    return { tipo: "manter", justificativa: just, alvosQueAvancam: [], adesao: ad, ...base };
  }
  const avancam = ciclo.alvos.filter(atingiuCriterio).map((a) => a.alvoId);

  // 2) Alta com orientações.
  if (avancam.length === ciclo.alvos.length && ciclo.alvos.length > 0 && entrada.perfilDentroDoEsperado) {
    just.push("Todos os alvos atingiram o critério e a fala está dentro do esperado para a idade.");
    return { tipo: "encerrar_com_manutencao", justificativa: just, alvosQueAvancam: avancam, adesao: ad, ...base };
  }

  // 3) Avanço.
  if (avancam.length > 0) {
    just.push(`Alvo(s) no critério (${PARAMETROS.criterioAcerto}% em ${PARAMETROS.sondasSeguidasNoCriterio} sondas seguidas): ${avancam.join(", ")}.`);
    return { tipo: "avancar", justificativa: just, alvosQueAvancam: avancam, adesao: ad, ...base };
  }

  // 4) Estagnação: só conta ciclo com adesão adequada.
  let semProgressoComAdesao = 0;
  for (let i = entrada.ciclos.length - 1; i >= 0; i--) {
    const c = entrada.ciclos[i]!;
    if (!suficiente(c)) break;
    if (adesao(c) < PARAMETROS.adesaoAdequada) break;
    if (cicloTeveProgresso(c)) break;
    semProgressoComAdesao++;
  }
  if (semProgressoComAdesao >= PARAMETROS.ciclosSemProgressoParaEncaminhar) {
    just.push(
      `${semProgressoComAdesao} ciclos seguidos sem progresso nos alvos, com adesão adequada. ` +
        "O jovem precisa de mais do que o aplicativo pode oferecer: encaminhamento firme.",
    );
    return { tipo: "encaminhar", justificativa: just, alvosQueAvancam: [], adesao: ad, ...base };
  }

  if (ad < PARAMETROS.adesaoAdequada) {
    just.push(`Adesão de ${Math.round(ad * 100)}%: abaixo de ${PARAMETROS.adesaoAdequada * 100}%. Manter o plano e ajustar à rotina da família antes de julgar o progresso.`);
    return { tipo: "manter", justificativa: just, alvosQueAvancam: [], adesao: ad, ...base };
  }

  if (cicloTeveProgresso(ciclo)) {
    just.push(`Progresso de pelo menos ${PARAMETROS.ganhoMinimoPorCiclo} pontos em algum alvo: manter.`);
    return { tipo: "manter", justificativa: just, alvosQueAvancam: [], adesao: ad, ...base };
  }

  just.push("Um ciclo sem progresso com boa adesão: mudar de estratégia (outra abordagem ou outro alvo).");
  return { tipo: "mudar_estrategia", justificativa: just, alvosQueAvancam: [], adesao: ad, ...base };
}
