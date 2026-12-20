/**
 * Latência e custo por consulta (aceite da Fase 1).
 *
 * Latência que a família sente: do fim da fala até o Tuí começar a falar
 * = transcrição no servidor + primeira frase do Claude já filtrada.
 * Custo: tokens que a API devolve em `usage`, pela tabela abaixo.
 */

/** US$ por milhão de tokens. Conferir na página de preços antes de usar em orçamento. */
export const PRECOS_POR_MILHAO: Record<string, { entrada: number; saida: number; leituraCache: number; escritaCache: number }> = {
  "claude-opus-5-5": { entrada: 4, saida: 20, leituraCache: 0.2, escritaCache: 5 },
  "claude-sonnet-5-5": { entrada: 2, saida: 10, leituraCache: 0.1, escritaCache: 2.5 },
  "claude-haiku-5-5": { entrada: 0.1, saida: 0.5, leituraCache: 0.01, escritaCache: 0.125 },
};

export interface UsoDaChamada {
  input_tokens?: number | null;
  output_tokens?: number | null;
  cache_read_input_tokens?: number | null;
  cache_creation_input_tokens?: number | null;
}

export interface MetricasDaConsulta {
  modelo: string;
  chamadas: number;
  tokens: { entrada: number; saida: number; leituraCache: number; escritaCache: number };
  /** null quando o modelo não está na tabela de preços. */
  custoUSD: number | null;
  /** Do pedido ao Claude até a primeira frase liberada pelo filtro, em ms. */
  primeiraFalaMs: { mediana: number | null; p90: number | null; n: number };
  /** Transcrição da fala no servidor, em ms. */
  transcricaoMs: { mediana: number | null; p90: number | null; n: number };
}

const quantil = (xs: number[], q: number): number | null => {
  if (!xs.length) return null;
  const o = [...xs].sort((a, b) => a - b);
  return o[Math.min(o.length - 1, Math.floor(q * o.length))]!;
};

export class MedidorDaConsulta {
  private chamadas = 0;
  private tokens = { entrada: 0, saida: 0, leituraCache: 0, escritaCache: 0 };
  private primeiraFala: number[] = [];
  private transcricao: number[] = [];

  constructor(private readonly modelo: string) {}

  registrarChamada(uso: UsoDaChamada | undefined, primeiraFalaMs: number | null) {
    this.chamadas++;
    this.tokens.entrada += uso?.input_tokens ?? 0;
    this.tokens.saida += uso?.output_tokens ?? 0;
    this.tokens.leituraCache += uso?.cache_read_input_tokens ?? 0;
    this.tokens.escritaCache += uso?.cache_creation_input_tokens ?? 0;
    if (primeiraFalaMs !== null) this.primeiraFala.push(primeiraFalaMs);
  }

  registrarTranscricao(ms: number) {
    this.transcricao.push(ms);
  }

  resumo(): MetricasDaConsulta {
    const p = PRECOS_POR_MILHAO[this.modelo];
    const custo = p
      ? (this.tokens.entrada * p.entrada + this.tokens.saida * p.saida + this.tokens.leituraCache * p.leituraCache + this.tokens.escritaCache * p.escritaCache) / 1e6
      : null;
    return {
      modelo: this.modelo,
      chamadas: this.chamadas,
      tokens: { ...this.tokens },
      custoUSD: custo === null ? null : Math.round(custo * 10000) / 10000,
      primeiraFalaMs: { mediana: quantil(this.primeiraFala, 0.5), p90: quantil(this.primeiraFala, 0.9), n: this.primeiraFala.length },
      transcricaoMs: { mediana: quantil(this.transcricao, 0.5), p90: quantil(this.transcricao, 0.9), n: this.transcricao.length },
    };
  }
}
