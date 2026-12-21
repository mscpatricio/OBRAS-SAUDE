/**
 * Cadastro inteiro por voz (aceite da Fase 1): o sistema pergunta em áudio,
 * o adulto responde falando. Roteiro fixo, sem IA generativa.
 */
import { normalizar } from "../clinica/texto.js";
import { TRANSPARENCIA } from "./prompt.js";
import type { Repositorio } from "../armazenamento/repositorio.js";
import { idadeEmMeses, dentroDaFaixa, FAIXA_TEXTO } from "../clinica/faixa.js";
import { digitosFalados } from "../titular/vinculo.js";

export type PassoCadastro = "apresentacao" | "apelido" | "nascimento" | "adulto" | "relacao" | "regiao" | "consentimento" | "assentimento" | "camera" | "telefone" | "fim";

export const TEXTO_CONSENTIMENTO =
  "Para usar o Tuí, você autoriza que o sistema ouça o jovem e o adulto durante as consultas, guarde por pouco tempo o que for preciso para acompanhar a evolução, " +
  "e nunca use a voz dele ou dela para outra coisa sem pedir de novo. Você pode desistir quando quiser. Você é a pessoa responsável e autoriza? Diga sim ou não.";

/** Assentimento: o próprio jovem também decide (ECA, direito de ser ouvido). Lido para ele. */
export const TEXTO_ASSENTIMENTO =
  "Agora a pergunta é para você, {nome}. Eu vou te ouvir durante as consultas para ajudar no treino da fala. " +
  "Se alguma coisa que você contar mostrar que você corre perigo, eu vou orientar o adulto a buscar ajuda, porque a sua segurança vem primeiro. " +
  "Você pode parar quando quiser. Você topa? Diga sim ou não.";

/** Com a retaguarda ligada, a família e o jovem ficam sabendo ANTES que um profissional pode ser avisado. */
export const FRASE_AVISO_A_REDE =
  "Se aparecer um sinal de perigo, como violência ou risco de o jovem se machucar, um profissional da saúde da sua cidade é avisado para ajudar a família.";
export const TEXTO_CONSENTIMENTO_COM_REDE = TEXTO_CONSENTIMENTO.replace("Você pode desistir", `${FRASE_AVISO_A_REDE} Você pode desistir`);
export const TEXTO_ASSENTIMENTO_COM_REDE = TEXTO_ASSENTIMENTO.replace(
  "eu vou orientar o adulto a buscar ajuda,",
  "eu vou orientar o adulto a buscar ajuda e um profissional da saúde da sua cidade vai ser avisado,",
);
export const TEXTO_TELEFONE =
  "Última pergunta. Se aparecer um sinal de perigo, um profissional da saúde da cidade pode ligar para vocês. Quer deixar um telefone com DDD? Pode falar os números, ou dizer não.";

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
  telefone: TEXTO_TELEFONE,
};

/** Telefone brasileiro com DDD (10 ou 11 dígitos), a partir do que foi falado ou digitado. */
export function lerTelefone(texto: string): string | null {
  const d = digitosFalados(texto).replace(/^0+/, "").replace(/^55(?=\d{10,11}$)/, "");
  return d.length === 10 || d.length === 11 ? d : null;
}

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
  private dados: { apelido?: string; nascimento?: string; adulto?: string; relacao?: string; falar?: string; municipio?: string } = {};
  private criancaId?: string;
  private cuidadorId?: string;
  private tentativas = 0;
  private respostaDoResponsavel?: string;

  constructor(private readonly repo: Repositorio) {}

  private get comRede() {
    return this.repo.retaguardaLigada;
  }

  private pergunta(p: PassoCadastro): string {
    if (p === "fim") return "";
    const texto =
      p === "consentimento" && this.comRede ? TEXTO_CONSENTIMENTO_COM_REDE : p === "assentimento" && this.comRede ? TEXTO_ASSENTIMENTO_COM_REDE : PERGUNTAS[p];
    return texto.replaceAll("{nome}", this.dados.apelido ?? "");
  }

  private despedida() {
    return `Pronto, ${this.dados.adulto}! O cadastro de ${this.dados.apelido} está feito. A consulta é uma por dia, com um adulto junto. Quando quiser, toque no botão grande para começar.`;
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
        this.dados.municipio = t.replace(/\s+/g, " ").slice(0, 80) || undefined;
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
        const c = this.repo.criarCrianca({
          apelido: this.dados.apelido!,
          nascimento: this.dados.nascimento!,
          falar: this.dados.falar ?? "geral",
          linguasDaCasa: ["português"],
          municipio: this.dados.municipio,
        });
        const cu = this.repo.criarCuidador({ criancaId: c.id, nome: this.dados.adulto!, relacao: this.dados.relacao! });
        this.criancaId = c.id;
        this.cuidadorId = cu.id;
        const termo = this.pergunta("consentimento");
        this.repo.registrarConsentimento({ criancaId: c.id, cuidadorId: cu.id, tipo: "uso_do_servico", concedido: true, textoLido: termo, respostaTranscrita: this.respostaDoResponsavel ?? "sim" });
        if (this.comRede) {
          // o mesmo "sim" ao termo que trazia a frase do aviso à rede
          this.repo.registrarConsentimento({ criancaId: c.id, cuidadorId: cu.id, tipo: "aviso_a_rede", concedido: true, textoLido: termo, respostaTranscrita: this.respostaDoResponsavel ?? "sim" });
        }
        this.repo.registrarConsentimento({ criancaId: c.id, cuidadorId: cu.id, tipo: "assentimento_do_jovem", concedido: true, textoLido: this.pergunta("assentimento"), respostaTranscrita: t });
        return avancar("camera");
      }
      case "camera": {
        const s = lerSimNao(t);
        if (s === null) return repetir("Preciso de um sim ou um não.");
        this.repo.registrarConsentimento({ criancaId: this.criancaId!, cuidadorId: this.cuidadorId!, tipo: "camera_na_consulta", concedido: s, textoLido: TEXTO_CAMERA, respostaTranscrita: t });
        const combinado = s ? "Combinado. A câmera só liga durante a consulta." : "Combinado. Vamos fazer só com a voz.";
        return this.comRede ? avancar("telefone", [combinado]) : avancar("fim", [combinado, this.despedida()]);
      }
      case "telefone": {
        const tel = lerTelefone(t);
        if (tel) {
          this.repo.atualizarCuidador(this.cuidadorId!, { telefone: tel });
          return avancar("fim", ["Anotei o telefone. Ele só é usado se aparecer um sinal de perigo.", this.despedida()]);
        }
        if (lerSimNao(t) === false || this.tentativas >= 1) {
          return avancar("fim", ["Tudo bem, sem telefone.", this.despedida()]);
        }
        return repetir("Não entendi o número. Fale o DDD e o número, ou diga não.");
      }
      case "fim":
        return { falas: [], passo: "fim", criancaId: this.criancaId };
    }
  }
}
