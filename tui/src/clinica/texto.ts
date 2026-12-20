/** Utilidades de texto em português, sem dependências. */

/** Minúsculas, sem acentos, espaços simples. */
export function normalizar(texto: string): string {
  return texto
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9\s]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

const NEGACOES = ["nao", "nunca", "nem", "jamais", "nenhum", "nenhuma", "sem"];

/**
 * Procura um padrão (já normalizado, pode ter várias palavras) e diz se
 * foi encontrado e se parece negado ("ele não engasga").
 * A negação é procurada nas até 3 palavras anteriores ao padrão.
 */
export function procurar(
  textoNormalizado: string,
  padrao: string,
): { achou: boolean; negado: boolean } {
  const palavras = textoNormalizado.split(" ");
  const alvo = padrao.split(" ");
  for (let i = 0; i + alvo.length <= palavras.length; i++) {
    let bate = true;
    for (let j = 0; j < alvo.length; j++) {
      const p = palavras[i + j] ?? "";
      const a = alvo[j] ?? "";
      // prefixo permite flexões: "engasg" casa "engasga", "engasgou"…
      if (a.endsWith("*") ? !p.startsWith(a.slice(0, -1)) : p !== a) {
        bate = false;
        break;
      }
    }
    if (bate) {
      const antes = palavras.slice(Math.max(0, i - 3), i);
      return { achou: true, negado: antes.some((w) => NEGACOES.includes(w)) };
    }
  }
  return { achou: false, negado: false };
}
