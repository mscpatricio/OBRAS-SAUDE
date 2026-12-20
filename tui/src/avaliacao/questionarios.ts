/**
 * Questionários ao adulto (anamnese, risco auditivo, marcos do desenvolvimento).
 * Itens PRÓPRIOS, em linguagem simples, feitos para resposta sim/não por voz.
 * Não reproduzem nenhum instrumento com direito autoral. Rascunho para validação.
 */
import type { RespostasSemaforo } from "../clinica/semaforo.js";

export interface ItemSimNao {
  id: string;
  pergunta: string;
  idadeMinMeses?: number;
  /** Qual resposta indica risco. */
  respostaDeRisco?: boolean;
  /** Campo do semáforo alimentado diretamente pela resposta de risco. */
  campoSemaforo?: keyof RespostasSemaforo;
}

export interface ItemAberto {
  id: string;
  pergunta: string;
}

export const ANAMNESE_SIM_NAO: ItemSimNao[] = [
  { id: "A01", pergunta: "A criança nasceu antes do tempo, ou ficou internada logo depois de nascer?", respostaDeRisco: true },
  { id: "A02", pergunta: "Ela come e bebe sem engasgar e sem tossir?", respostaDeRisco: false, campoSemaforo: "engasgoOuTosseAoComer" },
  { id: "A03", pergunta: "Ela já teve dor de ouvido ou pus saindo do ouvido muitas vezes?", respostaDeRisco: true, campoSemaforo: "secrecaoOuDorDeOuvidoFrequente" },
  { id: "A04", pergunta: "Algum profissional já disse que ela tem fenda no lábio ou no céu da boca?", respostaDeRisco: true, campoSemaforo: "fissuraOuAlteracaoEstrutural" },
  { id: "A05", pergunta: "Ela deixou de fazer alguma coisa que já fazia, como falar palavras ou brincar do jeito de antes?", respostaDeRisco: true, campoSemaforo: "perdeuHabilidade" },
  { id: "A06", pergunta: "A voz dela fica rouca muitas vezes, por semanas seguidas?", respostaDeRisco: true },
  { id: "A07", pergunta: "Quando ela fala, a fala trava, ela repete pedaços da palavra ou faz força?", respostaDeRisco: true },
  { id: "A08", pergunta: "Alguém da família teve dificuldade para falar ou para ouvir quando criança?", respostaDeRisco: true },
  { id: "A09", pergunta: "Ela vai à creche ou à escola?" },
  { id: "A10", pergunta: "Em casa vocês falam outra língua além do português?" },
];

export const ANAMNESE_ABERTAS: ItemAberto[] = [
  { id: "B01", pergunta: "O que mais preocupa você na fala da criança? Pode contar do seu jeito." },
  { id: "B02", pergunta: "Com que idade ela falou as primeiras palavras?" },
  { id: "B03", pergunta: "Quem vai fazer as brincadeiras com ela no dia a dia, e em que hora do dia fica melhor?" },
];

export const RISCO_AUDITIVO: ItemSimNao[] = [
  { id: "H01", pergunta: "Quando você chama de outro cômodo, sem ela ver você, ela costuma responder?", respostaDeRisco: false, campoSemaforo: "naoReageASons" },
  { id: "H02", pergunta: "Ela se assusta ou olha quando tem um barulho forte, como porta batendo?", respostaDeRisco: false, campoSemaforo: "naoReageASons" },
  { id: "H03", pergunta: "Ela pede para aumentar muito o volume da televisão ou do celular?", respostaDeRisco: true },
  { id: "H04", pergunta: "Ela costuma dizer 'hã?' ou pedir para repetir?", respostaDeRisco: true },
  { id: "H05", pergunta: "Ela fez o teste da orelhinha quando nasceu e você sabe que deu normal?", respostaDeRisco: false },
];

/** Marcos de comunicação e interação. Risco quando a resposta é "não" (salvo indicado). */
export const MARCOS: ItemSimNao[] = [
  { id: "M01", pergunta: "Ela olha para o seu rosto quando vocês conversam ou brincam?", idadeMinMeses: 12, respostaDeRisco: false },
  { id: "M02", pergunta: "Ela aponta com o dedo para mostrar a você alguma coisa que achou interessante?", idadeMinMeses: 18, respostaDeRisco: false },
  { id: "M03", pergunta: "Ela atende quando você chama pelo nome?", idadeMinMeses: 12, respostaDeRisco: false },
  { id: "M04", pergunta: "Ela imita o que você faz, como bater palma ou dar tchau?", idadeMinMeses: 15, respostaDeRisco: false },
  { id: "M05", pergunta: "Ela brinca de faz de conta, como dar comida para a boneca ou fingir que fala no telefone?", idadeMinMeses: 24, respostaDeRisco: false },
  { id: "M06", pergunta: "Ela fala pelo menos umas vinte palavras diferentes?", idadeMinMeses: 24, respostaDeRisco: false },
  { id: "M07", pergunta: "Ela junta duas palavras, como 'quer água' ou 'mamãe vem'?", idadeMinMeses: 27, respostaDeRisco: false },
  { id: "M08", pergunta: "Ela se interessa por outras crianças, olha e chega perto delas?", idadeMinMeses: 24, respostaDeRisco: false },
  { id: "M09", pergunta: "Ela entende pedidos simples sem você mostrar com a mão, como 'pega o sapato'?", idadeMinMeses: 24, respostaDeRisco: false },
  { id: "M10", pergunta: "Pessoas de fora da família entendem a maior parte do que ela fala?", idadeMinMeses: 48, respostaDeRisco: false },
  { id: "M11", pergunta: "Ela conta para você uma coisa que aconteceu, com começo e fim?", idadeMinMeses: 54, respostaDeRisco: false },
  { id: "M12", pergunta: "Ela fica muito presa a uma rotina ou a um objeto, e fica muito nervosa se mudar?", idadeMinMeses: 24, respostaDeRisco: true },
];

/** Itens que, quando em risco, contam para o sinal de desenvolvimento global do semáforo. */
export const MARCOS_DE_INTERACAO = new Set(["M01", "M02", "M03", "M04", "M05", "M08", "M12"]);

export function itensParaIdade<T extends ItemSimNao>(itens: T[], idadeMeses: number): T[] {
  return itens.filter((i) => (i.idadeMinMeses ?? 0) <= idadeMeses);
}
