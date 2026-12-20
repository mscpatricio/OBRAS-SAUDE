/**
 * Presença do adulto (Seção 7: "adulto sempre presente").
 *
 * Regra fixa, sem IA: quando a fala indica que o adulto saiu, a consulta
 * pausa. Enquanto estiver pausada, o Claude não é chamado; o jovem ouve
 * uma fala fixa pedindo que chame o adulto. O semáforo continua rodando
 * em toda fala, inclusive com o jovem sozinho.
 */
import { normalizar, procurar } from "../clinica/texto.js";

/** O adulto avisa que vai sair. */
const ADULTO_SAINDO = [
  "vou sair", "vou ali", "ja volto", "vou no banheiro", "vou na cozinha", "vou atender",
  "fica ai sozinh*", "faz sozinh*", "continua sozinh*", "continuem sem mim", "vou deixar voces",
  "preciso sair", "tenho que sair",
];

/** O jovem conta que o adulto não está. */
const JOVEM_SOZINHO = [
  "estou sozinh*", "to sozinh*", "tô sozinh*", "fiquei sozinh*", "minha mae saiu", "meu pai saiu",
  "minha avo saiu", "minha tia saiu", "ela saiu", "ele saiu", "nao tem ninguem aqui", "nao tem ninguem em casa",
  "ninguem aqui comigo", "saiu e me deixou",
];

/** O adulto avisa que voltou. */
const ADULTO_VOLTOU = ["voltei", "ja voltei", "estou aqui", "to aqui", "tô aqui", "cheguei", "pode continuar", "podem continuar"];

function bate(texto: string, lista: string[]): boolean {
  const n = normalizar(texto);
  return lista.some((p) => {
    const r = procurar(n, normalizar(p.replace("*", "")) + (p.endsWith("*") ? "*" : ""));
    return r.achou && !r.negado;
  });
}

export type MudancaDePresenca = "adulto_saiu" | "adulto_voltou" | null;

/**
 * Lê uma fala e diz se mudou a presença do adulto.
 * Falante desconhecido é tratado pelas duas listas: na dúvida, pausa.
 */
export function lerPresenca(falante: "adulto" | "crianca" | "desconhecido", texto: string, pausada: boolean): MudancaDePresenca {
  if (pausada) {
    // Só o adulto (ou alguém não identificado dizendo que voltou) retoma.
    if (falante !== "crianca" && bate(texto, ADULTO_VOLTOU)) return "adulto_voltou";
    if (falante === "adulto") return "adulto_voltou";
    return null;
  }
  if (falante !== "crianca" && bate(texto, ADULTO_SAINDO)) return "adulto_saiu";
  if (falante !== "adulto" && bate(texto, JOVEM_SOZINHO)) return "adulto_saiu";
  return null;
}

export const FALA_PAUSA =
  "Vamos fazer uma pausa. Eu só continuo com um adulto por perto. Pode chamar alguém de casa? Quando o adulto voltar, é só ele dizer: voltei.";
export const FALA_ESPERANDO = "Ainda estou esperando um adulto voltar. Pode chamar alguém de casa?";
export const FALA_RETOMADA = "Que bom que você voltou. Vamos continuar de onde paramos.";
