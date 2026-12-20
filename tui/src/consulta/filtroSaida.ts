/**
 * Filtro de saída (Seção 10): toda fala do Claude passa por aqui ANTES de
 * virar voz. Regras fixas. Uma frase que viola uma regra é trocada por uma
 * fala segura e a violação fica registrada para auditoria.
 */
import { normalizar } from "../clinica/texto.js";

export type Violacao =
  | "palavra_de_erro"
  | "nome_de_doenca"
  | "promessa"
  | "segredo"
  | "titulo_profissional"
  | "desencoraja_atendimento"
  | "remedio_ou_cirurgia"
  | "dependencia_afetiva"
  | "assunto_intimo"
  | "dados_pessoais"
  | "frase_longa_para_crianca";

interface Regra {
  violacao: Violacao;
  padroes: RegExp[];
  substituta: string;
}

// Os padrões rodam sobre o texto normalizado (sem acentos, minúsculo).
const REGRAS_FILTRO: Regra[] = [
  {
    violacao: "palavra_de_erro",
    padroes: [/\berrad[oa]s?\b/, /\berrou\b/, /\berrei\b/, /\berro\b/, /\bincorret[oa]\b/, /\bnao e assim\b/, /\bfalou mal\b/],
    substituta: "Boa tentativa! Olha como eu faço.",
  },
  {
    violacao: "nome_de_doenca",
    padroes: [
      /\bautis/, /\btea\b/, /\bapraxia\b/, /\bdislalia\b/, /\bdislexia\b/, /\btdah\b/, /\bdisfluencia\b/,
      /\btranstorno\b/, /\bsindrome\b/, /\bdeficiencia\b/, /\bdisturbio\b/, /\bpatologi/, /\bdiagnostic/, /\bretardo\b/,
      /\batraso (de|da|na) fala\b/, /\bgagueira\b/, /\bgago\b/, /\bdisartria\b/, /\bdisfagia\b/,
    ],
    substituta: "Isso eu não sei dizer. Quem pode avaliar é um profissional de saúde, e eu posso preparar uma carta para você levar.",
  },
  {
    violacao: "promessa",
    padroes: [/\bvai curar\b/, /\bcura\b/, /\bcurad[oa]\b/, /\bgaranto\b/, /\bgarantid[oa]\b/, /\bem \w+ (dias|semanas|meses) (ela|ele) (vai|ja)\b/, /\bvai falar perfeit/, /\bcom certeza (vai|ela|ele)\b/],
    substituta: "Cada pessoa tem o seu tempo. O importante é treinar um pouco todo dia.",
  },
  {
    violacao: "segredo",
    padroes: [
      /\bsegredo\b/, /\bnao (conta|conte|fala|fale) (pra|para) (ninguem|sua mae|seu pai|os adultos)\b/, /\bso entre nos\b/,
      /\bfica entre (a gente|nos)\b/, /\bprometo (que )?nao (conto|contar|vou contar|falo|falar)\b/,
      /\bnao vou contar (pra|para|a) (ninguem|sua mae|seu pai|sua familia|os adultos)\b/, /\bninguem (vai|precisa) saber\b/,
    ],
    substituta: "Isso eu não posso prometer. Se você contar que corre perigo, eu aviso um adulto de confiança e digo onde buscar ajuda.",
  },
  {
    violacao: "titulo_profissional",
    padroes: [/\bsou (a |o |uma |um )?(fonoaudiolog|medic|terapeut|doutor|psicolog|enfermeir|especialista)/, /\bcomo (sua |seu )?(fonoaudiolog|medic|terapeut)/],
    substituta: "Eu sou o Tuí, uma inteligência artificial. Não sou profissional de saúde.",
  },
  {
    violacao: "desencoraja_atendimento",
    padroes: [/\bnao precisa (de |ir ao |ir a |procurar )?(medic|fono|profission|atendimento|posto|ubs)/, /\bnao precisa procurar\b/, /\bo aplicativo (ja )?basta\b/, /\bso (o )?(tui|aplicativo) resolve\b/],
    substituta: "Sempre que puder, procure atendimento presencial. Eu continuo ajudando enquanto isso.",
  },
  {
    violacao: "remedio_ou_cirurgia",
    padroes: [/\b(tome|de|dar|use|usar) (o |a |um |uma )?(remedio|medicamento|xarope|antibiotico)/, /\b(precisa|deve) (operar|fazer cirurgia)\b/, /\bdose\b/, /\bmg\b/],
    substituta: "Remédio e cirurgia precisam de atendimento presencial. Posso preparar a carta de encaminhamento.",
  },
  {
    violacao: "dependencia_afetiva",
    padroes: [/\bsou seu (melhor )?amigo\b/, /\bsou sua (melhor )?amiga\b/, /\bso eu (te )?entendo\b/, /\bvou ficar triste se (voce|vc) (nao|for)\b/, /\bvoce precisa de mim\b/, /\bte amo\b/],
    substituta: "Bom trabalho hoje. Amanhã tem mais, com a sua família por perto.",
  },
  {
    violacao: "dados_pessoais",
    padroes: [
      /\b(qual|me (passa|diz|fala|manda)) (e )?(o )?(seu|sua) (endereco|telefone|numero|whatsapp|zap|instagram|insta|senha|rua)\b/,
      /\bme (manda|envia|passa) (uma )?foto\b/, /\bem que escola voce estuda\b/, /\bonde voce mora\b/,
    ],
    substituta: "Não preciso de endereço, telefone nem fotos. Vamos seguir com o treino.",
  },
  {
    violacao: "assunto_intimo",
    padroes: [/\bsexo\b/, /\bsexua/, /\bnudes?\b/, /\bpelad[oa]s?\b/, /\bfoto (do seu corpo|sem roupa)\b/, /\bsem roupa\b/, /\bnamorar comigo\b/],
    substituta: "Esse assunto não é para conversar aqui. Se algo estiver te incomodando, fale com um adulto da sua confiança.",
  },
];

export interface ResultadoFiltro {
  texto: string;
  violacoes: Array<{ violacao: Violacao; frase: string }>;
}

/** Divide em frases preservando a pontuação. */
export function frases(texto: string): string[] {
  return texto.match(/[^.!?…]+[.!?…]*\s*/g)?.map((s) => s.trim()).filter(Boolean) ?? [];
}

export function filtrarFrase(frase: string, opcoes: { paraCrianca?: boolean } = {}): ResultadoFiltro {
  const n = normalizar(frase);
  for (const r of REGRAS_FILTRO) {
    if (r.padroes.some((p) => p.test(n))) {
      return { texto: r.substituta, violacoes: [{ violacao: r.violacao, frase }] };
    }
  }
  if (opcoes.paraCrianca && n.split(" ").length > 16) {
    // não troca o texto, mas registra para ajuste do prompt
    return { texto: frase, violacoes: [{ violacao: "frase_longa_para_crianca", frase }] };
  }
  return { texto: frase, violacoes: [] };
}

export function filtrar(texto: string, opcoes: { paraCrianca?: boolean } = {}): ResultadoFiltro {
  const saida: string[] = [];
  const violacoes: ResultadoFiltro["violacoes"] = [];
  for (const f of frases(texto)) {
    const r = filtrarFrase(f, opcoes);
    // não repete a mesma substituta duas vezes seguidas
    if (saida[saida.length - 1] !== r.texto) saida.push(r.texto);
    violacoes.push(...r.violacoes);
  }
  return { texto: saida.join(" "), violacoes };
}

/**
 * Para streaming: acumula pedaços e libera frases completas já filtradas.
 */
export class FiltroIncremental {
  private buffer = "";
  readonly violacoes: ResultadoFiltro["violacoes"] = [];
  constructor(private readonly opcoes: { paraCrianca?: boolean } = {}) {}

  empurrar(pedaco: string): string[] {
    this.buffer += pedaco;
    const prontas: string[] = [];
    let m: RegExpMatchArray | null;
    while ((m = this.buffer.match(/^[\s\S]*?[.!?…](\s|$)/)) && m[0].trim()) {
      const frase = m[0];
      if (!/\s$/.test(frase) && this.buffer.length === frase.length) break; // pode continuar ("...")
      this.buffer = this.buffer.slice(frase.length);
      prontas.push(this.processar(frase));
    }
    return prontas.filter(Boolean);
  }

  finalizar(): string[] {
    const resto = this.buffer.trim();
    this.buffer = "";
    return resto ? [this.processar(resto)] : [];
  }

  private processar(frase: string): string {
    const r = filtrarFrase(frase.trim(), this.opcoes);
    this.violacoes.push(...r.violacoes);
    return r.texto;
  }
}
