/**
 * Modo Ponto (Seções 5 e 14, fase 7), adaptado para jovens de 10 a 17 anos:
 * "Conversar com dicas". O celular fica com o adulto, o Tuí escuta uma
 * conversa do dia a dia e mostra UMA dica curta de cada vez, só ao adulto.
 *
 * Regras de aceite:
 *  - só falas da lista aprovada abaixo (nada gerado na hora);
 *  - decisão determinística a cada enunciado, sem esperar o modelo
 *    (tempo compatível com a conversa);
 *  - no máximo uma dica a cada INTERVALO_MIN_S, sem repetir a mesma em REPETICAO_MIN_S.
 *
 * As dicas seguem estratégias de conversa mediada pelo adulto (esperar, seguir
 * o assunto do jovem, comentar em vez de interrogar, aproveitar o que ele disse,
 * não corrigir) e de ambiente amigo da fluência (não interromper, não completar,
 * não mandar ter calma). Texto próprio do sistema; REVISAR com especialistas.
 */
import { normalizar } from "../clinica/texto.js";
import { indiceInteracao, type Enunciado } from "../clinica/linguagem.js";

export type IdDica =
  | "esperar"
  | "expandir"
  | "comentar_em_vez_de_perguntar"
  | "falar_menos"
  | "nao_corrigir"
  | "seguir_a_iniciativa"
  | "modelar_palavra"
  | "nao_interromper"
  | "nao_pedir_calma"
  | "muito_bem_esperou";

export interface Dica {
  id: IdDica;
  texto: string;
  /** Quanto a dica é para o adulto mudar algo (true) ou um reforço (false). */
  corretiva: boolean;
}

/** Lista aprovada. {palavra} só pode vir de palavrasPermitidas. */
export const DICAS: Record<IdDica, { texto: string; corretiva: boolean }> = {
  esperar: { texto: "Espere uns cinco segundos antes de falar de novo. O silêncio dá espaço para o jovem.", corretiva: true },
  expandir: { texto: "A resposta veio curta. Pegue o que o jovem disse e peça para contar mais sobre isso.", corretiva: true },
  comentar_em_vez_de_perguntar: { texto: "Muitas perguntas seguidas parecem prova. Conte algo seu sobre o assunto.", corretiva: true },
  falar_menos: { texto: "Fale menos e deixe mais espaço para o jovem.", corretiva: true },
  nao_corrigir: { texto: "Não peça para repetir nem corrija na hora. Se quiser, use a palavra do seu jeito, numa frase sua.", corretiva: true },
  seguir_a_iniciativa: { texto: "O jovem puxou um assunto. Siga o que ele trouxe.", corretiva: false },
  modelar_palavra: { texto: "Numa frase sua, use a palavra {palavra} com naturalidade.", corretiva: true },
  nao_interromper: { texto: "Deixe o jovem terminar a frase, mesmo que demore. Não complete por ele.", corretiva: true },
  nao_pedir_calma: { texto: "Evite dizer 'calma', 'respira' ou 'fala devagar'. Só espere, olhando para o jovem.", corretiva: true },
  muito_bem_esperou: { texto: "Boa: você esperou e o jovem falou.", corretiva: false },
};

export const INTERVALO_MIN_S = 20;
export const REPETICAO_MIN_S = 60;
/** Nenhuma dica logo em cima de outra. */
export const DICA_COLADA_S = 5;
/** Espera do adulto abaixo disso, depois da própria fala, conta como "não esperou". */
export const ESPERA_CURTA_S = 2;
export const JANELA_S = 60;

const INTERROGATIVAS = ["o que", "o quê", "qual", "quais", "quem", "onde", "cade", "como", "por que", "porque", "quantos", "quantas", "quando", "e ai", "ne"];
const PEDIR_CALMA = ["calma", "respira", "fala devagar", "fala mais devagar", "pensa antes de falar", "fica tranquil"];
const CORRECAO = ["fala direito", "nao e assim", "nao e assim que fala", "repete", "fala de novo", "fala certo", "ta errado", "errado"];

function ehPergunta(texto: string): boolean {
  if (texto.trim().endsWith("?")) return true;
  const n = normalizar(texto);
  return INTERROGATIVAS.some((q) => n.startsWith(`${q} `) || n === q);
}

function palavras(texto: string): string[] {
  return normalizar(texto).split(/[^a-z0-9]+/).filter(Boolean);
}

export interface OpcoesPonto {
  /** Palavras de treino do plano (lista própria). Só elas entram em {palavra}. */
  palavrasPermitidas?: string[];
}

export class ModoPonto {
  private historico: Enunciado[] = [];
  private ultimaDica = -Infinity;
  private ultimaCorretiva = -Infinity;
  private ultimaPorId = new Map<IdDica, number>();
  private contagem = new Map<IdDica, number>();
  private indicePalavra = 0;

  constructor(private readonly opcoes: OpcoesPonto = {}) {}

  /** Recebe um enunciado (tempos em segundos desde o início) e devolve no máximo uma dica. */
  receber(e: Enunciado): Dica | null {
    this.historico.push(e);
    const candidata = this.escolher(e);
    if (!candidata) return null;
    const agora = e.fimSeg;
    const corretiva = DICAS[candidata].corretiva;
    // corretiva: espaço entre corretivas, e nunca colada em outra dica;
    // reforço: só quando nada foi dito há um tempo
    if (corretiva && (agora - this.ultimaCorretiva < INTERVALO_MIN_S || agora - this.ultimaDica < DICA_COLADA_S)) return null;
    if (!corretiva && agora - this.ultimaDica < INTERVALO_MIN_S / 2) return null;
    if (agora - (this.ultimaPorId.get(candidata) ?? -Infinity) < REPETICAO_MIN_S) return null;
    this.ultimaDica = agora;
    if (corretiva) this.ultimaCorretiva = agora;
    this.ultimaPorId.set(candidata, agora);
    this.contagem.set(candidata, (this.contagem.get(candidata) ?? 0) + 1);
    return this.montar(candidata);
  }

  private montar(id: IdDica): Dica {
    let texto = DICAS[id].texto;
    if (texto.includes("{palavra}")) {
      const lista = this.opcoes.palavrasPermitidas ?? [];
      const p = lista[this.indicePalavra++ % lista.length]!;
      texto = texto.replace("{palavra}", p);
    }
    return { id, texto, corretiva: DICAS[id].corretiva };
  }

  /** Regras em ordem de prioridade. */
  private escolher(e: Enunciado): IdDica | null {
    const h = this.historico;
    const anterior = h[h.length - 2];
    const janela = h.filter((x) => x.fimSeg >= e.fimSeg - JANELA_S);

    if (e.falante === "adulto") {
      // 1. correção explícita
      const n = normalizar(e.texto);
      if (CORRECAO.some((c) => n.includes(c))) return "nao_corrigir";
      // 1b. pedir calma quando a fala trava: atrapalha mais do que ajuda
      if (PEDIR_CALMA.some((c) => n.includes(c))) return "nao_pedir_calma";
      // 1c. adulto começou a falar antes de o jovem terminar
      if (anterior?.falante === "crianca" && e.inicioSeg < anterior.fimSeg - 0.3) return "nao_interromper";
      // 2. adulto falou de novo sem dar tempo
      if (anterior?.falante === "adulto" && e.inicioSeg - anterior.fimSeg < ESPERA_CURTA_S) {
        const seguidas = this.sequenciaDoAdulto();
        if (seguidas >= 3) return "esperar";
      }
      // 3. jovem respondeu com 1–2 palavras e o adulto não aproveitou nada do que ela disse
      if (anterior?.falante === "crianca") {
        const dela = palavras(anterior.texto);
        if (dela.length > 0 && dela.length <= 2 && !dela.some((p) => palavras(e.texto).includes(p))) return "expandir";
      }
      // 4. muitas perguntas seguidas
      const ultimasDoAdulto = h.filter((x) => x.falante === "adulto").slice(-3);
      if (ultimasDoAdulto.length === 3 && ultimasDoAdulto.every((x) => ehPergunta(x.texto))) return "comentar_em_vez_de_perguntar";
      // 5. adulto domina a conversa na janela
      const pa = janela.filter((x) => x.falante === "adulto").reduce((s, x) => s + palavras(x.texto).length, 0);
      const pc = janela.filter((x) => x.falante === "crianca").reduce((s, x) => s + palavras(x.texto).length, 0);
      if (janela.length >= 6 && pa / Math.max(1, pa + pc) > 0.8) return "falar_menos";
      // 6. jovem quieto há um tempo e há palavra de treino: modelar
      const ultimaDaCrianca = [...h].reverse().find((x) => x.falante === "crianca");
      if (this.opcoes.palavrasPermitidas?.length && (!ultimaDaCrianca || e.fimSeg - ultimaDaCrianca.fimSeg > 45)) return "modelar_palavra";
      return null;
    }

    // falas do jovem
    if (!anterior || e.inicioSeg - anterior.fimSeg > 5 || anterior.falante === "crianca") return "seguir_a_iniciativa";
    if (anterior.falante === "adulto" && e.inicioSeg - anterior.fimSeg >= 3) return "muito_bem_esperou";
    return null;
  }

  private sequenciaDoAdulto(): number {
    let n = 0;
    for (let i = this.historico.length - 1; i >= 0 && this.historico[i]!.falante === "adulto"; i--) n++;
    return n;
  }

  /** Resumo para guardar (interacao_ponto) e para a próxima consulta. */
  resumo() {
    return {
      interacao: indiceInteracao(this.historico),
      dicas: Object.fromEntries(this.contagem) as Partial<Record<IdDica, number>>,
      enunciados: this.historico.length,
      duracaoSeg: this.historico.length ? this.historico.at(-1)!.fimSeg - this.historico[0]!.inicioSeg : 0,
    };
  }
}
