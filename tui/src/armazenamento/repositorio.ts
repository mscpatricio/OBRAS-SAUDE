/**
 * Repositório. Em desenvolvimento grava em memória (e opcionalmente num
 * arquivo JSON local). Em produção, a mesma interface vai para o Supabase
 * (ver supabase/migrations). Nada de áudio ou vídeo é guardado aqui.
 */
import { readFileSync, writeFileSync, mkdirSync, existsSync } from "node:fs";
import { dirname } from "node:path";
import { randomUUID, randomBytes, createHash, timingSafeEqual } from "node:crypto";
import type { Alerta, RespostasSemaforo } from "../clinica/semaforo.js";
import type { Plano } from "../clinica/plano.js";
import type { Decisao } from "../clinica/decisao.js";
import type { EstadoAvaliacao } from "../avaliacao/protocolo.js";
import type { MetricasDaConsulta } from "../metricas/consulta.js";
import type { Consolidacao } from "../avaliacao/consolidacao.js";

export interface RegistroAvaliacao {
  id: string;
  criancaId: string;
  inicio: string;
  atualizadoEm: string;
  estado: EstadoAvaliacao;
  /** Preenchida quando os três dias terminam. */
  consolidacao?: Consolidacao;
}

export interface Crianca {
  id: string;
  apelido: string;
  nascimento: string; // AAAA-MM
  falar: string;
  linguasDaCasa: string[];
  /** Cidade e estado como a família disse; serve para a rede do município. */
  municipio?: string;
  criadoEm: string;
}

export interface Cuidador {
  id: string;
  criancaId: string;
  nome: string;
  relacao: string;
  /** Opcional: só para a retaguarda ligar em caso de sinal de perigo. */
  telefone?: string;
}

export type TipoConsentimento =
  | "uso_do_servico"
  | "assentimento_do_jovem"
  /** O termo lido incluía o aviso a um profissional da rede em sinal vermelho. */
  | "aviso_a_rede"
  | "camera_na_consulta"
  | "guardar_trechos_de_video"
  | "corpus_de_pesquisa";

export interface Consentimento {
  id: string;
  criancaId: string;
  cuidadorId: string;
  tipo: TipoConsentimento;
  concedido: boolean;
  /** Frase lida e resposta transcrita: o consentimento é por voz. */
  textoLido: string;
  respostaTranscrita: string;
  em: string;
  revogadoEm?: string;
}

export interface Tentativa {
  id: string;
  sessaoId: string;
  alvoId: string;
  estimulo: string;
  degrau: string;
  pista: string;
  ouvido?: { produzido: string; confianca: number };
  visao?: { observacao: string; confianca: number };
  julgamento: "certo" | "aproximado" | "diferente" | "nao_julgado";
  em: string;
}

export interface Sessao {
  id: string;
  criancaId: string;
  data: string; // AAAA-MM-DD
  inicio: string;
  fim?: string;
  minutosAtivos: number;
  diaDeMedir: boolean;
  estado: "aberta" | "encerrada" | "interrompida";
  resumo?: string;
  semaforoDoDia?: RespostasSemaforo;
  /** Latência e custo (aceite da Fase 1). */
  metricas?: MetricasDaConsulta;
}

export interface TarefaCasa {
  id: string;
  criancaId: string;
  sessaoId: string;
  fichaId: string;
  instrucao: string;
  data: string;
  feita?: boolean;
  comentario?: string;
}

export interface RegistroAlerta extends Alerta {
  id: string;
  criancaId: string;
  em: string;
  resolvido: boolean;
  /** Presente quando o alerta foi para a retaguarda humana do município. */
  retaguarda?: {
    estado: EstadoRetaguarda;
    acoes: Array<{ em: string; acao: AcaoRetaguarda; profissional: string; nota?: string }>;
  };
}

export type EstadoRetaguarda = "aguardando" | "em_contato" | "concluido";
export type AcaoRetaguarda = "contato_feito" | "sem_contato" | "concluido";

export interface Auditoria {
  em: string;
  criancaId?: string;
  sessaoId?: string;
  tipo: string;
  detalhe: unknown;
}

interface Banco {
  criancas: Crianca[];
  cuidadores: Cuidador[];
  consentimentos: Consentimento[];
  sessoes: Sessao[];
  tentativas: Tentativa[];
  tarefas: TarefaCasa[];
  alertas: RegistroAlerta[];
  planos: Array<Plano & { id: string; criancaId: string; em: string }>;
  decisoes: Array<Decisao & { id: string; criancaId: string; em: string }>;
  auditoria: Auditoria[];
  avaliacoes: RegistroAvaliacao[];
  interacoesPonto: RegistroPonto[];
  /** Só o resumo (SHA-256) da chave de cada aparelho; a chave fica no aparelho. */
  chavesDeAparelho: Array<{ criancaId: string; resumo: string; criadaEm: string }>;
}

export interface RegistroPonto {
  id: string;
  criancaId: string;
  em: string;
  resumo: unknown;
}

const vazio = (): Banco => ({
  criancas: [], cuidadores: [], consentimentos: [], sessoes: [], tentativas: [],
  tarefas: [], alertas: [], planos: [], decisoes: [], auditoria: [], avaliacoes: [], interacoesPonto: [], chavesDeAparelho: [],
});

const resumoDaChave = (chave: string) => createHash("sha256").update(chave).digest("hex");

export class Repositorio {
  private db: Banco;
  constructor(private readonly arquivo?: string) {
    // arquivos antigos podem não ter coleções novas
    this.db = { ...vazio(), ...(arquivo && existsSync(arquivo) ? (JSON.parse(readFileSync(arquivo, "utf8")) as Partial<Banco>) : {}) };
  }

  private salvar() {
    if (!this.arquivo) return;
    mkdirSync(dirname(this.arquivo), { recursive: true });
    writeFileSync(this.arquivo, JSON.stringify(this.db, null, 2));
  }

  static id() {
    return randomUUID();
  }

  auditar(a: Omit<Auditoria, "em">) {
    this.db.auditoria.push({ em: new Date().toISOString(), ...a });
    this.salvar();
  }

  /** Registros de auditoria de um jovem (somente leitura). */
  auditoriaDe(criancaId: string): Auditoria[] {
    return structuredClone(this.db.auditoria.filter((a) => a.criancaId === criancaId));
  }

  criarCrianca(c: Omit<Crianca, "id" | "criadoEm">): Crianca {
    const nova = { ...c, id: Repositorio.id(), criadoEm: new Date().toISOString() };
    this.db.criancas.push(nova);
    this.salvar();
    return nova;
  }
  /**
   * Somente leitura, para indicadores agregados (painel do gestor). Quem usa
   * não pode devolver nada que identifique uma pessoa.
   */
  dadosAgregaveis() {
    const { criancas, sessoes, tentativas, tarefas, alertas, decisoes, avaliacoes } = this.db;
    return structuredClone({ criancas, sessoes, tentativas, tarefas, alertas, decisoes, avaliacoes });
  }
  crianca(id: string) {
    return this.db.criancas.find((c) => c.id === id);
  }
  criarCuidador(c: Omit<Cuidador, "id">): Cuidador {
    const novo = { ...c, id: Repositorio.id() };
    this.db.cuidadores.push(novo);
    this.salvar();
    return novo;
  }
  atualizarCuidador(id: string, p: Partial<Omit<Cuidador, "id" | "criancaId">>) {
    const c = this.db.cuidadores.find((x) => x.id === id);
    if (c) Object.assign(c, p);
    this.salvar();
  }
  cuidadores(criancaId: string) {
    return this.db.cuidadores.filter((c) => c.criancaId === criancaId);
  }

  registrarConsentimento(c: Omit<Consentimento, "id" | "em">): Consentimento {
    const novo = { ...c, id: Repositorio.id(), em: new Date().toISOString() };
    this.db.consentimentos.push(novo);
    this.salvar();
    return novo;
  }
  temConsentimento(criancaId: string, tipo: TipoConsentimento): boolean {
    const ultimo = [...this.db.consentimentos].reverse().find((c) => c.criancaId === criancaId && c.tipo === tipo);
    return !!ultimo && ultimo.concedido && !ultimo.revogadoEm;
  }

  /**
   * Chave do aparelho da família: emitida no cadastro, guardada só no
   * celular. Sem ela, nenhum pedido sobre o jovem é aceito.
   */
  emitirChaveDeAparelho(criancaId: string): string {
    const chave = randomBytes(32).toString("base64url");
    this.db.chavesDeAparelho.push({ criancaId, resumo: resumoDaChave(chave), criadaEm: new Date().toISOString() });
    this.auditar({ criancaId, tipo: "chave_de_aparelho_emitida", detalhe: {} });
    return chave;
  }
  aparelhoAutorizado(criancaId: string, chave: unknown): boolean {
    if (typeof chave !== "string" || chave.length < 20 || chave.length > 100) return false;
    const r = Buffer.from(resumoDaChave(chave), "hex");
    return this.db.chavesDeAparelho.some((c) => c.criancaId === criancaId && timingSafeEqual(Buffer.from(c.resumo, "hex"), r));
  }

  /** Revoga o consentimento vigente (LGPD art. 8º, § 5º). Devolve false se não havia. */
  revogarConsentimento(criancaId: string, tipo: TipoConsentimento): boolean {
    const ultimo = [...this.db.consentimentos].reverse().find((c) => c.criancaId === criancaId && c.tipo === tipo);
    if (!ultimo || !ultimo.concedido || ultimo.revogadoEm) return false;
    ultimo.revogadoEm = new Date().toISOString();
    this.auditar({ criancaId, tipo: "consentimento_revogado", detalhe: { tipo } });
    return true;
  }
  consentimentos(criancaId: string) {
    return this.db.consentimentos.filter((c) => c.criancaId === criancaId);
  }

  /**
   * Tudo o que existe sobre um jovem, para entregar à família (LGPD art. 18, II e V).
   * Nada de áudio ou vídeo: o sistema não guarda.
   */
  exportarDadosDoJovem(criancaId: string) {
    const crianca = this.crianca(criancaId);
    if (!crianca) return undefined;
    const sessoes = this.db.sessoes.filter((s) => s.criancaId === criancaId);
    const ids = new Set(sessoes.map((s) => s.id));
    const doJovem = <T extends { criancaId?: string }>(xs: T[]) => xs.filter((x) => x.criancaId === criancaId);
    return structuredClone({
      crianca,
      cuidadores: doJovem(this.db.cuidadores),
      consentimentos: doJovem(this.db.consentimentos),
      avaliacoes: doJovem(this.db.avaliacoes),
      planos: doJovem(this.db.planos),
      decisoes: doJovem(this.db.decisoes),
      sessoes,
      tentativas: this.db.tentativas.filter((t) => ids.has(t.sessaoId)),
      tarefas: doJovem(this.db.tarefas),
      alertas: doJovem(this.db.alertas),
      interacoesPonto: doJovem(this.db.interacoesPonto),
      registrosDeUso: doJovem(this.db.auditoria),
    });
  }

  /**
   * Elimina tudo sobre um jovem (LGPD art. 18, VI). Fica só um registro sem
   * identificação de que houve uma eliminação a pedido, com a data.
   */
  eliminarDadosDoJovem(criancaId: string): number {
    const sessoes = new Set(this.db.sessoes.filter((s) => s.criancaId === criancaId).map((s) => s.id));
    let removidos = 0;
    const fora = <T>(xs: T[], cond: (x: T) => boolean) => {
      const ficam = xs.filter((x) => !cond(x));
      removidos += xs.length - ficam.length;
      return ficam;
    };
    const doJovem = (x: { criancaId?: string }) => x.criancaId === criancaId;
    const db = this.db;
    db.tentativas = fora(db.tentativas, (t) => sessoes.has(t.sessaoId));
    db.criancas = fora(db.criancas, (c) => c.id === criancaId);
    db.cuidadores = fora(db.cuidadores, doJovem);
    db.consentimentos = fora(db.consentimentos, doJovem);
    db.sessoes = fora(db.sessoes, doJovem);
    db.tarefas = fora(db.tarefas, doJovem);
    db.alertas = fora(db.alertas, doJovem);
    db.planos = fora(db.planos, doJovem);
    db.decisoes = fora(db.decisoes, doJovem);
    db.avaliacoes = fora(db.avaliacoes, doJovem);
    db.interacoesPonto = fora(db.interacoesPonto, doJovem);
    db.auditoria = fora(db.auditoria, doJovem);
    db.chavesDeAparelho = fora(db.chavesDeAparelho, doJovem);
    if (removidos) db.auditoria.push({ em: new Date().toISOString(), tipo: "eliminacao_a_pedido", detalhe: { registros: removidos } });
    this.salvar();
    return removidos;
  }

  /**
   * Prazos de guarda. Registros de uso mais antigos que `auditoriaDias`
   * ficam só com tipo e data (o detalhe pode ter trechos de fala).
   * Jovens sem nenhuma atividade há `inatividadeDias` são eliminados;
   * sem esse prazo configurado, ninguém é eliminado automaticamente.
   */
  aplicarRetencao(hoje: Date, prazos: { auditoriaDias: number; inatividadeDias?: number }) {
    const dia = 86_400_000;
    const corte = hoje.getTime() - prazos.auditoriaDias * dia;
    let detalhesApagados = 0;
    for (const a of this.db.auditoria) {
      if (a.detalhe !== null && Date.parse(a.em) < corte && a.tipo !== "eliminacao_a_pedido" && a.tipo !== "retencao") {
        a.detalhe = null;
        detalhesApagados++;
      }
    }
    const eliminados: string[] = [];
    if (prazos.inatividadeDias !== undefined) {
      const limite = hoje.getTime() - prazos.inatividadeDias * dia;
      for (const c of [...this.db.criancas]) {
        const datas = [c.criadoEm, ...this.db.sessoes.filter((x) => x.criancaId === c.id).map((x) => x.inicio)].map((d) => Date.parse(d));
        if (Math.max(...datas) < limite) {
          this.eliminarDadosDoJovem(c.id);
          eliminados.push(c.id);
        }
      }
    }
    if (detalhesApagados || eliminados.length) {
      this.db.auditoria.push({ em: hoje.toISOString(), tipo: "retencao", detalhe: { detalhesApagados, jovensEliminados: eliminados.length } });
    }
    this.salvar();
    return { detalhesApagados, jovensEliminados: eliminados.length };
  }

  abrirSessao(s: Omit<Sessao, "id" | "inicio" | "estado" | "minutosAtivos">): Sessao {
    const nova: Sessao = { ...s, id: Repositorio.id(), inicio: new Date().toISOString(), estado: "aberta", minutosAtivos: 0 };
    this.db.sessoes.push(nova);
    this.salvar();
    return nova;
  }
  atualizarSessao(id: string, p: Partial<Sessao>) {
    const s = this.db.sessoes.find((x) => x.id === id);
    if (s) Object.assign(s, p);
    this.salvar();
  }
  sessoesNoDia(criancaId: string, data: string) {
    return this.db.sessoes.filter((s) => s.criancaId === criancaId && s.data === data && s.estado !== "aberta");
  }
  ultimaSessaoDeMedir(criancaId: string): Sessao | undefined {
    return [...this.db.sessoes].reverse().find((s) => s.criancaId === criancaId && s.diaDeMedir && s.estado === "encerrada");
  }

  registrarTentativa(t: Omit<Tentativa, "id" | "em">): Tentativa {
    const nova = { ...t, id: Repositorio.id(), em: new Date().toISOString() };
    this.db.tentativas.push(nova);
    this.salvar();
    return nova;
  }
  tentativas(sessaoId: string) {
    return this.db.tentativas.filter((t) => t.sessaoId === sessaoId);
  }

  registrarTarefa(t: Omit<TarefaCasa, "id">): TarefaCasa {
    const nova = { ...t, id: Repositorio.id() };
    this.db.tarefas.push(nova);
    this.salvar();
    return nova;
  }
  tarefasDoDia(criancaId: string, data: string) {
    return this.db.tarefas.filter((t) => t.criancaId === criancaId && t.data === data);
  }
  tarefasPendentesAntesDe(criancaId: string, data: string) {
    return this.db.tarefas.filter((t) => t.criancaId === criancaId && t.data < data && t.feita === undefined);
  }
  marcarTarefa(id: string, feita: boolean, comentario?: string) {
    const t = this.db.tarefas.find((x) => x.id === id);
    if (t) Object.assign(t, { feita, comentario });
    this.salvar();
  }

  /**
   * Retaguarda humana ligada neste servidor (o município tem quem receba).
   * Vale para todos os alertas registrados a partir daí: consulta, avaliação e Modo Ponto.
   */
  retaguardaLigada = false;

  /**
   * Guarda os alertas. Com a retaguarda ligada, os vermelhos de famílias que
   * aceitaram o aviso à rede entram na fila do profissional do município.
   */
  registrarAlertas(criancaId: string, alertas: Alerta[]) {
    const avisar = this.retaguardaLigada && this.temConsentimento(criancaId, "aviso_a_rede");
    for (const a of alertas) {
      if (this.db.alertas.some((x) => x.criancaId === criancaId && x.codigo === a.codigo && !x.resolvido)) continue;
      this.db.alertas.push({
        ...a,
        id: Repositorio.id(),
        criancaId,
        em: new Date().toISOString(),
        resolvido: false,
        ...(avisar && a.cor === "vermelho" ? { retaguarda: { estado: "aguardando" as const, acoes: [] } } : {}),
      });
    }
    this.salvar();
  }

  /** Fila da retaguarda: alertas que foram para o profissional do município. */
  alertasDaRetaguarda() {
    return structuredClone(this.db.alertas.filter((a) => a.retaguarda));
  }
  registrarAcaoDaRetaguarda(alertaId: string, acao: AcaoRetaguarda, profissional: string, nota?: string, em = new Date()) {
    const a = this.db.alertas.find((x) => x.id === alertaId && x.retaguarda);
    if (!a?.retaguarda) return false;
    a.retaguarda.acoes.push({ em: em.toISOString(), acao, profissional, ...(nota ? { nota } : {}) });
    // tentativa sem sucesso: continua aguardando contato
    a.retaguarda.estado = acao === "concluido" ? "concluido" : acao === "contato_feito" ? "em_contato" : "aguardando";
    this.auditar({ criancaId: a.criancaId, tipo: "retaguarda_acao", detalhe: { alertaId, acao } });
    return true;
  }
  alertasAtivos(criancaId: string) {
    return this.db.alertas.filter((a) => a.criancaId === criancaId && !a.resolvido);
  }

  salvarPlano(criancaId: string, p: Plano, em: Date = new Date()) {
    this.db.planos.push({ ...p, id: Repositorio.id(), criancaId, em: em.toISOString() });
    this.salvar();
  }
  /** Todos os planos, do primeiro ao atual. */
  planos(criancaId: string) {
    return this.db.planos.filter((p) => p.criancaId === criancaId);
  }
  /** Tentativas de todas as sessões do jovem. */
  tentativasDoJovem(criancaId: string) {
    const ids = new Set(this.sessoes(criancaId).map((s) => s.id));
    return this.db.tentativas.filter((t) => ids.has(t.sessaoId));
  }
  tarefasDoJovem(criancaId: string) {
    return this.db.tarefas.filter((t) => t.criancaId === criancaId);
  }
  planoAtual(criancaId: string) {
    return [...this.db.planos].reverse().find((p) => p.criancaId === criancaId);
  }
  salvarDecisao(criancaId: string, d: Decisao, em: Date = new Date()) {
    this.db.decisoes.push({ ...d, id: Repositorio.id(), criancaId, em: em.toISOString() });
    this.salvar();
  }
  decisoes(criancaId: string) {
    return this.db.decisoes.filter((d) => d.criancaId === criancaId);
  }
  sessoes(criancaId: string) {
    return this.db.sessoes.filter((s) => s.criancaId === criancaId);
  }

  /** Avaliação em andamento ou a mais recente. */
  avaliacao(criancaId: string): RegistroAvaliacao | undefined {
    return [...this.db.avaliacoes].reverse().find((a) => a.criancaId === criancaId);
  }
  salvarAvaliacao(criancaId: string, estado: EstadoAvaliacao, consolidacao?: Consolidacao): RegistroAvaliacao {
    const agora = new Date().toISOString();
    let a = this.avaliacao(criancaId);
    if (!a || a.consolidacao) {
      a = { id: Repositorio.id(), criancaId, inicio: agora, atualizadoEm: agora, estado };
      this.db.avaliacoes.push(a);
    }
    a.estado = estado;
    a.atualizadoEm = agora;
    if (consolidacao) a.consolidacao = consolidacao;
    this.salvar();
    return a;
  }

  registrarPonto(criancaId: string, resumo: unknown) {
    this.db.interacoesPonto.push({ id: Repositorio.id(), criancaId, em: new Date().toISOString(), resumo });
    this.salvar();
  }
  interacoesPonto(criancaId: string) {
    return this.db.interacoesPonto.filter((x) => x.criancaId === criancaId);
  }
}
