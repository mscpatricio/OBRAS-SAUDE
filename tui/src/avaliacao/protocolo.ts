/**
 * Avaliação autônoma (Seção 4.2), em três consultas, com roteiro FIXO
 * (aplicação padronizada: o modelo generativo não aplica a prova).
 *
 * O motor é puro: o estado é um objeto serializável, guardado entre os dias.
 */
import { NOMEACAO, COMANDOS, DISCRIMINACAO, CONSCIENCIA, silabasDeEstimulabilidade, type EstimuloNomeacao, type Comando, type ParDiscriminacao, type ItemConsciencia } from "./estimulos.js";
import { ANAMNESE_SIM_NAO, ANAMNESE_ABERTAS, AUTORRELATO, RISCO_AUDITIVO, MARCOS, MARCOS_DE_INTERACAO, itensParaIdade, type ItemSimNao, type ItemAberto } from "./questionarios.js";
import { compararPalavra, LIMIAR_CONFIANCA, FALARES, type Producao } from "../clinica/fonologia.js";
import { normalizar } from "../clinica/texto.js";
import type { Enunciado } from "../clinica/linguagem.js";

export type Grupo = "anamnese" | "autorrelato" | "auditivo" | "marcos" | "marcos_repeticao";

export type Passo =
  | { tipo: "sim_nao"; grupo: Grupo; item: ItemSimNao }
  | { tipo: "aberta"; item: ItemAberto }
  | { tipo: "nomeacao"; estimulo: EstimuloNomeacao; repeticao: boolean }
  | { tipo: "estimulabilidade"; som: string; silaba: string }
  | { tipo: "comando"; comando: Comando }
  | { tipo: "discriminacao"; par: ParDiscriminacao }
  | { tipo: "medida_audio"; medida: "qualidade" | "tmf" | "ddk" }
  | { tipo: "amostra"; minutos: number }
  | { tipo: "consciencia"; item: ItemConsciencia };

export type Resposta =
  | { tipo: "sim_nao"; sim: boolean }
  | { tipo: "texto"; texto: string }
  | { tipo: "producao"; produzido: string; confianca: number; contexto: "espontanea" | "pista" | "imitacao" }
  | { tipo: "sem_resposta" }
  | { tipo: "escolha"; palavra: string }
  | { tipo: "medida"; valor: number; confianca: number }
  | { tipo: "amostra"; enunciados: Enunciado[] };

export interface ProducaoRegistrada extends Producao {
  palavra: string;
  contexto: "espontanea" | "pista" | "imitacao";
  dia: number;
}

export interface EstadoAvaliacao {
  idadeMeses: number;
  falar: string;
  dia: 1 | 2 | 3;
  indice: number;
  passos: Passo[];
  /** Tentativas de nomeação no item atual (espontânea → pista → imitação). */
  tentativaNomeacao: number;
  simNao: Record<string, boolean>;
  abertas: Record<string, string>;
  /** Contagem de itens de risco de interação por aplicação (dia). */
  riscoInteracaoPorAplicacao: number[];
  producoes: ProducaoRegistrada[];
  estimulabilidade: Record<string, { acertos: number; tentativas: number }>;
  comandos: Record<string, boolean>;
  discriminacao: { acertos: number; tentativas: number };
  medidas: Partial<Record<"qualidade" | "tmf" | "ddk", { valor: number; confianca: number }>>;
  amostra: Enunciado[];
  consciencia: Record<string, boolean>;
  diasConcluidos: number[];
}

/* ------------------------------------------------------------------ */
/* Montagem dos dias                                                   */
/* ------------------------------------------------------------------ */
function passosDoDia(e: EstadoAvaliacao): Passo[] {
  const idade = e.idadeMeses;
  const nomeacao = (d: number): Passo[] =>
    NOMEACAO.filter((n) => n.dia === d).map((estimulo) => ({ tipo: "nomeacao", estimulo, repeticao: false }) as Passo);
  const simNao = (itens: ItemSimNao[], grupo: Grupo): Passo[] => itensParaIdade(itens, idade).map((item) => ({ tipo: "sim_nao", grupo, item }));

  if (e.dia === 1) {
    return [
      ...simNao(ANAMNESE_SIM_NAO, "anamnese"),
      ...ANAMNESE_ABERTAS.map((item) => ({ tipo: "aberta", item }) as Passo),
      ...simNao(AUTORRELATO, "autorrelato"),
      ...simNao(RISCO_AUDITIVO, "auditivo"),
      ...simNao(MARCOS, "marcos"),
      { tipo: "medida_audio", medida: "qualidade" },
      ...nomeacao(1),
      ...COMANDOS.map((comando) => ({ tipo: "comando", comando }) as Passo),
    ];
  }
  if (e.dia === 2) {
    return [
      { tipo: "medida_audio", medida: "qualidade" },
      ...nomeacao(2),
      ...DISCRIMINACAO.map((par) => ({ tipo: "discriminacao", par }) as Passo),
      { tipo: "medida_audio", medida: "tmf" },
      { tipo: "medida_audio", medida: "ddk" },
      // narrativa: o jovem conta um filme, série, jogo ou passeio
      { tipo: "amostra", minutos: 3 },
    ];
  }
  // dia 3: resto da lista, reaplicação do que ficou incerto, estimulabilidade
  const passos: Passo[] = [{ tipo: "medida_audio", medida: "qualidade" }, ...nomeacao(3)];
  // palavras com produção de confiança baixa: reaplicar (outro dia, outro contexto)
  const incertas = NOMEACAO.filter((n) => n.dia < 3).filter((n) => {
    const p = e.producoes.filter((x) => x.palavra === n.palavra);
    return p.length === 0 || p.every((x) => x.confianca < LIMIAR_CONFIANCA);
  });
  passos.push(...incertas.slice(0, 10).map((estimulo) => ({ tipo: "nomeacao", estimulo, repeticao: true }) as Passo));
  for (const som of sonsComErro(e).slice(0, 4)) {
    for (const silaba of silabasDeEstimulabilidade(som)) passos.push({ tipo: "estimulabilidade", som, silaba });
  }
  // marcos de interação em risco no dia 1: aplicar de novo (consistência)
  const emRisco = MARCOS.filter((m) => MARCOS_DE_INTERACAO.has(m.id) && e.simNao[m.id] !== undefined && e.simNao[m.id] === m.respostaDeRisco);
  if (emRisco.length > 0) passos.push(...emRisco.map((item) => ({ tipo: "sim_nao", grupo: "marcos_repeticao", item }) as Passo));
  passos.push(...CONSCIENCIA.map((item) => ({ tipo: "consciencia", item }) as Passo));
  return passos;
}

/** Sons com troca ou omissão (com confiança suficiente) nos dias anteriores. */
export function sonsComErro(e: EstadoAvaliacao): string[] {
  const falar = FALARES[e.falar] ?? FALARES.geral!;
  const erros = new Map<string, number>();
  for (const p of e.producoes) {
    if (p.confianca < LIMIAR_CONFIANCA) continue;
    for (const c of compararPalavra(p, falar)) {
      if (c.resultado === "substituido" || c.resultado === "omitido") erros.set(c.alvo, (erros.get(c.alvo) ?? 0) + 1);
    }
  }
  return [...erros.entries()].sort((a, b) => b[1] - a[1]).map(([s]) => s);
}

export function novaAvaliacao(idadeMeses: number, falar: string): EstadoAvaliacao {
  const e: EstadoAvaliacao = {
    idadeMeses, falar, dia: 1, indice: 0, passos: [], tentativaNomeacao: 0,
    simNao: {}, abertas: {}, riscoInteracaoPorAplicacao: [], producoes: [], estimulabilidade: {},
    comandos: {}, discriminacao: { acertos: 0, tentativas: 0 }, medidas: {}, amostra: [], consciencia: {}, diasConcluidos: [],
  };
  e.passos = passosDoDia(e);
  return e;
}

/** Começa o próximo dia (chamado na abertura da consulta seguinte). */
export function iniciarProximoDia(e: EstadoAvaliacao): EstadoAvaliacao {
  if (e.indice < e.passos.length) return e; // dia anterior não terminou: retoma de onde parou
  if (e.dia >= 3) return e;
  const n = { ...e, dia: (e.dia + 1) as 1 | 2 | 3, indice: 0, tentativaNomeacao: 0 };
  n.passos = passosDoDia(n);
  return n;
}

export function diaConcluido(e: EstadoAvaliacao): boolean {
  return e.indice >= e.passos.length;
}
export function avaliacaoConcluida(e: EstadoAvaliacao): boolean {
  return e.dia === 3 && diaConcluido(e);
}

export function passoAtual(e: EstadoAvaliacao): Passo | undefined {
  return e.passos[e.indice];
}

/* ------------------------------------------------------------------ */
/* Falas fixas de cada passo                                           */
/* ------------------------------------------------------------------ */
export function falaDoPasso(e: EstadoAvaliacao, nome: string): string {
  const p = passoAtual(e);
  if (!p) return "";
  const comNome = (t: string) => t.replaceAll("{nome}", nome);
  switch (p.tipo) {
    case "sim_nao":
    case "aberta":
      return comNome(p.item.pergunta);
    case "nomeacao": {
      const { palavra, artigo, pista } = p.estimulo;
      if (e.tentativaNomeacao === 0) return `${nome}, qual é o nome disto?`;
      if (e.tentativaNomeacao === 1) return pista;
      return `É ${artigo === "a" ? "uma" : "um"} ${palavra}. Repete comigo: ${palavra}.`;
    }
    case "estimulabilidade":
      return `Olha a minha boca e fala igual: ${p.silaba}.`;
    case "comando":
      return p.comando.trecho ? `Escuta: ${p.comando.trecho} Agora me responde: ${p.comando.pergunta}` : p.comando.pergunta;
    case "discriminacao":
      return `Escuta bem e toca na figura: ${p.par.falada}.`;
    case "medida_audio":
      return p.medida === "qualidade"
        ? "Vou ouvir o ambiente por um instante. Fiquem em silêncio, por favor."
        : p.medida === "tmf"
          ? "Respira fundo e faz um 'aaaa' bem comprido, até o ar acabar."
          : "Agora fala 'pataka, pataka, pataka' bem rápido, sem parar, até eu avisar.";
    case "amostra":
      return `${nome}, agora quero ouvir você contar. Me fala de um filme, uma série, um jogo ou um passeio de que você gostou: o que aconteceu, do começo ao fim. Pode falar por uns ${p.minutos} minutos; eu só vou escutar.`;
    case "consciencia":
      return p.item.pergunta;
  }
}

/* ------------------------------------------------------------------ */
/* Respostas                                                           */
/* ------------------------------------------------------------------ */
export interface ResultadoResposta {
  estado: EstadoAvaliacao;
  /** Falas livres para o semáforo, com quem falou. */
  falasParaSemaforo: Array<{ falante: "adulto" | "jovem"; texto: string }>;
}

export function responder(e0: EstadoAvaliacao, r: Resposta): ResultadoResposta {
  const e: EstadoAvaliacao = structuredClone(e0);
  const p = passoAtual(e);
  const falasParaSemaforo: ResultadoResposta["falasParaSemaforo"] = [];
  if (!p) return { estado: e, falasParaSemaforo };
  const avancar = () => {
    e.indice++;
    e.tentativaNomeacao = 0;
  };

  switch (p.tipo) {
    case "sim_nao": {
      if (r.tipo !== "sim_nao") break;
      if (p.grupo === "marcos_repeticao") {
        // segunda aplicação: conta de novo
        const prev = e.riscoInteracaoPorAplicacao.length;
        if (prev < 2) e.riscoInteracaoPorAplicacao.push(0);
        if (r.sim === p.item.respostaDeRisco) e.riscoInteracaoPorAplicacao[e.riscoInteracaoPorAplicacao.length - 1]!++;
      } else {
        e.simNao[p.item.id] = r.sim;
        if (p.grupo === "marcos" && MARCOS_DE_INTERACAO.has(p.item.id)) {
          if (e.riscoInteracaoPorAplicacao.length === 0) e.riscoInteracaoPorAplicacao.push(0);
          if (r.sim === p.item.respostaDeRisco) e.riscoInteracaoPorAplicacao[0]!++;
        }
      }
      avancar();
      break;
    }
    case "aberta":
      if (r.tipo === "texto") {
        e.abertas[p.item.id] = r.texto;
        falasParaSemaforo.push({ falante: p.item.para === "jovem" ? "jovem" : "adulto", texto: r.texto });
      }
      avancar();
      break;
    case "nomeacao": {
      if (r.tipo === "producao") {
        e.producoes.push({ palavra: p.estimulo.palavra, alvo: p.estimulo.alvo, produzido: r.produzido, confianca: r.confianca, contexto: r.contexto, dia: e.dia });
        avancar();
      } else if (r.tipo === "sem_resposta" || (r.tipo === "texto" && !r.texto.trim())) {
        if (e.tentativaNomeacao < 2) e.tentativaNomeacao++;
        else avancar(); // não nomeou nem imitou: segue sem cobrar
      } else if (r.tipo === "texto") {
        // só transcrição comum (sem ouvido clínico): conta que respondeu, mas não julga a pronúncia
        e.producoes.push({ palavra: p.estimulo.palavra, alvo: p.estimulo.alvo, produzido: "", confianca: 0, contexto: e.tentativaNomeacao === 0 ? "espontanea" : e.tentativaNomeacao === 1 ? "pista" : "imitacao", dia: e.dia });
        avancar();
      }
      break;
    }
    case "estimulabilidade": {
      const reg = (e.estimulabilidade[p.som] ??= { acertos: 0, tentativas: 0 });
      if (r.tipo === "producao" && r.confianca >= LIMIAR_CONFIANCA) {
        reg.tentativas++;
        if (r.produzido.includes(p.som)) reg.acertos++;
      }
      avancar();
      break;
    }
    case "comando": {
      // a resposta do jovem é comparada com as respostas aceitas (palavra-chave);
      // o adulto pode corrigir por sim/não quando a transcrição falhar
      if (r.tipo === "texto") e.comandos[p.comando.id] = respostaAceita(r.texto, p.comando.aceitas);
      else if (r.tipo === "sim_nao") e.comandos[p.comando.id] = r.sim;
      else if (r.tipo === "sem_resposta") e.comandos[p.comando.id] = false;
      else break;
      avancar();
      // interrompe a prova depois de 2 erros seguidos no mesmo nível
      const doNivel = COMANDOS.filter((c) => c.nivel === p.comando.nivel && e.comandos[c.id] !== undefined);
      const ultimos = doNivel.slice(-2);
      if (ultimos.length === 2 && ultimos.every((c) => e.comandos[c.id] === false)) {
        while (passoAtual(e)?.tipo === "comando") e.indice++;
      }
      break;
    }
    case "discriminacao":
      if (r.tipo === "escolha") {
        e.discriminacao.tentativas++;
        if (normalizar(r.palavra) === normalizar(p.par.falada)) e.discriminacao.acertos++;
      }
      avancar();
      break;
    case "medida_audio":
      if (r.tipo === "medida") e.medidas[p.medida] = { valor: r.valor, confianca: r.confianca };
      avancar();
      break;
    case "amostra":
      if (r.tipo === "amostra") {
        e.amostra.push(...r.enunciados);
        falasParaSemaforo.push(...r.enunciados.map((x) => ({ falante: x.falante === "crianca" ? ("jovem" as const) : ("adulto" as const), texto: x.texto })));
      }
      avancar();
      break;
    case "consciencia":
      if (r.tipo === "texto") {
        const n = normalizar(r.texto);
        const numeros: Record<string, string> = { um: "1", uma: "1", dois: "2", duas: "2", tres: "3", quatro: "4", cinco: "5" };
        const resp = numeros[n] ?? n;
        e.consciencia[p.item.id] = resp.split(" ").includes(p.item.resposta);
      }
      avancar();
      break;
  }
  if (diaConcluido(e) && !e.diasConcluidos.includes(e.dia)) e.diasConcluidos.push(e.dia);
  return { estado: e, falasParaSemaforo };
}

/** Compara a resposta livre com as aceitas (normalizadas; prefixo conta, para flexões). */
export function respostaAceita(texto: string, aceitas: string[]): boolean {
  const t = ` ${normalizar(texto)} `;
  return aceitas.some((a) => {
    const alvo = normalizar(a);
    if (alvo.includes(" ")) return t.includes(` ${alvo}`);
    return t.split(" ").some((w) => w === alvo || (alvo.length >= 4 && w.startsWith(alvo)));
  });
}
