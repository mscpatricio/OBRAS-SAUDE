/** Senha do site na versão de teste publicada. */
import { describe, it, expect } from "vitest";
import type { IncomingMessage } from "node:http";
import { PortaoDeAcesso, COOKIE } from "../src/servidor/acesso.js";

const req = (cookie?: string) => ({ headers: cookie ? { cookie } : {} }) as IncomingMessage;

describe("Portão de acesso", () => {
  it("só libera com o cookie emitido pela senha certa", () => {
    const p = new PortaoDeAcesso("segredo-123");
    expect(p.liberado(req())).toBe(false);
    expect(p.entrar("errada", "1.1.1.1", true)).toEqual({ erro: "Senha errada." });
    const r = p.entrar("segredo-123", "1.1.1.1", true);
    if (!("cookie" in r)) throw new Error("devia entrar");
    expect(r.cookie).toMatch(/HttpOnly/);
    expect(r.cookie).toMatch(/Secure/);
    expect(r.cookie).not.toContain("segredo-123");
    const valor = r.cookie.split(";")[0]!;
    expect(p.liberado(req(`outro=1; ${valor}`))).toBe(true);
    expect(p.liberado(req(`${COOKIE}=forjado`))).toBe(false);
    // outro servidor (outro segredo) não aceita o mesmo cookie
    expect(new PortaoDeAcesso("segredo-123").liberado(req(valor))).toBe(false);
  });

  it("bloqueia depois de 10 erros no mesmo minuto", () => {
    const p = new PortaoDeAcesso("s");
    for (let i = 0; i < 10; i++) p.entrar("x", "9.9.9.9", false, 1000);
    expect(p.entrar("s", "9.9.9.9", false, 2000)).toEqual({ erro: "Muitas tentativas. Espere um minuto." });
    expect("cookie" in p.entrar("s", "9.9.9.9", false, 70_000)).toBe(true);
    expect("cookie" in p.entrar("s", "8.8.8.8", false, 2000)).toBe(true);
  });
});
