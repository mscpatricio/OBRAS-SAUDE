/**
 * Consolida a avaliação: medidas → semáforo → hipóteses internas → Perfil de
 * Comunicação para a família → plano (Seções 4.2 a 4.4).
 *
 * Hipóteses são internas, com grau de certeza e regra de origem. A família
 * recebe um retrato em linguagem simples, sem nome de doença (Seção 4.3).
 */
import { mapear, FALARES, LIMIAR_CONFIANCA, type MapaFonologico } from "../clinica/fonologia.js";
import { extensaoMediaEnunciado, indiceInteracao, vocabulario, emeEsperada, type IndiceInteracao } from "../clinica/linguagem.js";
import { avaliarSemaforo, LIMIARES, type ResultadoSemaforo, type RespostasSemaforo } from "../clinica/semaforo.js";
import { gerarPlano, nomeProcesso, type Plano } from "../clinica/plano.js";
import { REGRAS } from "../clinica/versao.js";
import { ANAMNESE_SIM_NAO, RISCO_AUDITIVO, MARCOS } from "./questionarios.js";
import { COMANDOS, NOMEACAO } from "./estimulos.js";
import type { EstadoAvaliacao } from "./protocolo.js";

export interface Hipotese {
  texto: string;
  certeza: number; // 0–1
  regra: string;
}

export interface PerfilFamilia {
  jaFazBem: string[];
  precisaDeAjuda: string[];
  vamosTrabalharPrimeiro: string[];
  precisaSerVistoPresencialmente: string[];
}

export interface Consolidacao {
  semaforo: ResultadoSemaforo;
  mapa: MapaFonologico;
  linguagem: { emeP: number; enunciados: number; vocabularioDiferente: number };
  interacao: IndiceInteracao & { turnosPorMinuto: number };
  compreensao?: number;
  estimulaveis: string[];
  medidasAudio: EstadoAvaliacao["medidas"];
  consciencia?: number;
  hipoteses: Hipotese[];
  perfil: PerfilFamilia;
  textoFamilia: string;
  plano: Plano;
  /** Medidas que ficaram incertas e devem ser repetidas nas consultas. */
  repetir: string[];
  regrasVersao: string;
}

/** PCC-R de referência aproximada por idade. REVISAR com especialistas. */
export function pccEsperado(idadeMeses: number): number {
  if (idadeMeses < 36) return 70;
  if (idadeMeses < 48) return 80;
  if (idadeMeses < 60) return 85;
  if (idadeMeses < 72) return 90;
  return 95;
}

function riscoSimNao(e: EstadoAvaliacao, ids: string[], itens = [...ANAMNESE_SIM_NAO, ...RISCO_AUDITIVO, ...MARCOS]): string[] {
  return ids.filter((id) => {
    const item = itens.find((i) => i.id === id);
    return item?.respostaDeRisco !== undefined && e.simNao[id] !== undefined && e.simNao[id] === item.respostaDeRisco;
  });
}

export function entradaSemaforo(e: EstadoAvaliacao): Parameters<typeof avaliarSemaforo>[0] {
  const respostas: RespostasSemaforo = {};
  for (const item of [...ANAMNESE_SIM_NAO, ...RISCO_AUDITIVO]) {
    if (!item.campoSemaforo || e.simNao[item.id] === undefined) continue;
    if (e.simNao[item.id] === item.respostaDeRisco) (respostas as Record<string, boolean>)[item.campoSemaforo] = true;
  }
  if (e.simNao.A06 === true) respostas.rouquidaoSemanas = LIMIARES.rouquidaoSemanas;
  const falasDoAdulto = Object.values(e.abertas);
  if (e.simNao.A07 === true) falasDoAdulto.push("a fala dela trava");

  const triagem: Array<"passou" | "falhou" | "inconclusiva"> = [];
  const d = e.discriminacao;
  if (d.tentativas >= 6) {
    const taxa = d.acertos / d.tentativas;
    triagem.push(taxa >= 0.85 ? "passou" : taxa <= 0.6 ? "falhou" : "inconclusiva");
  }
  if (riscoSimNao(e, ["H03", "H04", "H05"]).length >= 2) triagem.push("inconclusiva");

  return {
    respostas,
    falasDoAdulto,
    medidas: {
      triagemAuditiva: triagem,
      itensDeRiscoDesenvolvimento: e.riscoInteracaoPorAplicacao,
    },
  };
}

export function consolidar(e: EstadoAvaliacao, nome: string): Consolidacao {
  const idade = e.idadeMeses;
  const falar = FALARES[e.falar] ?? FALARES.geral!;
  const semaforo = avaliarSemaforo(entradaSemaforo(e));
  const mapa = mapear(e.producoes, idade, falar);

  const eme = extensaoMediaEnunciado(e.amostra);
  const voc = vocabulario(e.amostra);
  const inter = indiceInteracao(e.amostra);
  const tempos = e.amostra.map((x) => [x.inicioSeg, x.fimSeg]).flat();
  const minutos = tempos.length ? Math.max(1, (Math.max(...tempos) - Math.min(...tempos)) / 60) : 0;
  const turnosPorMinuto = minutos ? Math.round((inter.turnosDeConversa / minutos) * 10) / 10 : 0;

  const aplicados = COMANDOS.filter((c) => e.comandos[c.id] !== undefined);
  const compreensao = aplicados.length ? aplicados.filter((c) => e.comandos[c.id]).length / aplicados.length : undefined;
  const estimulaveis = Object.entries(e.estimulabilidade).filter(([, v]) => v.tentativas > 0 && v.acertos >= 1).map(([s]) => s);
  const itensCons = Object.values(e.consciencia);
  const consciencia = itensCons.length ? itensCons.filter(Boolean).length / itensCons.length : undefined;

  /* -------------------------- hipóteses internas -------------------------- */
  const hipoteses: Hipotese[] = [];
  const repetir: string[] = [];
  const confiaveis = e.producoes.filter((p) => p.confianca >= LIMIAR_CONFIANCA).length;
  const fracaoConfiavel = e.producoes.length ? confiaveis / e.producoes.length : 0;
  const incertos = mapa.inventario.filter((i) => i.status === "incerto").length;
  const sonsJulgaveis = mapa.indices.total >= 40 && fracaoConfiavel >= 0.6;

  if (!sonsJulgaveis) {
    hipoteses.push({ texto: "dados insuficientes para julgar os sons da fala", certeza: 1, regra: "H-DADOS-01" });
    repetir.push("nomeação de figuras com o ouvido clínico");
  } else {
    const atipicos = mapa.processos.filter((p) => p.atipico && p.ocorrencias >= 2);
    const atrasados = mapa.processos.filter((p) => !p.esperadoParaIdade && !p.atipico && p.processo !== "substituicao_outra" && p.ocorrencias >= 3);
    const certeza = Math.round(Math.min(1, fracaoConfiavel * (mapa.indices.total / 120)) * 100) / 100;
    if (atipicos.length) {
      hipoteses.push({ texto: `trocas de sons incomuns para qualquer idade (${atipicos.map((p) => p.processo).join(", ")})`, certeza, regra: "H-FON-ATIP" });
    }
    if (mapa.indices.pccR < pccEsperado(idade) && atrasados.length) {
      hipoteses.push({ texto: "padrão compatível com atraso no desenvolvimento dos sons da fala", certeza, regra: "H-FON-01" });
    }
    if (incertos > 0) repetir.push(`sons com poucas tentativas: ${mapa.inventario.filter((i) => i.status === "incerto").map((i) => i.som).join(", ")}`);
  }
  const esperada = emeEsperada(idade);
  if (eme.enunciados >= 20 && eme.emeP < esperada * 0.75) {
    hipoteses.push({ texto: "frases mais curtas que o esperado para a idade", certeza: Math.min(1, eme.enunciados / 50), regra: "H-LIN-01" });
  } else if (eme.enunciados < 20) {
    repetir.push("amostra de fala em brincadeira (poucas frases da criança)");
  }
  const marcosLinguagem = riscoSimNao(e, ["M06", "M07", "M09", "M10", "M11"]);
  if (marcosLinguagem.length >= 2) {
    hipoteses.push({ texto: `marcos de linguagem relatados como ainda não alcançados (${marcosLinguagem.join(", ")})`, certeza: 0.6, regra: "H-LIN-02" });
  }
  if (compreensao !== undefined && compreensao < 0.7) {
    hipoteses.push({ texto: "compreensão de pedidos abaixo do esperado", certeza: Math.min(1, aplicados.length / 9), regra: "H-REC-01" });
  }
  for (const a of semaforo.alertas) {
    hipoteses.push({ texto: `sinal que pede atendimento presencial: ${a.codigo}`, certeza: 1, regra: `SEM-${a.codigo}` });
  }
  for (const c of semaforo.confirmar) repetir.push(`confirmar com o adulto: ${c.pergunta}`);
  const q = e.medidas.qualidade;
  if (q && q.confianca < LIMIAR_CONFIANCA) repetir.push("ambiente com muito barulho: repetir medidas de som em lugar mais quieto");

  /* -------------------------- plano -------------------------- */
  const plano = gerarPlano({
    idadeMeses: idade,
    mapa: sonsJulgaveis ? mapa : undefined,
    estimulaveis,
    emeP: eme.enunciados >= 20 ? eme.emeP : undefined,
    compreensao,
    turnosPorMinuto: minutos ? turnosPorMinuto : undefined,
    restricoes: semaforo.restricoes,
  });

  /* -------------------------- perfil para a família -------------------------- */
  const perfil: PerfilFamilia = { jaFazBem: [], precisaDeAjuda: [], vamosTrabalharPrimeiro: [], precisaSerVistoPresencialmente: [] };
  if (sonsJulgaveis) {
    const bons = mapa.inventario.filter((i) => i.status === "adquirido").map((i) => i.som);
    if (bons.length) perfil.jaFazBem.push(`já fala bem ${bons.length} sons diferentes`);
  }
  if (compreensao !== undefined && compreensao >= 0.7) perfil.jaFazBem.push("entende bem os pedidos do dia a dia");
  if (inter.turnosDeConversa >= 10) perfil.jaFazBem.push("conversa trocando a vez com o adulto");
  if (perfil.jaFazBem.length === 0) perfil.jaFazBem.push("participou das brincadeiras com o adulto");

  for (const h of hipoteses) {
    if (h.regra === "H-FON-01" || h.regra === "H-FON-ATIP") perfil.precisaDeAjuda.push("alguns sons ainda saem trocados");
    if (h.regra === "H-LIN-01" || h.regra === "H-LIN-02") perfil.precisaDeAjuda.push("juntar mais palavras nas frases");
    if (h.regra === "H-REC-01") perfil.precisaDeAjuda.push("entender pedidos mais compridos");
  }
  for (const a of plano.alvos) {
    if (a.processo) perfil.vamosTrabalharPrimeiro.push(`parar de ${nomeProcesso(a.processo)}`);
    else if (a.som) {
      const ex = NOMEACAO.find((n) => n.alvo.startsWith(a.som!)) ?? NOMEACAO.find((n) => n.alvo.includes(a.som!));
      perfil.vamosTrabalharPrimeiro.push(ex ? `o primeiro som de "${ex.palavra}"`.replace("primeiro som", ex.alvo.startsWith(a.som) ? "primeiro som" : "som do meio") : `o som /${a.som}/`);
    } else perfil.vamosTrabalharPrimeiro.push(a.descricao);
  }
  for (const a of semaforo.alertas) perfil.precisaSerVistoPresencialmente.push(a.encaminharPara[0] ?? "Unidade Básica de Saúde");
  perfil.precisaDeAjuda = [...new Set(perfil.precisaDeAjuda)];

  const textoFamilia = [
    `O que ${nome} já faz bem: ${perfil.jaFazBem.join("; ")}.`,
    perfil.precisaDeAjuda.length ? `O que precisa de ajuda: ${perfil.precisaDeAjuda.join("; ")}.` : "",
    `O que vamos trabalhar primeiro: ${perfil.vamosTrabalharPrimeiro.join("; ")}.`,
    perfil.precisaSerVistoPresencialmente.length ? `O que precisa ser visto presencialmente: ${perfil.precisaSerVistoPresencialmente.join("; ")}.` : "",
    repetir.length ? "Algumas medidas ficaram incertas e vou repetir nas próximas consultas." : "",
  ]
    .filter(Boolean)
    .join(" ");

  return {
    semaforo,
    mapa,
    linguagem: { emeP: eme.emeP, enunciados: eme.enunciados, vocabularioDiferente: voc.diferentes },
    interacao: { ...inter, turnosPorMinuto },
    compreensao,
    estimulaveis,
    medidasAudio: e.medidas,
    consciencia,
    hipoteses,
    perfil,
    textoFamilia,
    plano,
    repetir,
    regrasVersao: REGRAS.versao,
  };
}
