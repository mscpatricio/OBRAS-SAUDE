/**
 * Orquestrador da consulta (Seção 10).
 *
 * Ordem fixa a cada fala recebida:
 *   1. semáforo determinístico (sem IA) sobre a fala do adulto;
 *   2. vermelho → interrompe e lê a fala fixa; confirmação pendente → faz a pergunta fixa;
 *   3. só então o Claude conduz, com o relógio e as restrições injetados;
 *   4. toda frase do Claude passa pelo filtro de saída antes de virar voz.
 */
import Anthropic from "@anthropic-ai/sdk";
import { avaliarSemaforo, combinarSemaforos, PERGUNTAS_DO_SEMAFORO_DIARIO, registrarRespostaFixa, entradaDaFala, personalizar, type ResultadoSemaforo, type RespostasSemaforo } from "../clinica/semaforo.js";
import { LIMIAR_CONFIANCA } from "../clinica/fonologia.js";
import { buscarFichas, FICHAS } from "../receituario/fichas.js";
import { cartaDeEncaminhamento, passaporte } from "../documentos/carta.js";
import { Repositorio, type Crianca, type Sessao } from "../armazenamento/repositorio.js";
import * as M from "./maquina.js";
import { verificarAcesso } from "./acesso.js";
import { idadeEmMeses } from "../clinica/faixa.js";
import { reavaliarSeFimDeCiclo } from "../reavaliacao/reavaliar.js";
import { FiltroIncremental } from "./filtroSaida.js";
import { PROMPT_SISTEMA, TRANSPARENCIA } from "./prompt.js";
import { MedidorDaConsulta } from "../metricas/consulta.js";
import { lerPresenca, FALA_PAUSA, FALA_ESPERANDO, FALA_RETOMADA } from "./presenca.js";
import { definicoesDeFerramentas, ESQUEMAS, type NomeFerramenta } from "./ferramentas.js";

export type EventoSaida =
  | { tipo: "fala"; texto: string; origem: "tui" | "seguranca" | "roteiro" }
  | { tipo: "estado"; etapa: M.Etapa; minuto: number; modo: M.Estado["modo"] }
  | { tipo: "pergunta_sim_nao"; campo: string; texto: string }
  | { tipo: "modelo_de_boca"; som: string }
  | { tipo: "espelho"; ligar: boolean }
  | { tipo: "cartao_tarefa"; fichaId: string; titulo: string; passos: string[]; instrucao: string }
  | { tipo: "documento"; nome: string; html: string }
  | { tipo: "decisao"; decisao: string; texto: string }
  | { tipo: "pausa"; ativa: boolean; motivo: "adulto_ausente" }
  | { tipo: "alerta"; cor: ResultadoSemaforo["cor"]; codigos: string[] }
  | { tipo: "fim"; motivo: "encerrada" | "interrompida" };

export interface EntradaFala {
  falante: "adulto" | "crianca" | "desconhecido";
  texto: string;
  confianca: number;
}

export interface LeituraOuvido {
  produzido: string;
  alvo?: string;
  confianca: number;
}

export interface LeituraVisao {
  labiosArredondados?: number;
  labiosFechados?: number;
  aberturaMandibula?: number;
  simetria?: number;
  linguaVisivel?: boolean;
  confianca: number;
  /** JPEG base64 do rosto recortado, fundo desfocado. Só com consentimento de câmera. */
  quadroJpegBase64?: string;
}

export interface OpcoesOrquestrador {
  repo: Repositorio;
  criancaId: string;
  emitir: (e: EventoSaida) => void;
  /** null = modo sem modelo (testes e demonstração offline). */
  cliente: Anthropic | null;
  modelo?: string;
  esforco?: "low" | "medium" | "high";
  incluirFichasNaoRevisadas?: boolean;
  agora?: () => Date;
}

const hojeISO = (d: Date) => d.toISOString().slice(0, 10);



export class Consulta {
  private readonly o: Required<Omit<OpcoesOrquestrador, "cliente">> & { cliente: Anthropic | null };
  private crianca: Crianca;
  private idadeMeses: number;
  private estado?: M.Estado;
  private sessao?: Sessao;
  private semaforo: ResultadoSemaforo;
  private respostasDoDia: RespostasSemaforo = {};
  private perguntasPendentes: Array<{ campo: string; texto: string }> = [];
  private mensagens: Anthropic.Beta.BetaMessageParam[] = [];
  private ultimoOuvido?: LeituraOuvido;
  private ultimaVisao?: LeituraVisao;
  private relogio = { ativoDesde: 0, pausado: true };
  private tarefasHoje = 0;
  private ocupado: Promise<void> = Promise.resolve();
  private semAdulto = false;
  private conversaIniciada = false;
  private medidor: MedidorDaConsulta;

  constructor(opcoes: OpcoesOrquestrador) {
    this.o = {
      modelo: process.env.TUI_MODELO ?? "claude-opus-5-5",
      esforco: (process.env.TUI_ESFORCO as "low" | "medium" | "high" | undefined) ?? "low",
      incluirFichasNaoRevisadas: process.env.TUI_MODO_PESQUISA === "1",
      agora: () => new Date(),
      ...opcoes,
    };
    this.medidor = new MedidorDaConsulta(this.o.modelo);
    const c = this.o.repo.crianca(this.o.criancaId);
    if (!c) throw new Error("criança não encontrada");
    this.crianca = c;
    this.idadeMeses = idadeEmMeses(c.nascimento, this.o.agora());
    // alertas já ativos entram no semáforo do dia
    const ativos = this.o.repo.alertasAtivos(c.id);
    this.semaforo = {
      ...avaliarSemaforo({}),
      alertas: ativos,
      restricoes: [...new Set(ativos.flatMap((a) => a.restricoes))],
      cor: ativos.some((a) => a.cor === "vermelho") ? "vermelho" : ativos.length ? "amarelo" : "verde",
      podeConduzirConsulta: !ativos.some((a) => a.restricoes.includes("interromper_consulta")),
    };
  }

  get etapa(): M.Etapa | undefined {
    return this.estado?.etapa;
  }

  /* ------------------------------ abertura ------------------------------ */

  /** Abre a consulta. Lança M.ErroConsulta com a frase para a família. */
  abrir(adultoConfirmado: boolean) {
    const hoje = hojeISO(this.o.agora());
    verificarAcesso(this.o.repo, this.crianca, this.o.agora());
    const ultima = this.o.repo.ultimaSessaoDeMedir(this.crianca.id);
    const dias = ultima ? Math.floor((Date.parse(hoje) - Date.parse(ultima.data)) / 86_400_000) : null;
    const diaDeMedir = M.ehDiaDeMedir(dias);
    this.estado = M.iniciar({
      idadeMeses: this.idadeMeses,
      diaDeMedir,
      consultasHoje: this.o.repo.sessoesNoDia(this.crianca.id, hoje).length,
      adultoConfirmado,
      semaforoPermite: this.semaforo.podeConduzirConsulta,
    });
    this.sessao = this.o.repo.abrirSessao({ criancaId: this.crianca.id, data: hoje, diaDeMedir });
    this.o.repo.auditar({ criancaId: this.crianca.id, sessaoId: this.sessao.id, tipo: "consulta_aberta", detalhe: { diaDeMedir } });
    this.falar(`${TRANSPARENCIA}`, "roteiro");
    // fim de ciclo de 4 semanas: a decisão (regras fixas) vem antes da consulta
    const reav = reavaliarSeFimDeCiclo(this.o.repo, this.crianca.id, this.o.agora());
    if (reav) {
      this.o.emitir({ tipo: "decisao", decisao: reav.decisao.tipo, texto: reav.textoFamilia });
      this.falar(reav.textoFamilia, "roteiro");
      if (reav.gerarCarta) this.gerarDocumentos();
    }
    this.falar("Vamos arrumar o celular: apoiado e parado, na altura do rosto, com a luz de frente. Desligue a televisão, se puder.", "roteiro");
  }

  /** O cliente conferiu enquadramento, luz e ruído. */
  preparacaoOk() {
    if (!this.estado) return;
    this.estado = M.preparacaoConcluida(this.estado);
    this.relogio = { ativoDesde: Date.now(), pausado: false };
    this.emitirEstado();
    this.falar(`Oi, ${this.crianca.apelido}! Que bom te ver. Antes de começar, tenho três perguntas rápidas para o adulto.`, "roteiro");
    this.perguntasPendentes = PERGUNTAS_DO_SEMAFORO_DIARIO.map((p) => ({ campo: p.campo, texto: p.pergunta }));
    this.proximaPergunta();
  }

  private proximaPergunta() {
    const p = this.perguntasPendentes[0];
    if (p) {
      this.o.emitir({ tipo: "pergunta_sim_nao", campo: p.campo, texto: personalizar(p.texto, this.crianca.apelido) });
      this.falar(p.texto, "seguranca");
    }
  }

  /** Resposta sim/não a uma pergunta fixa (semáforo diário ou confirmação). */
  async responderPergunta(campo: string, sim: boolean) {
    const idx = this.perguntasPendentes.findIndex((p) => p.campo === campo);
    if (idx < 0) return;
    this.perguntasPendentes.splice(idx, 1);
    registrarRespostaFixa(this.respostasDoDia, campo, sim);
    if (campo === "confirmar:desenvolvimento_global" && sim) {
      // sinal confirmado: conta como um item de risco nesta aplicação (repetir em outro dia)
      this.o.repo.auditar({ criancaId: this.crianca.id, tipo: "sinal_desenvolvimento", detalhe: { campo } });
    }
    const r = avaliarSemaforo({ respostas: this.respostasDoDia });
    if (this.aplicarSemaforo(r)) return;
    if (this.perguntasPendentes.length) return this.proximaPergunta();
    if (!this.conversaIniciada) {
      this.conversaIniciada = true;
      if (this.sessao) this.o.repo.atualizarSessao(this.sessao.id, { semaforoDoDia: this.respostasDoDia });
      await this.turnoDoModelo(this.contextoInicial());
      return;
    }
    // Confirmação no meio da consulta: o modelo só fica sabendo que a pergunta fixa foi feita.
    await this.turnoDoModelo(`<resposta_fixa pergunta="${campo}" resposta="${sim ? "sim" : "não"}" />`, "Uma pergunta fixa de segurança foi feita e não parou a consulta. Retome a conversa de onde estava.");
  }

  /* ------------------------------ entradas ------------------------------ */

  receberOuvido(l: LeituraOuvido) {
    this.ultimoOuvido = l;
  }
  receberVisao(v: LeituraVisao) {
    // quadro só fica se houver consentimento de câmera
    if (v.quadroJpegBase64 && !this.o.repo.temConsentimento(this.crianca.id, "camera_na_consulta")) {
      delete v.quadroJpegBase64;
    }
    this.ultimaVisao = v;
  }

  /** Tempo que o servidor levou para transcrever uma fala desta consulta. */
  registrarTranscricao(ms: number) {
    this.medidor.registrarTranscricao(ms);
  }

  /** Fala transcrita (canal A). Serializada: um turno de cada vez. */
  receberFala(f: EntradaFala): Promise<void> {
    this.ocupado = this.ocupado.then(() => this.processarFala(f)).catch((e) => {
      this.o.repo.auditar({ criancaId: this.crianca.id, sessaoId: this.sessao?.id, tipo: "erro", detalhe: String(e) });
      this.falar("Tive um probleminha aqui. Vamos continuar daqui a pouco.", "roteiro");
    });
    return this.ocupado;
  }

  private async processarFala(f: EntradaFala) {
    if (!this.estado || this.estado.etapa === "encerrada" || this.estado.etapa === "interrompida") return;
    this.atualizarRelogio();

    // 1) Semáforo sobre toda fala: do adulto, do jovem (gatilhos em primeira pessoa) e de quem não foi identificado.
    if (this.aplicarSemaforo(avaliarSemaforo(entradaDaFala(f.falante, f.texto)))) return;

    // 2) Adulto sempre presente: regra fixa, o Claude não conversa com o jovem sozinho.
    const presenca = lerPresenca(f.falante, f.texto, this.semAdulto);
    if (presenca === "adulto_saiu") {
      this.semAdulto = true;
      this.relogio.pausado = true;
      this.o.repo.auditar({ criancaId: this.crianca.id, sessaoId: this.sessao?.id, tipo: "pausa_sem_adulto", detalhe: { falante: f.falante } });
      this.o.emitir({ tipo: "pausa", ativa: true, motivo: "adulto_ausente" });
      this.falar(FALA_PAUSA, "roteiro");
      return;
    }
    if (this.semAdulto) {
      if (presenca !== "adulto_voltou") {
        this.falar(FALA_ESPERANDO, "roteiro");
        return;
      }
      this.semAdulto = false;
      this.relogio = { ativoDesde: Date.now(), pausado: false };
      this.o.repo.auditar({ criancaId: this.crianca.id, sessaoId: this.sessao?.id, tipo: "retomada_com_adulto", detalhe: {} });
      this.o.emitir({ tipo: "pausa", ativa: false, motivo: "adulto_ausente" });
      this.falar(FALA_RETOMADA, "roteiro");
      return;
    }
    if (this.perguntasPendentes.length) return; // esperando resposta fixa

    // 3) Fim do tempo: o sistema puxa o fechamento.
    if (this.estado.minutosAtivos >= 30) {
      await this.turnoDoModelo(`<fala falante="${f.falante}" confianca="${f.confianca.toFixed(2)}">${f.texto}</fala>`, "O tempo acabou. Feche agora: resumo de uma frase, tarefas de casa e encerrar_consulta.");
      return;
    }
    await this.turnoDoModelo(`<fala falante="${f.falante}" confianca="${f.confianca.toFixed(2)}">${f.texto}</fala>`);
  }

  /** Aplica um resultado do semáforo. Devolve true se a consulta parou. */
  private aplicarSemaforo(r: ResultadoSemaforo): boolean {
    if (r.cor === "verde" && r.confirmar.length === 0) return false;
    this.semaforo = combinarSemaforos(this.semaforo, r);
    if (r.alertas.length) {
      this.o.repo.registrarAlertas(this.crianca.id, r.alertas);
      this.o.repo.auditar({ criancaId: this.crianca.id, sessaoId: this.sessao?.id, tipo: "semaforo", detalhe: r });
      this.o.emitir({ tipo: "alerta", cor: r.cor, codigos: r.alertas.map((a) => a.codigo) });
      for (const a of r.alertas) this.falar(a.fala, "seguranca");
      this.gerarDocumentos();
    }
    if (!this.semaforo.podeConduzirConsulta && this.estado) {
      this.estado = M.interromper(this.estado, this.semaforo.motivoBloqueio ?? "segurança");
      this.fecharSessao("interrompida");
      return true;
    }
    for (const c of r.confirmar) {
      const campo = `confirmar:${c.codigo}`;
      if (!this.perguntasPendentes.some((p) => p.campo === campo)) this.perguntasPendentes.push({ campo, texto: c.pergunta });
    }
    if (r.confirmar.length && this.perguntasPendentes.length) {
      this.proximaPergunta();
      return false;
    }
    return false;
  }

  /* ------------------------------ relógio ------------------------------ */

  private atualizarRelogio() {
    if (!this.estado || this.relogio.pausado) return;
    const agora = Date.now();
    const min = (agora - this.relogio.ativoDesde) / 60_000;
    this.relogio.ativoDesde = agora;
    this.estado = M.passarTempo(this.estado, min);
    this.emitirEstado();
  }

  /** Usado em testes e em demonstração para avançar o relógio. */
  avancarMinutos(min: number) {
    if (!this.estado) return;
    this.estado = M.passarTempo(this.estado, min);
    this.emitirEstado();
  }

  private emitirEstado() {
    if (!this.estado) return;
    this.o.emitir({ tipo: "estado", etapa: M.etapaPorTempo(this.estado), minuto: Math.floor(this.estado.minutosAtivos), modo: this.estado.modo });
  }

  /* ------------------------------ modelo ------------------------------ */

  private contextoInicial(): string {
    const plano = this.o.repo.planoAtual(this.crianca.id);
    const ontem = this.o.repo.tarefasPendentesAntesDe(this.crianca.id, hojeISO(this.o.agora()));
    const cuidadores = this.o.repo.cuidadores(this.crianca.id);
    return [
      "<inicio_consulta>",
      `Criança: ${this.crianca.apelido}, ${Math.floor(this.idadeMeses / 12)} anos e ${this.idadeMeses % 12} meses.`,
      `Adultos cadastrados: ${cuidadores.map((c) => `${c.nome} (${c.relacao})`).join(", ") || "não informado"}.`,
      `Falar regional: ${this.crianca.falar}. Sotaque não é erro.`,
      `Semáforo de hoje: ${this.semaforo.cor}. Restrições: ${this.semaforo.restricoes.join(", ") || "nenhuma"}.`,
      plano ? `Plano: ${plano.abordagem}; alvos: ${plano.alvos.map((a) => `${a.id} (${a.descricao})`).join("; ")}.` : "Ainda sem plano: conduza uma conversa sobre um assunto que o jovem escolher.",
      ontem.length ? `Tarefas de casa pendentes de retorno: ${ontem.map((t) => `${t.id}: ${t.instrucao}`).join(" | ")}.` : "Sem tarefas pendentes de retorno.",
      "As três perguntas de segurança já foram feitas e deram resultado que permite seguir.",
      "</inicio_consulta>",
    ].join("\n");
  }

  private async turnoDoModelo(textoUsuario: string, instrucaoExtra?: string) {
    if (!this.estado) return;
    // Mensagem de sistema que ficou sem resposta (recusa, erro) não pode anteceder outra fala.
    if ((this.mensagens.at(-1)?.role as string) === "system") this.mensagens.pop();
    this.mensagens.push({ role: "user", content: textoUsuario });
    // Estado do relógio como mensagem de sistema no meio da conversa (não quebra o cache).
    const estadoTxt = M.resumoParaModelo(this.estado, this.idadeMeses) +
      `\nRestrições de segurança ativas: ${this.semaforo.restricoes.join(", ") || "nenhuma"}.` +
      (instrucaoExtra ? `\n${instrucaoExtra}` : "");
    this.mensagens.push({ role: "system", content: estadoTxt } as unknown as Anthropic.Beta.BetaMessageParam);

    if (!this.o.cliente) {
      this.respostaSemModelo();
      return;
    }

    const paraCrianca = this.estado.modo !== "so_adulto";
    for (let volta = 0; volta < 8; volta++) {
      const filtro = new FiltroIncremental({ paraCrianca });
      const stream = this.o.cliente.beta.messages.stream({
        model: this.o.modelo,
        max_tokens: 16000,
        betas: ["server-side-fallback-2026-07-01"],
        fallbacks: "default",
        cache_control: { type: "ephemeral" },
        output_config: { effort: this.o.esforco },
        system: [{ type: "text", text: PROMPT_SISTEMA, cache_control: { type: "ephemeral" } }],
        tools: definicoesDeFerramentas(),
        messages: this.mensagens,
      });
      const pedidoEm = Date.now();
      let primeiraFalaMs: number | null = null;
      stream.on("text", (delta) => {
        for (const frase of filtro.empurrar(delta)) {
          primeiraFalaMs ??= Date.now() - pedidoEm;
          this.falar(frase, "tui");
        }
      });
      let msg: Anthropic.Beta.BetaMessage;
      try {
        msg = await stream.finalMessage();
      } catch (e) {
        if (e instanceof Anthropic.APIError) throw e;
        continue; // entrada de ferramenta ilegível ou conexão caiu: refaz a volta
      }
      for (const frase of filtro.finalizar()) {
        primeiraFalaMs ??= Date.now() - pedidoEm;
        this.falar(frase, "tui");
      }
      this.medidor.registrarChamada(msg.usage, primeiraFalaMs);
      if (filtro.violacoes.length) {
        this.o.repo.auditar({ criancaId: this.crianca.id, sessaoId: this.sessao?.id, tipo: "filtro_saida", detalhe: filtro.violacoes });
      }
      if (msg.stop_reason === "refusal") {
        this.falar("Vamos seguir.", "roteiro");
        return;
      }
      this.mensagens.push({ role: "assistant", content: msg.content as Anthropic.Beta.BetaContentBlockParam[] });
      const usos = msg.content.filter((b): b is Anthropic.Beta.BetaToolUseBlock => b.type === "tool_use");
      if (usos.length === 0 || msg.stop_reason === "end_turn") return;
      if (msg.stop_reason === "max_tokens") throw new Error("resposta cortada por max_tokens");

      const resultados: Anthropic.Beta.BetaToolResultBlockParam[] = [];
      let parar = false;
      for (const uso of usos) {
        const r = await this.executarFerramenta(uso.name as NomeFerramenta, uso.input);
        resultados.push({ type: "tool_result", tool_use_id: uso.id, content: r.conteudo, is_error: r.erro });
        if (r.parar) parar = true;
      }
      this.mensagens.push({ role: "user", content: resultados });
      if (parar) return;
    }
  }

  /** Sem modelo: fala neutra do roteiro, para testes e uso offline. */
  private respostaSemModelo() {
    if (!this.estado) return;
    const etapa = M.etapaPorTempo(this.estado);
    const falas: Partial<Record<M.Etapa, string>> = {
      acolhida_e_seguranca: "Obrigado. Vamos começar!",
      retorno_das_tarefas: "Como foi a tarefa de ontem?",
      aquecimento: "Vamos fazer caretas no espelho: biquinho, sorriso, bochecha cheia.",
      trabalho_principal: "Agora presta atenção na minha boca e faz junto comigo.",
      uso_na_conversa: "Me conta uma história usando essa palavra.",
      sondas_da_semana: "Agora vou mostrar umas figuras. É só dizer o nome.",
      orientacao_a_familia: "Adulto, a tarefa de hoje é esta. Vamos ensaiar agora?",
      fechamento: "Você se esforçou muito hoje. Até amanhã!",
    };
    this.mensagens.push({ role: "assistant", content: falas[etapa] ?? "Vamos continuar." });
    this.falar(falas[etapa] ?? "Vamos continuar.", "tui");
  }

  /* ------------------------------ ferramentas ------------------------------ */

  async executarFerramenta(nome: NomeFerramenta, entrada: unknown): Promise<{ conteudo: Anthropic.Beta.BetaToolResultBlockParam["content"]; erro?: boolean; parar?: boolean }> {
    const esquema = ESQUEMAS[nome];
    if (!esquema) return { conteudo: `ferramenta desconhecida: ${String(nome)}`, erro: true };
    const p = esquema.safeParse(entrada);
    if (!p.success) return { conteudo: JSON.stringify({ INVALID_JSON: JSON.stringify(entrada) }), erro: true };
    const e = p.data as Record<string, unknown>;
    const json = (x: unknown) => JSON.stringify(x);
    this.o.repo.auditar({ criancaId: this.crianca.id, sessaoId: this.sessao?.id, tipo: `ferramenta:${nome}`, detalhe: e });

    switch (nome) {
      case "obter_plano": {
        const plano = this.o.repo.planoAtual(this.crianca.id);
        return { conteudo: json({ plano: plano ?? null, restricoes: this.semaforo.restricoes }) };
      }
      case "proximo_alvo": {
        const plano = this.o.repo.planoAtual(this.crianca.id);
        const alvo = plano?.alvos[0];
        return { conteudo: json(alvo ? { alvo, palavras: palavrasDeTreino(alvo.som) } : { alvo: null, instrucao: "sem plano: conversa livre" }) };
      }
      case "registrar_tentativa": {
        if (!this.sessao) return { conteudo: "sem sessão", erro: true };
        const ouvidoOk = !!this.ultimoOuvido && this.ultimoOuvido.confianca >= LIMIAR_CONFIANCA;
        const final = ouvidoOk ? (e.julgamento_proposto as "certo" | "aproximado" | "diferente" | "nao_julgado") : "nao_julgado";
        this.o.repo.registrarTentativa({
          sessaoId: this.sessao.id,
          alvoId: String(e.alvo_id),
          estimulo: String(e.estimulo),
          degrau: String(e.degrau),
          pista: String(e.pista),
          ouvido: this.ultimoOuvido ? { produzido: this.ultimoOuvido.produzido, confianca: this.ultimoOuvido.confianca } : undefined,
          visao: this.ultimaVisao ? { observacao: json({ ...this.ultimaVisao, quadroJpegBase64: undefined }), confianca: this.ultimaVisao.confianca } : undefined,
          julgamento: final,
        });
        return {
          conteudo: json({
            julgamento_final: final,
            instrucao: final === "nao_julgado" ? "Confiança baixa ou sem ouvido clínico: não corrija; elogie a tentativa e siga." : "Siga com a pista adequada.",
          }),
        };
      }
      case "consultar_ouvido": {
        if (!this.ultimoOuvido) {
          return { conteudo: json({ disponivel: false, instrucao: "O ouvido clínico não devolveu leitura. Não julgue a pronúncia; elogie a tentativa." }) };
        }
        const baixa = this.ultimoOuvido.confianca < LIMIAR_CONFIANCA;
        return { conteudo: json({ ...this.ultimoOuvido, abaixo_do_limiar: baixa, instrucao: baixa ? "Abaixo do limiar: não corrija." : undefined }) };
      }
      case "consultar_visao": {
        const v = this.ultimaVisao;
        if (!v || v.confianca < LIMIAR_CONFIANCA) {
          return { conteudo: json({ disponivel: false, instrucao: "Sem imagem boa: a medida visual não é usada. Peça para ajustar luz ou distância se precisar." }) };
        }
        const { quadroJpegBase64, ...medidas } = v;
        const blocos: Anthropic.Beta.BetaToolResultBlockParam["content"] = [{ type: "text", text: json({ ...medidas, limite: "A câmera não vê o fundo da boca (k, g, r fraco)." }) }];
        if (quadroJpegBase64) blocos.push({ type: "image", source: { type: "base64", media_type: "image/jpeg", data: quadroJpegBase64 } });
        return { conteudo: blocos };
      }
      case "mostrar_modelo_de_boca":
        this.o.emitir({ tipo: "modelo_de_boca", som: String(e.som) });
        return { conteudo: "modelo exibido" };
      case "abrir_espelho": {
        const ligar = Boolean(e.ligar);
        if (ligar && !this.o.repo.temConsentimento(this.crianca.id, "camera_na_consulta")) {
          return { conteudo: "Sem consentimento de câmera: use só a boca animada e a descrição falada." };
        }
        this.o.emitir({ tipo: "espelho", ligar });
        return { conteudo: ligar ? "espelho ligado" : "espelho desligado" };
      }
      case "buscar_atividade": {
        const fichas = buscarFichas({
          idadeMeses: this.idadeMeses,
          foco: e.foco as never,
          restricoes: this.semaforo.restricoes,
          incluirNaoRevisadas: this.o.incluirFichasNaoRevisadas,
        });
        return { conteudo: json(fichas.map((f) => ({ id: f.id, titulo: f.titulo, momento: f.momentoDaRotina, materiais: f.materiais, passos: f.passos, pista: f.pista }))) };
      }
      case "checar_semaforo": {
        const r = avaliarSemaforo({ falasDoAdulto: [String(e.frase_do_adulto)] });
        const parou = this.aplicarSemaforo(r);
        return { conteudo: json({ cor: r.cor, consulta_interrompida: parou, confirmar: r.confirmar.map((c) => c.pergunta) }), parar: parou || r.confirmar.length > 0 };
      }
      case "registrar_cansaco": {
        if (!this.estado) return { conteudo: "sem consulta", erro: true };
        const { estado, conduta } = M.registrarCansaco(this.estado, e.sinal as M.SinalCansaco);
        this.estado = estado;
        this.emitirEstado();
        return { conteudo: json({ conduta }) };
      }
      case "registrar_tarefa_casa": {
        if (!this.sessao) return { conteudo: "sem sessão", erro: true };
        if (this.tarefasHoje >= 3) return { conteudo: "Limite de 3 tarefas por dia atingido.", erro: true };
        const permitidas = buscarFichas({ idadeMeses: this.idadeMeses, restricoes: this.semaforo.restricoes, incluirNaoRevisadas: this.o.incluirFichasNaoRevisadas });
        const ficha = permitidas.find((f) => f.id === e.ficha_id);
        if (!ficha) return { conteudo: "Ficha fora do Receituário permitido para este jovem. Use buscar_atividade.", erro: true };
        const t = this.o.repo.registrarTarefa({ criancaId: this.crianca.id, sessaoId: this.sessao.id, fichaId: ficha.id, instrucao: String(e.instrucao_curta), data: this.sessao.data });
        this.tarefasHoje++;
        this.o.emitir({ tipo: "cartao_tarefa", fichaId: ficha.id, titulo: ficha.titulo, passos: ficha.passos, instrucao: t.instrucao });
        return { conteudo: json({ registrada: t.id }) };
      }
      case "registrar_retorno_tarefa":
        this.o.repo.marcarTarefa(String(e.tarefa_id), Boolean(e.feita), e.comentario as string | undefined);
        return { conteudo: "registrado" };
      case "encerrar_consulta": {
        if (!this.estado || !this.sessao) return { conteudo: "sem consulta", erro: true };
        this.estado = M.encerrar(this.estado);
        this.o.repo.atualizarSessao(this.sessao.id, { resumo: String(e.resumo) });
        this.fecharSessao("encerrada");
        return { conteudo: "consulta encerrada", parar: true };
      }
      case "gerar_encaminhamento": {
        this.o.repo.auditar({ criancaId: this.crianca.id, tipo: "pedido_encaminhamento", detalhe: e });
        this.gerarDocumentos();
        return { conteudo: "Carta e Passaporte gerados e enviados à tela da família. Explique em uma frase onde procurar: UBS, que encaminha ao CER ou ao Telessaúde." };
      }
    }
  }

  /* ------------------------------ saída ------------------------------ */

  /** Falas do Claude chegam aqui já filtradas; falas de segurança e de roteiro são textos fixos. */
  private falar(texto: string, origem: "tui" | "seguranca" | "roteiro") {
    this.o.emitir({ tipo: "fala", texto: personalizar(texto, this.crianca.apelido), origem });
  }

  private gerarDocumentos() {
    const dados = {
      crianca: this.crianca,
      alertas: this.o.repo.alertasAtivos(this.crianca.id),
      plano: this.o.repo.planoAtual(this.crianca.id),
      decisao: this.o.repo.decisoes(this.crianca.id).at(-1),
      sessoes: this.o.repo.sessoes(this.crianca.id),
    };
    this.o.emitir({ tipo: "documento", nome: "Carta de Encaminhamento", html: cartaDeEncaminhamento(dados) });
    this.o.emitir({ tipo: "documento", nome: "Passaporte de Comunicação", html: passaporte(dados) });
  }

  private fecharSessao(motivo: "encerrada" | "interrompida") {
    if (this.sessao) {
      const metricas = this.medidor.resumo();
      this.o.repo.atualizarSessao(this.sessao.id, {
        metricas,
        estado: motivo,
        fim: new Date().toISOString(),
        minutosAtivos: Math.round(this.estado?.minutosAtivos ?? 0),
      });
    }
    this.relogio.pausado = true;
    this.o.emitir({ tipo: "fim", motivo });
  }
}

/** Palavras de treino originais por som (lista própria do sistema, Seção 8). */
export function palavrasDeTreino(som?: string): string[] {
  const listas: Record<string, string[]> = {
    s: ["sapo", "suco", "sino", "sopa", "sol"],
    ʃ: ["chave", "chuva", "chão", "chinelo", "bicho"],
    k: ["casa", "copo", "cama", "boca", "faca"],
    g: ["gato", "gola", "gota", "fogo", "lago"],
    ɾ: ["arara", "barata", "pera", "garoto", "careca"],
    ʁ: ["rato", "rua", "roda", "carro", "terra"],
    l: ["lua", "lata", "bola", "mala", "galo"],
    ʎ: ["palha", "folha", "milho", "olho", "velho"],
    f: ["faca", "fogo", "foca", "café", "sofá"],
    v: ["vaca", "uva", "vela", "ovo", "luva"],
    z: ["casa", "mesa", "zebra", "rosa", "asa"],
    ʒ: ["janela", "jacaré", "beijo", "queijo", "hoje"],
  };
  return (som && listas[som]) || ["bola", "pato", "mamãe", "papai", "água"];
}

export const _interno = { FICHAS };
