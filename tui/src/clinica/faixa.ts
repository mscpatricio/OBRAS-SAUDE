/**
 * Faixa etária do serviço: 10 a 17 anos (decisão do projeto, acima do roteiro
 * original de 2 a 12). Fica num lugar só: cadastro, abertura de consulta,
 * Receituário e regras clínicas leem daqui.
 */
export const IDADE_MIN_MESES = 10 * 12;
export const IDADE_MAX_MESES = 17 * 12 + 11;
export const FAIXA_TEXTO = "de 10 a 17 anos";

export function idadeEmMeses(nascimento: string, hoje: Date): number {
  const [a, m] = nascimento.split("-").map(Number);
  return (hoje.getFullYear() - (a ?? 0)) * 12 + (hoje.getMonth() + 1 - (m ?? 1));
}

export function dentroDaFaixa(meses: number): boolean {
  return meses >= IDADE_MIN_MESES && meses <= IDADE_MAX_MESES;
}

/** A partir de 12 anos o ECA trata como adolescente; abaixo, criança. Só muda o tom das falas. */
export function ehAdolescente(meses: number): boolean {
  return meses >= 12 * 12;
}
