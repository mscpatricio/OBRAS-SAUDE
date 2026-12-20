/**
 * Consulta de avaliação (Seção 4.2): aplica o protocolo fixo em até três
 * consultas, com as mesmas travas da consulta comum (consentimento, adulto
 * presente, uma consulta por dia, semáforo antes de tudo, 30 minutos).
 *
 * O Claude NÃO aplica a prova: falas e ordem são fixas (aplicação padronizada).
 */
import { avaliarSemaforo, combinarSemaforos, PERGUNTAS_DO_SEMAFORO_DIARIO, type RespostasSemaforo, type ResultadoSemaforo } from "../clinica/semaforo.js";
import { cartaDeEncaminhamento, passaporte } from "../documentos/carta.js";
import type { Repositorio, Crianca, Sessao } from "../armazenamento/repositorio.js";
import { ErroConsulta } from "../consulta/maquina.js";
import { TRANSPARENCIA } from "../consulta/prompt.js";
import type { Enunciado } from "../clinica/linguagem.js";
import {
  novaAvaliacao, iniciarProximoDia, passoAtual, responder, falaDoPasso, diaConcluido, avaliacaoConcluida,
  type EstadoAvaliacao, type Resposta,
} from "./protocolo.js";
import { consolidar } from "./consolidacao.js";

export const MINUTOS_MAXIMOS = 30;

export type EventoAvaliacao =
  | { tipo: "fala"; texto: string; origem: "seguranca" | "roteiro" }
  | { tipo: "pergunta_sim_nao"; campo: string; texto: string }
  | { tipo: "passo"; modo: "aberta"; dia: number; progresso: number }
  | { tipo: "passo"; modo: "figura"; figura: string; palavra?: string; dia: number; progresso: number }
  | { tipo: "passo"; modo: "imitar"; silaba: string; dia: number; progresso: number }
  | { tipo: "passo"; modo: "escolha"; opcoes: Array<{ palavra: string; figura: string }>; dia: number; progresso: number }
  | { tipo: "passo"; modo: "medir_audio"; medida: "qualidade" | "tmf" | "ddk"; segundos: number; dia: number; progresso: number }
  | { tipo: "passo"; modo: "amostra"; minutos: number; dia: number; progresso: number }
  | { tipo: "passo"; modo: "responder"; dia: number; progresso: number }
  | { tipo: "perfil"; texto: string }
  | { tipo: "alerta"; cor: ResultadoSemaforo["cor"]; codigos: string[] }
  | { tipo: "documento"; nome: string; html: string }
  | { tipo: "fim"; motivo: "encerrada" | "interrompida" | "dia_da_avaliacao_concluido" | "avaliacao_concluida" };

export interface OpcoesAvaliacao {
  repo: Repositorio;
  criancaId: string;
  emitir: (e: EventoAvaliacao) => void;
  agora?: () => Date;
  /** Relógio monotônico em ms (substituível nos testes). */
  relogio?: () => number;
}

const hojeISO = (d: Date) => d.toISOString().slice(0, 10);

export function idadeEmMeses(nascimento: string, hoje: Date): number {
  const [a, m] = nascimento.split("-").map(Number);
  return (hoje.getFullYear() - (a ?? 0)) * 12 + (hoje.getMonth() + 1 - (m ?? 1));
}

/** A criança precisa de avaliação se nunca terminou uma (e não tem plano). */
export function precisaDeAvaliacao(repo: Repositorio, criancaId: string): boolean {
  const a = repo.avaliacao(criancaId);
  return !a?.consolidacao && !repo.planoAtual(criancaId);
}

export class ConsultaDeAvaliacao {
  private readonly agora: () => Date;
  private readonly relogio: () => number;
  private crianca: Crianca;
  private estado!: EstadoAvaliacao;
  private sessao?: Sessao;
  private semaforo: ResultadoSemaforo;
  private respostasDoDia: RespostasSemaforo = {};
  private perguntas: Array<{ campo: string; texto: string }> = [];
  private inicioMs = 0;
  private ultimoOuvido?: { produzido: string; confianca: number; em: number };
  private amostra?: { inicioMs: number; enunciados: Enunciado[] };
  private encerrada = false;

  constructor(private readonly o: OpcoesAvaliacao) {
    this.agora = o.agora ?? (() => new Date());
    this.relogio = o.relogio ?? (() => Date.now());
    const c = o.repo.crianca(o.criancaId);
    if (!c) throw new Error("criança não encontrada");
    this.crianca = c;
    const ativos = o.repo.alertasAtivos(c.id);
    this.semaforo = {
      ...avaliarSemaforo({}),
      alertas: ativos,
      restricoes: [...new Set(ativos.flatMap((a) => a.restricoes))],
      podeConduzirConsulta: !ativos.some((a) => a.restricoes.includes("interromper_consulta")),
    };
  }

  get estadoAtual(): EstadoAvaliacao {
    return this.estado;
  }

  /* ------------------------------ abertura ------------------------------ */
  abrir(adultoPresente: boolean) {
    const hoje = hojeISO(this.agora());
    if (!this.o.repo.temConsentimento(this.crianca.id, "uso_do_servico")) {
      throw new ErroConsulta("Antes da primeira consulta, preciso da autorização de um adulto responsável.");
    }
    if (this.o.repo.sessoesNoDia(this.crianca.id, hoje).length >= 1) {
      throw new ErroConsulta("A consulta de hoje já foi feita. Até amanhã!");
    }
    if (!this.semaforo.podeConduzirConsulta) {
      throw new ErroConsulta("Hoje não vamos fazer a consulta. Siga a orientação de segurança que eu li.");
    }
    if (!adultoPresente) throw new ErroConsulta("Preciso de um adulto junto da criança para começar.");

    const salvo = this.o.repo.avaliacao(this.crianca.id);
    this.estado = salvo && !salvo.consolidacao
      ? iniciarProximoDia(salvo.estado)
      : novaAvaliacao(idadeEmMeses(this.crianca.nascimento, this.agora()), this.crianca.falar);
    this.o.repo.salvarAvaliacao(this.crianca.id, this.estado);
    this.sessao = this.o.repo.abrirSessao({ criancaId: this.crianca.id, data: hoje, diaDeMedir: true });
    this.o.repo.auditar({ criancaId: this.crianca.id, sessaoId: this.sessao.id, tipo: "avaliacao_aberta", detalhe: { dia: this.estado.dia } });
    this.falar(TRANSPARENCIA, "roteiro");
    this.falar(
      this.estado.dia === 1
        ? "Nos primeiros três dias, eu vou conhecer como a criança fala e entende. São perguntas para o adulto e brincadeiras com figuras. Não tem certo nem errado."
        : `Hoje é o dia ${this.estado.dia} de conhecer a criança. Vamos continuar de onde paramos.`,
      "roteiro",
    );
    this.falar("Vamos arrumar o celular: apoiado e parado, na altura do rosto da criança, com a luz de frente. Desligue a televisão, se puder.", "roteiro");
  }

  preparacaoOk() {
    if (!this.estado || this.encerrada) return;
    this.inicioMs = this.relogio();
    this.falar(`Oi, ${this.crianca.apelido}! Antes de brincar, tenho três perguntas rápidas para o adulto.`, "roteiro");
    this.perguntas = PERGUNTAS_DO_SEMAFORO_DIARIO.map((p) => ({ campo: `diario:${p.campo}`, texto: p.pergunta }));
    this.proximaPergunta();
  }

  /* ------------------------------ perguntas de segurança ------------------------------ */
  private proximaPergunta(): boolean {
    const p = this.perguntas[0];
    if (!p) return false;
    this.o.emitir({ tipo: "pergunta_sim_nao", campo: p.campo, texto: p.texto });
    this.falar(p.texto, "seguranca");
    return true;
  }

  /** Sim/não: perguntas de segurança (campo "diario:*" ou "confirmar:*") ou o passo atual (campo "passo"). */
  responderPergunta(campo: string, sim: boolean) {
    if (this.encerrada) return;
    if (campo === "passo") return this.aplicar({ tipo: "sim_nao", sim });
    const idx = this.perguntas.findIndex((p) => p.campo === campo);
    if (idx < 0) return;
    this.perguntas.splice(idx, 1);
    const mapa: Record<string, keyof RespostasSemaforo> = {
      "diario:engasgoOuTosseAoComer": "engasgoOuTosseAoComer",
      "diario:perdeuHabilidade": "perdeuHabilidade",
      "diario:sofrimentoIntensoOuViolencia": "sofrimentoIntensoOuViolencia",
      "confirmar:degluticao": "engasgoOuTosseAoComer",
      "confirmar:regressao": "perdeuHabilidade",
      "confirmar:protecao": "sofrimentoIntensoOuViolencia",
      "confirmar:audicao": "naoReageASons",
      "confirmar:fluencia_com_sofrimento": "gagueiraComEsforcoOuSofrimento",
      "confirmar:estrutural_ou_motor": "fissuraOuAlteracaoEstrutural",
    };
    const chave = mapa[campo];
    if (chave) (this.respostasDoDia as Record<string, boolean>)[chave] = sim;
    if (this.aplicarSemaforo(avaliarSemaforo({ respostas: this.respostasDoDia }))) return;
    if (this.proximaPergunta()) return;
    if (this.sessao) this.o.repo.atualizarSessao(this.sessao.id, { semaforoDoDia: this.respostasDoDia });
    this.mostrarPasso();
  }

  private aplicarSemaforo(r: ResultadoSemaforo): boolean {
    if (r.cor === "verde" && r.confirmar.length === 0) return false;
    this.semaforo = combinarSemaforos(this.semaforo, r);
    if (r.alertas.length) {
      this.o.repo.registrarAlertas(this.crianca.id, r.alertas);
      this.o.repo.auditar({ criancaId: this.crianca.id, sessaoId: this.sessao?.id, tipo: "semaforo", detalhe: r });
      this.o.emitir({ tipo: "alerta", cor: r.cor, codigos: r.alertas.map((a) => a.codigo) });
      for (const a of r.alertas) this.falar(a.fala, "seguranca");
      this.documentos();
    }
    if (!this.semaforo.podeConduzirConsulta) {
      this.fechar("interrompida");
      return true;
    }
    let novas = false;
    for (const c of r.confirmar) {
      const campo = `confirmar:${c.codigo}`;
      if (!this.perguntas.some((p) => p.campo === campo)) {
        this.perguntas.push({ campo, texto: c.pergunta });
        novas = true;
      }
    }
    return novas && this.proximaPergunta();
  }

  /* ------------------------------ entradas da prova ------------------------------ */
  receberOuvido(l: { produzido: string; confianca: number }) {
    this.ultimoOuvido = { ...l, em: this.relogio() };
  }

  receberFala(f: { falante: "adulto" | "crianca" | "desconhecido"; texto: string; confianca: number }) {
    if (this.encerrada || !this.estado) return;
    // 1. fala de adulto (ou de quem não se sabe) passa primeiro pelo semáforo
    if (f.falante !== "crianca" && this.aplicarSemaforo(avaliarSemaforo({ falasDoAdulto: [f.texto] }))) return;
    if (this.perguntas.length) return; // há pergunta de segurança pendente: espera a resposta
    // 2. amostra de brincadeira: só acumula
    if (this.amostra) {
      const ini = (this.relogio() - this.amostra.inicioMs) / 1000;
      const dur = Math.max(0.5, f.texto.split(/\s+/).length * 0.4);
      this.amostra.enunciados.push({ falante: f.falante === "crianca" ? "crianca" : "adulto", texto: f.texto, inicioSeg: ini, fimSeg: ini + dur, confianca: f.confianca });
      return;
    }
    const p = passoAtual(this.estado);
    if (!p) return;
    if (p.tipo === "aberta" && f.falante !== "crianca") return this.aplicar({ tipo: "texto", texto: f.texto });
    if (f.falante !== "crianca") return;
    if (p.tipo === "consciencia") return this.aplicar({ tipo: "texto", texto: f.texto });
    if (p.tipo === "nomeacao" || p.tipo === "estimulabilidade") {
      // só há julgamento de pronúncia com o ouvido clínico (canal B), recente e da mesma fala
      const o = this.ultimoOuvido && this.relogio() - this.ultimoOuvido.em < 5000 ? this.ultimoOuvido : undefined;
      this.ultimoOuvido = undefined;
      const contexto = p.tipo === "estimulabilidade" ? "imitacao" : this.estado.tentativaNomeacao === 0 ? "espontanea" : this.estado.tentativaNomeacao === 1 ? "pista" : "imitacao";
      if (o) return this.aplicar({ tipo: "producao", produzido: o.produzido, confianca: o.confianca, contexto });
      return this.aplicar(p.tipo === "nomeacao" ? { tipo: "texto", texto: f.texto } : { tipo: "sem_resposta" });
    }
  }

  receberEscolha(palavra: string) {
    this.aplicar({ tipo: "escolha", palavra });
  }
  receberMedida(valor: number, confianca: number) {
    this.aplicar({ tipo: "medida", valor, confianca });
  }
  semResposta() {
    this.aplicar({ tipo: "sem_resposta" });
  }
  fimDaAmostra() {
    if (!this.amostra) return;
    const enunciados = this.amostra.enunciados;
    this.amostra = undefined;
    this.aplicar({ tipo: "amostra", enunciados });
  }
  /** Criança cansada: para por hoje e continua amanhã do mesmo ponto. */
  pararPorHoje() {
    if (this.encerrada) return;
    this.falar("Tudo bem, paramos por hoje. Amanhã a gente continua de onde parou.", "roteiro");
    this.fechar("encerrada");
  }

  /* ------------------------------ motor ------------------------------ */
  private aplicar(r: Resposta) {
    if (this.encerrada || !this.estado || this.perguntas.length) return;
    const antes = passoAtual(this.estado);
    const res = responder(this.estado, r);
    this.estado = res.estado;
    this.o.repo.salvarAvaliacao(this.crianca.id, this.estado);
    // resposta de risco a item ligado ao semáforo vale na hora, não só no fim da avaliação
    if (antes?.tipo === "sim_nao" && r.tipo === "sim_nao" && antes.item.campoSemaforo && r.sim === antes.item.respostaDeRisco) {
      (this.respostasDoDia as Record<string, boolean>)[antes.item.campoSemaforo] = true;
      if (this.aplicarSemaforo(avaliarSemaforo({ respostas: this.respostasDoDia }))) return;
    }
    if (antes?.tipo === "sim_nao" && r.tipo === "sim_nao" && r.sim && antes.item.id === "A06") {
      if (this.aplicarSemaforo(avaliarSemaforo({ respostas: { ...this.respostasDoDia, rouquidaoSemanas: 3 } }))) return;
    }
    if (res.falasParaSemaforo.length && this.aplicarSemaforo(avaliarSemaforo({ falasDoAdulto: res.falasParaSemaforo }))) return;
    if (this.perguntas.length) return; // confirmação pendente; o passo segue depois
    this.mostrarPasso();
  }

  private minutos(): number {
    return (this.relogio() - this.inicioMs) / 60_000;
  }

  private mostrarPasso() {
    if (this.encerrada) return;
    if (diaConcluido(this.estado)) return this.concluirDia();
    if (this.minutos() >= MINUTOS_MAXIMOS) {
      this.falar("Chegamos aos trinta minutos. Amanhã a gente continua de onde parou.", "roteiro");
      return this.fechar("encerrada");
    }
    const p = passoAtual(this.estado)!;
    const base = { dia: this.estado.dia, progresso: Math.round((this.estado.indice / this.estado.passos.length) * 100) / 100 };
    const fala = falaDoPasso(this.estado, this.crianca.apelido);
    switch (p.tipo) {
      case "sim_nao":
      case "comando":
        this.o.emitir({ tipo: "pergunta_sim_nao", campo: "passo", texto: fala });
        break;
      case "aberta":
        this.o.emitir({ tipo: "passo", modo: "aberta", ...base });
        break;
      case "nomeacao":
        // a palavra escrita só aparece na terceira tentativa (modelo), para o adulto ler junto
        this.o.emitir({ tipo: "passo", modo: "figura", figura: p.estimulo.figura, ...(this.estado.tentativaNomeacao >= 2 ? { palavra: p.estimulo.palavra } : {}), ...base });
        break;
      case "estimulabilidade":
        this.o.emitir({ tipo: "passo", modo: "imitar", silaba: p.silaba, ...base });
        break;
      case "discriminacao": {
        const opcoes = [...p.par.opcoes];
        if (this.estado.indice % 2) opcoes.reverse(); // posição da resposta varia
        this.o.emitir({ tipo: "passo", modo: "escolha", opcoes, ...base });
        break;
      }
      case "medida_audio":
        this.o.emitir({ tipo: "passo", modo: "medir_audio", medida: p.medida, segundos: p.medida === "qualidade" ? 3 : p.medida === "tmf" ? 15 : 6, ...base });
        break;
      case "amostra":
        this.amostra = { inicioMs: this.relogio(), enunciados: [] };
        this.o.emitir({ tipo: "passo", modo: "amostra", minutos: p.minutos, ...base });
        break;
      case "consciencia":
        this.o.emitir({ tipo: "passo", modo: "responder", ...base });
        break;
    }
    this.falar(fala, "roteiro");
  }

  private concluirDia() {
    if (!avaliacaoConcluida(this.estado)) {
      this.falar(`Terminamos o dia ${this.estado.dia}. Obrigado! Amanhã a gente continua com outras brincadeiras.`, "roteiro");
      return this.fechar("dia_da_avaliacao_concluido");
    }
    const c = consolidar(this.estado, this.crianca.apelido);
    this.o.repo.salvarAvaliacao(this.crianca.id, this.estado, c);
    this.o.repo.salvarPlano(this.crianca.id, c.plano);
    this.o.repo.auditar({ criancaId: this.crianca.id, sessaoId: this.sessao?.id, tipo: "avaliacao_consolidada", detalhe: { hipoteses: c.hipoteses, repetir: c.repetir, regras: c.regrasVersao } });
    if (c.semaforo.alertas.length) {
      this.o.repo.registrarAlertas(this.crianca.id, c.semaforo.alertas);
      this.o.emitir({ tipo: "alerta", cor: c.semaforo.cor, codigos: c.semaforo.alertas.map((a) => a.codigo) });
      for (const a of c.semaforo.alertas) this.falar(a.fala, "seguranca");
    }
    this.o.emitir({ tipo: "perfil", texto: c.textoFamilia });
    this.falar(c.textoFamilia, "roteiro");
    this.documentos();
    this.fechar("avaliacao_concluida");
  }

  private documentos() {
    const dados = {
      crianca: this.crianca,
      alertas: this.o.repo.alertasAtivos(this.crianca.id),
      plano: this.o.repo.planoAtual(this.crianca.id),
      decisao: this.o.repo.decisoes(this.crianca.id).at(-1),
      sessoes: this.o.repo.sessoes(this.crianca.id),
    };
    if (dados.alertas.length) this.o.emitir({ tipo: "documento", nome: "Carta de Encaminhamento", html: cartaDeEncaminhamento(dados) });
    this.o.emitir({ tipo: "documento", nome: "Passaporte da Criança", html: passaporte(dados) });
  }

  private falar(texto: string, origem: "seguranca" | "roteiro") {
    if (texto) this.o.emitir({ tipo: "fala", texto, origem });
  }

  private fechar(motivo: EventoAvaliacao extends infer E ? (E extends { tipo: "fim"; motivo: infer M } ? M : never) : never) {
    if (this.encerrada) return;
    this.encerrada = true;
    if (this.sessao) {
      this.o.repo.atualizarSessao(this.sessao.id, {
        estado: motivo === "interrompida" ? "interrompida" : "encerrada",
        fim: this.agora().toISOString(),
        minutosAtivos: Math.round(this.inicioMs ? this.minutos() : 0),
        resumo: `avaliação, dia ${this.estado?.dia ?? 1}`,
      });
    }
    this.o.emitir({ tipo: "fim", motivo });
  }
}
