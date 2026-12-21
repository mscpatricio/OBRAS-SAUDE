import type { CodigoAlerta } from "../clinica/semaforo.js";

/** Nome do sinal para o profissional da rede, em linguagem de serviço. */
export const NOMES_DOS_SINAIS: Record<CodigoAlerta, string> = {
  degluticao: "Engasgo ou dificuldade para engolir",
  regressao: "Perda de fala que já tinha",
  protecao: "Possível violência ou situação de risco",
  autolesao: "Risco de se machucar",
  bullying: "Sofrimento com bullying",
  audicao: "Suspeita de perda auditiva",
  desenvolvimento_global: "Questão do desenvolvimento global",
  fluencia_com_sofrimento: "Gagueira com sofrimento",
  voz_persistente: "Rouquidão que não passa",
  estrutural_ou_motor: "Questão estrutural ou motora da boca",
};
