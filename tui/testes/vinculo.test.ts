/** Segundo aparelho da família: código de 6 dígitos, 10 minutos, uma vez só. */
import { describe, it, expect } from "vitest";
import { Vinculos, digitosFalados, ERROS_POR_MINUTO } from "../src/titular/vinculo.js";

describe("Vínculo de outro celular", () => {
  it("o código serve uma vez só", () => {
    const v = new Vinculos();
    const c = v.emitir("jovem-1");
    expect(c).toMatch(/^\d{6}$/);
    expect(v.resgatar(`${c.slice(0, 3)} ${c.slice(3)}`)).toEqual({ criancaId: "jovem-1" });
    expect(v.resgatar(c)).toEqual({ erro: "invalido" });
  });
  it("vence em 10 minutos e o código novo anula o anterior", () => {
    let t = 0;
    const v = new Vinculos(() => t);
    const velho = v.emitir("j");
    const novo = v.emitir("j");
    if (velho !== novo) expect(v.resgatar(velho)).toEqual({ erro: "invalido" });
    t = 10 * 60_000 + 1;
    expect(v.resgatar(novo)).toEqual({ erro: "invalido" });
  });
  it("trava depois de muitos erros no servidor e destrava em um minuto", () => {
    let t = 0;
    const v = new Vinculos(() => t);
    const c = v.emitir("j");
    const errado = c === "000000" ? "111111" : "000000";
    for (let i = 0; i < ERROS_POR_MINUTO; i++) v.resgatar(errado);
    expect(v.resgatar(c)).toEqual({ erro: "bloqueado" });
    t = 61_000;
    expect(v.resgatar(c)).toEqual({ criancaId: "j" });
  });
  it("entende o código falado", () => {
    expect(digitosFalados("um dois três, quatro cinco meia")).toBe("123456");
    expect(digitosFalados("4 0 7 1 9 2")).toBe("407192");
  });
});
