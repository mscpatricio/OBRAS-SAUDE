/**
 * Questionários da avaliação para jovens de 10 a 17 anos:
 * anamnese ao adulto, autorrelato do próprio jovem, risco auditivo e marcos de
 * comunicação social. Itens PRÓPRIOS, em linguagem simples, feitos para resposta
 * sim/não por voz. Não reproduzem nenhum instrumento com direito autoral.
 * Rascunho para validação. `{nome}` é trocado pelo nome do jovem.
 */
import type { RespostasSemaforo } from "../clinica/semaforo.js";

export type Destinatario = "adulto" | "jovem";

export interface ItemSimNao {
  id: string;
  pergunta: string;
  idadeMinMeses?: number;
  /** A quem a pergunta é feita (padrão: adulto). */
  para?: Destinatario;
  /** Qual resposta indica risco. */
  respostaDeRisco?: boolean;
  /** Campo do semáforo alimentado diretamente pela resposta de risco. */
  campoSemaforo?: keyof RespostasSemaforo;
}

export interface ItemAberto {
  id: string;
  pergunta: string;
  para?: Destinatario;
}

export const ANAMNESE_SIM_NAO: ItemSimNao[] = [
  { id: "A01", pergunta: "{nome} nasceu antes do tempo, ou ficou internado ou internada logo depois de nascer?", respostaDeRisco: true },
  { id: "A02", pergunta: "{nome} come e bebe sem engasgar e sem tossir?", respostaDeRisco: false, campoSemaforo: "engasgoOuTosseAoComer" },
  { id: "A03", pergunta: "{nome} tem dor de ouvido ou pus saindo do ouvido muitas vezes?", respostaDeRisco: true, campoSemaforo: "secrecaoOuDorDeOuvidoFrequente" },
  { id: "A04", pergunta: "Algum profissional já disse que {nome} tem fenda no lábio ou no céu da boca?", respostaDeRisco: true, campoSemaforo: "fissuraOuAlteracaoEstrutural" },
  { id: "A05", pergunta: "{nome} deixou de fazer alguma coisa que já fazia bem, como falar, ler ou conversar do jeito de antes?", respostaDeRisco: true, campoSemaforo: "perdeuHabilidade" },
  { id: "A06", pergunta: "A voz de {nome} fica rouca muitas vezes, por semanas seguidas?", respostaDeRisco: true },
  { id: "A07", pergunta: "Quando {nome} fala, a fala trava, repete pedaços da palavra ou faz força para sair?", respostaDeRisco: true },
  { id: "A08", pergunta: "Alguém da família teve dificuldade para falar, ler ou ouvir?", respostaDeRisco: true },
  { id: "A09", pergunta: "{nome} está indo à escola?", respostaDeRisco: false },
  { id: "A10", pergunta: "Em casa vocês falam outra língua além do português?" },
  { id: "A11", pergunta: "{nome} tem dificuldade para ler ou escrever, ou já repetiu de ano?", respostaDeRisco: true },
  { id: "A12", pergunta: "{nome} já fez fonoaudiologia antes?" },
];

export const ANAMNESE_ABERTAS: ItemAberto[] = [
  { id: "B01", pergunta: "O que mais preocupa você na fala de {nome}? Pode contar do seu jeito." },
  { id: "B02", pergunta: "Desde quando você percebe isso?" },
  { id: "B03", pergunta: "{nome}, agora é com você: o que você gostaria de melhorar no jeito de falar?", para: "jovem" },
];

/** Perguntas feitas ao próprio jovem. A opinião dele conta tanto quanto a do adulto. */
export const AUTORRELATO: ItemSimNao[] = [
  { id: "J01", pergunta: "{nome}, as pessoas de fora de casa entendem bem o que você fala?", para: "jovem", respostaDeRisco: false },
  { id: "J02", pergunta: "Você deixa de falar ou evita certas palavras porque acha que vai travar ou errar?", para: "jovem", respostaDeRisco: true },
  { id: "J03", pergunta: "Quando você fica nervoso ou nervosa, a fala trava ou repete pedaços?", para: "jovem", respostaDeRisco: true },
  { id: "J04", pergunta: "Alguém fica zoando ou implicando com você por causa do seu jeito de falar?", para: "jovem", respostaDeRisco: true, campoSemaforo: "sofreBullying" },
  { id: "J05", pergunta: "Ler em voz alta na escola é difícil para você?", para: "jovem", respostaDeRisco: true },
  { id: "J06", pergunta: "Sua voz fica rouca ou cansada no fim do dia?", para: "jovem", respostaDeRisco: true },
];

export const RISCO_AUDITIVO: ItemSimNao[] = [
  { id: "H01", pergunta: "Quando você chama {nome} de outro cômodo, sem ver você, costuma responder?", respostaDeRisco: false, campoSemaforo: "naoReageASons" },
  { id: "H02", pergunta: "{nome} pede muito para repetir o que foi dito, ou diz 'hã?'", respostaDeRisco: true },
  { id: "H03", pergunta: "{nome} usa fone de ouvido em volume bem alto, por muitas horas?", respostaDeRisco: true },
  { id: "H04", pergunta: "{nome} reclama de zumbido, um chiado no ouvido?", respostaDeRisco: true },
  { id: "H05", pergunta: "{nome} deixa a televisão ou o celular num volume que incomoda os outros?", respostaDeRisco: true },
];

/** Comunicação social. Risco quando a resposta é "não" (salvo indicado). */
export const MARCOS: ItemSimNao[] = [
  { id: "M01", pergunta: "{nome} olha para as pessoas e espera a vez de falar numa conversa?", respostaDeRisco: false },
  { id: "M02", pergunta: "{nome} tem amigos ou amigas com quem conversa?", respostaDeRisco: false },
  { id: "M03", pergunta: "{nome} entende piadas, ironias ou frases com duplo sentido?", respostaDeRisco: false },
  { id: "M04", pergunta: "{nome} consegue contar uma história ou um acontecimento de um jeito que dá para entender?", respostaDeRisco: false },
  { id: "M05", pergunta: "{nome} fica muito preso ou presa a um assunto ou rotina, e fica muito nervoso ou nervosa se mudar?", respostaDeRisco: true },
  { id: "M06", pergunta: "{nome} muda o jeito de falar conforme a pessoa, como com um professor ou com um amigo?", respostaDeRisco: false },
  { id: "M07", pergunta: "{nome} entende uma explicação mais longa, na escola ou em casa, sem precisar repetir várias vezes?", respostaDeRisco: false },
  { id: "M08", pergunta: "{nome} acha as palavras certas quando quer explicar alguma coisa?", respostaDeRisco: false },
];

/** Itens que, quando em risco, contam para o sinal de desenvolvimento global do semáforo. */
export const MARCOS_DE_INTERACAO = new Set(["M01", "M02", "M03", "M05", "M06"]);
/** Itens que apontam para a linguagem (compreensão, expressão, narrativa). */
export const MARCOS_DE_LINGUAGEM = ["M04", "M07", "M08"];

export function itensParaIdade<T extends ItemSimNao>(itens: T[], idadeMeses: number): T[] {
  return itens.filter((i) => (i.idadeMinMeses ?? 0) <= idadeMeses);
}
