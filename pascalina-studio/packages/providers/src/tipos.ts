// Interface unica para os modelos de linguagem. O agente fala com um Provedor e nao sabe
// se do outro lado esta a API da Anthropic ou um Ollama local.

/** Esquema JSON (subconjunto) da entrada de uma ferramenta. */
export interface EsquemaJson {
  type: 'object';
  properties: Record<string, unknown>;
  required?: string[];
  additionalProperties?: boolean;
}

export interface DescricaoFerramenta {
  nome: string;
  descricao: string;
  esquema: EsquemaJson;
}

export type Bloco =
  | { tipo: 'texto'; texto: string }
  /** Pedido do modelo para rodar uma ferramenta. */
  | { tipo: 'uso'; id: string; nome: string; entrada: unknown }
  /** Resposta da IDE a um pedido de ferramenta. */
  | { tipo: 'resultado'; id: string; nome: string; conteudo: string; erro?: boolean };

export interface Mensagem {
  papel: 'pessoa' | 'agente';
  blocos: Bloco[];
  /**
   * Conteudo da resposta no formato do proprio provedor. E devolvido sem alteracao no
   * pedido seguinte: os blocos de raciocinio do Claude so valem se voltarem intactos.
   */
  bruto?: unknown;
}

export type MotivoFim =
  /** O modelo terminou a vez dele. */
  | 'fim'
  /** O modelo pediu ferramentas e espera os resultados. */
  | 'ferramentas'
  /** A resposta foi cortada no limite de tokens. */
  | 'limite'
  /** O modelo recusou o pedido. */
  | 'recusa';

export interface Pedido {
  sistema: string;
  mensagens: Mensagem[];
  ferramentas: DescricaoFerramenta[];
  /** Recebe o texto a medida que e gerado. */
  aoTexto?: (trecho: string) => void;
  sinal?: AbortSignal;
}

export interface RespostaModelo {
  /** Mensagem do agente, pronta para entrar no historico. */
  mensagem: Mensagem;
  fim: MotivoFim;
  uso: { entrada: number; saida: number };
}

export interface Provedor {
  /** 'claude' ou 'ollama'. */
  nome: string;
  modelo: string;
  conversar(pedido: Pedido): Promise<RespostaModelo>;
}

/** Erro do provedor com mensagem pronta para mostrar a pessoa. */
export class ErroProvedor extends Error {
  constructor(
    mensagem: string,
    /** 'chave' = credencial ausente ou invalida; 'rede' = sem conexao; 'limite' = cota; 'outro'. */
    readonly especie: 'chave' | 'rede' | 'limite' | 'cancelado' | 'outro' = 'outro',
  ) {
    super(mensagem);
    this.name = 'ErroProvedor';
  }
}

export const textoDe = (m: Mensagem): string =>
  m.blocos
    .filter((b): b is Extract<Bloco, { tipo: 'texto' }> => b.tipo === 'texto')
    .map((b) => b.texto)
    .join('');

export const usosDe = (m: Mensagem): Extract<Bloco, { tipo: 'uso' }>[] =>
  m.blocos.filter((b): b is Extract<Bloco, { tipo: 'uso' }> => b.tipo === 'uso');
