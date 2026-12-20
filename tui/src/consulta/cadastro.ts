/**
 * Cadastro inteiro por voz (aceite da Fase 1): o sistema pergunta em áudio,
 * o adulto responde falando. Roteiro fixo, sem IA generativa.
 */
import { normalizar } from "../clinica/texto.js";
import { TRANSPARENCIA } from "./prompt.js";
import type { Repositorio } from "../armazenamento/repositorio.js";
import { idadeEmMeses, dentroDaFaixa, FAIXA_TEXTO } from "../clinica/faixa.js";

export type PassoCadastro = "apresentacao" | "apelido" | "nascimento" | "adulto" | "relacao" | "regiao" | "consentimento" | "assentimento" | "camera" | "fim";

export const TEXTO_CONSENTIMENTO =
  "Para usar o Tuí, você autoriza que o sistema ouça o jovem e o adulto durante as consultas, guarde por pouco tempo o que for preciso para acompanhar a evolução, " +
  "e nunca use a voz dele ou dela para outra coisa sem pedir de novo. Você pode desistir quando quiser. Você é a pessoa responsável e autoriza? Diga sim ou não.";

/** Assentimento: o próprio jovem também decide (ECA, direito de ser ouvido). Lido para ele. */
export const TEXTO_ASSENTIMENTO =
  "Agora a pergunta é para você, {nome}. Eu vou te ouvir durante as consultas para ajudar no treino da fala. " +
  "Se alguma coisa que você contar mostrar que você corre perigo, eu vou orientar o adulto a buscar ajuda, porque a sua segurança vem primeiro. " +
  "Você pode parar quando quiser. Você topa? Diga sim ou não.";

export const TEXTO_CAMERA =
  "Durante a consulta, posso usar a câmera da frente para olhar a boca e ensinar melhor. O vídeo não é gravado nem enviado para fora do celular, e a câmera desliga no fim da consulta. Vocês autorizam a câmera? Diga sim ou não.";

const PERGUNTAS: Record<Exclude<PassoCadastro, "fim">, string> = {
  apresentacao: `Olá! ${TRANSPARENCIA} Vou fazer algumas perguntas. Pode responder falando. Vamos começar?`,
  apelido: "Qual é o nome ou o apelido de quem vai fazer o treino de fala?",
  nascimento: `Em que mês e ano ele ou ela nasceu? Por exemplo: março de 2013. O Tuí atende jovens ${FAIXA_TEXTO}.`,
  adulto: "E qual é o seu nome, adulto responsável?",
  relacao: "Você é o que dele ou dela? Mãe, pai, avó, tia, irmã mais velha?",
  regiao: "Em que cidade e estado vocês moram?",
  consentimento: TEXTO_CONSENTIMENTO,
  assentimento: TEXTO_ASSENTIMENTO,
  camera: TEXTO_CAMERA,
};

const MESES = ["janeiro", "fevereiro", "marco", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"];

export function lerNascimento(texto: string, hoje = new Date()): string | null {
  const n = normalizar(texto);
  const ano = n.match(/\b(20\d{2})\b/)?.[1];
  const mesIdx = MESES.findIndex((m) => n.includes(m));
  const mesNum = n.match(/\b(0?[1-9]|1[0-2])\s*(\/|de)\s*20\d{2}\b/)?.[1];
  const mes = mesIdx >= 0 ? mesIdx + 1 : mesNum ? Number(mesNum) : null;
  if (!ano || !mes) return null;
  const nascimento = `${ano}-${String(mes).padStart(2, "0")}`;
  if (!dentroDaFaixa(idadeEmMeses(nascimento, hoje))) return null;
  return nascimento;
}

export function lerSimNao(texto: string): boolean | null {
  const n = normalizar(texto);
  if (/\b(nao|negativo|nunca|nem|jeito nenhum|deixa pra la|prefiro nao)\b/.test(n)) return false;
  // inclui jeitos comuns de adolescente dizer sim
  if (/\b(sim|autorizo|pode|claro|vamos|ok|uhum|aham|isso|quero|aceito|topo|bora|beleza|blz|fechou|suave|partiu|demorou|pode crer|ta bom|com certeza)\b/.test(n)) return true;
  return null;
}

const REGIOES: Array<[RegExp, string]> = [
  [/\b(para|belem|amazonas|manaus|acre|rio branco|amapa|macapa|roraima|boa vista|rondonia|porto velho|tocantins|palmas|santarem|maraba|parintins|tefe|cutias)\b/, "nortista"],
  [/\b(rio de janeiro|niteroi|carioca)\b/, "carioca"],
  [/\b(bahia|salvador|pernambuco|recife|ceara|fortaleza|maranhao|sao luis|piaui|teresina|paraiba|joao pessoa|rio grande do norte|natal|alagoas|maceio|sergipe|aracaju)\b/, "nordestino"],
  [/\b(rio grande do sul|porto alegre|santa catarina|florianopolis|parana|curitiba)\b/, "sulista"],
  [/\b(interior|goias|goiania|mato grosso|minas|sao paulo)\b/, "caipira"],
];

export function lerRegiao(texto: string): string {
  const n = normalizar(texto);
  for (const [re, falar] of REGIOES) if (re.test(n)) return falar;
  return "geral";
}

export interface ResultadoPasso {
  falas: string[];
  passo: PassoCadastro;
  criancaId?: string;
  apelido?: string;
}

/** Máquina do cadastro. Guarde a instância por conexão. */
export class Cadastro {
  passo: PassoCadastro = "apresentacao";
  private dados: { apelido?: string; nascimento?: string; adulto?: string; relacao?: string; falar?: string } = {};
  private criancaId?: string;
  private cuidadorId?: string;
  private tentativas = 0;
  private respostaDoResponsavel?: string;

  constructor(private readonly repo: Repositorio) {}

  private pergunta(p: PassoCadastro): string {
    return p === "fim" ? "" : PERGUNTAS[p].replaceAll("{nome}", this.dados.apelido ?? "");
  }

  comecar(): ResultadoPasso {
    return { falas: [PERGUNTAS.apresentacao], passo: this.passo };
  }

  responder(texto: string): ResultadoPasso {
    const t = texto.trim();
    const repetir = (dica: string): ResultadoPasso => {
      this.tentativas++;
      return { falas: [dica, this.pergunta(this.passo)], passo: this.passo };
    };
    const avancar = (p: PassoCadastro, extra: string[] = []): ResultadoPasso => {
      this.passo = p;
      this.tentativas = 0;
      return {
        falas: p === "fim" ? extra : [...extra, this.pergunta(p)],
        passo: p,
        criancaId: this.criancaId,
        apelido: p === "fim" ? this.dados.apelido : undefined,
      };
    };

    switch (this.passo) {
      case "apresentacao":
        return avancar("apelido");
      case "apelido": {
        const nome = t.replace(/^(o nome (dela|dele) e|ela se chama|ele se chama|e|chama)\s+/i, "").split(/\s+/).slice(0, 3).join(" ");
        if (!nome) return repetir("Não entendi o nome.");
        this.dados.apelido = nome.charAt(0).toUpperCase() + nome.slice(1);
        return avancar("nascimento");
      }
      case "nascimento": {
        const n = lerNascimento(t);
        if (!n) return repetir(`Não consegui entender o mês e o ano, ou a idade está fora da faixa. O Tuí atende jovens ${FAIXA_TEXTO}.`);
        this.dados.nascimento = n;
        return avancar("adulto");
      }
      case "adulto":
        this.dados.adulto = t.replace(/^(meu nome e|me chamo|sou (a|o))\s+/i, "").split(/\s+/).slice(0, 3).join(" ") || "Responsável";
        return avancar("relacao");
      case "relacao":
        this.dados.relacao = normalizar(t).split(" ").slice(-1)[0] || "responsavel";
        return avancar("regiao");
      case "regiao":
        this.dados.falar = lerRegiao(t);
        return avancar("consentimento");
      case "consentimento": {
        const s = lerSimNao(t);
        if (s === null) return repetir("Preciso de um sim ou um não.");
        this.respostaDoResponsavel = t;
        if (!s) {
          this.passo = "fim";
          return { falas: ["Tudo bem. Sem a sua autorização eu não faço a consulta. Se mudar de ideia, é só voltar."], passo: "fim" };
        }
        return avancar("assentimento");
      }
      case "assentimento": {
        const s = lerSimNao(t);
        if (s === null) return repetir("Preciso de um sim ou um não.");
        if (!s) {
          this.passo = "fim";
          return { falas: [`Tudo bem, ${this.dados.apelido}. A decisão também é sua. Se mudar de ideia, é só voltar.`], passo: "fim" };
        }
        const c = this.repo.criarCrianca({ apelido: this.dados.apelido!, nascimento: this.dados.nascimento!, falar: this.dados.falar ?? "geral", linguasDaCasa: ["português"] });
        const cu = this.repo.criarCuidador({ criancaId: c.id, nome: this.dados.adulto!, relacao: this.dados.relacao! });
        this.criancaId = c.id;
        this.cuidadorId = cu.id;
        this.repo.registrarConsentimento({ criancaId: c.id, cuidadorId: cu.id, tipo: "uso_do_servico", concedido: true, textoLido: TEXTO_CONSENTIMENTO, respostaTranscrita: this.respostaDoResponsavel ?? "sim" });
        this.repo.registrarConsentimento({ criancaId: c.id, cuidadorId: cu.id, tipo: "assentimento_do_jovem", concedido: true, textoLido: this.pergunta("assentimento"), respostaTranscrita: t });
        return avancar("camera");
      }
      case "camera": {
        const s = lerSimNao(t);
        if (s === null) return repetir("Preciso de um sim ou um não.");
        this.repo.registrarConsentimento({ criancaId: this.criancaId!, cuidadorId: this.cuidadorId!, tipo: "camera_na_consulta", concedido: s, textoLido: TEXTO_CAMERA, respostaTranscrita: t });
        return avancar("fim", [
          s ? "Combinado. A câmera só liga durante a consulta." : "Combinado. Vamos fazer só com a voz.",
          `Pronto, ${this.dados.adulto}! O cadastro de ${this.dados.apelido} está feito. A consulta é uma por dia, com um adulto junto. Quando quiser, toque no botão grande para começar.`,
        ]);
      }
      case "fim":
        return { falas: [], passo: "fim", criancaId: this.criancaId };
    }
  }
}
