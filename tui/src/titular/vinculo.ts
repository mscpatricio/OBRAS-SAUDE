/**
 * Segundo aparelho da mesma família (avó, irmã mais velha, vizinha que ajuda).
 * O aparelho que já tem a chave gera um código de 6 dígitos que vale 10
 * minutos e uma única vez. O novo aparelho digita ou fala o código e recebe
 * a sua própria chave. Tentativas erradas são limitadas.
 */
import { createHash, randomInt } from "node:crypto";

export const VALIDADE_MS = 10 * 60_000;
export const TENTATIVAS_POR_CONEXAO = 5;
/** Erros somados de todo o servidor por minuto: com 6 dígitos, chutar fica inviável. */
export const ERROS_POR_MINUTO = 30;

const resumo = (codigo: string) => createHash("sha256").update(codigo).digest("hex");

export class Vinculos {
  private codigos = new Map<string, { criancaId: string; ate: number }>();
  private erros: number[] = [];

  constructor(private readonly agora: () => number = Date.now) {}

  emitir(criancaId: string): string {
    this.limpar();
    // um código vivo por jovem
    for (const [k, v] of this.codigos) if (v.criancaId === criancaId) this.codigos.delete(k);
    let codigo: string;
    do codigo = String(randomInt(0, 1_000_000)).padStart(6, "0");
    while (this.codigos.has(resumo(codigo)));
    this.codigos.set(resumo(codigo), { criancaId, ate: this.agora() + VALIDADE_MS });
    return codigo;
  }

  /** Devolve o jovem e apaga o código, ou o motivo da recusa. */
  resgatar(digitado: string): { criancaId: string } | { erro: "bloqueado" | "invalido" } {
    this.limpar();
    if (this.erros.length >= ERROS_POR_MINUTO) return { erro: "bloqueado" };
    const codigo = digitado.replace(/\D/g, "");
    const achado = codigo.length === 6 ? this.codigos.get(resumo(codigo)) : undefined;
    if (!achado) {
      this.erros.push(this.agora());
      return { erro: "invalido" };
    }
    this.codigos.delete(resumo(codigo));
    return { criancaId: achado.criancaId };
  }

  private limpar() {
    const t = this.agora();
    for (const [k, v] of this.codigos) if (v.ate < t) this.codigos.delete(k);
    this.erros = this.erros.filter((e) => e > t - 60_000);
  }
}

/** "um dois três…" falado vira dígitos. */
const NUMEROS: Record<string, string> = {
  zero: "0", um: "1", uma: "1", dois: "2", duas: "2", tres: "3", três: "3", quatro: "4", cinco: "5",
  seis: "6", meia: "6", sete: "7", oito: "8", nove: "9",
};
export function digitosFalados(texto: string): string {
  return texto
    .toLowerCase()
    .split(/[\s,.;-]+/)
    .map((p) => NUMEROS[p] ?? p.replace(/\D/g, ""))
    .join("");
}
