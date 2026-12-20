/**
 * Versão congelada das regras clínicas.
 * Toda decisão, alerta e plano grava esta versão (Seção 11 do roteiro).
 *
 * `revisadoPorEspecialistas` fica `false` até a revisão formal da Seção 2:
 * as tabelas de idade de aquisição e de processos fonológicos abaixo são
 * aproximações da literatura brasileira e PRECISAM ser revisadas e assinadas
 * por fonoaudiólogos contratados pelo projeto antes de qualquer uso com
 * crianças fora de pesquisa.
 */
export const REGRAS = {
  versao: "2026.12.0-rascunho",
  revisadoPorEspecialistas: false,
} as const;
