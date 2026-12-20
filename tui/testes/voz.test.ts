/**
 * Transcrição no servidor e chave do aparelho.
 * O teste com o Whisper de verdade baixa o modelo (centenas de MB) e só roda com TUI_TESTE_WHISPER=1.
 */
import { describe, it, expect } from "vitest";
import { readFileSync } from "node:fs";
import { decodificar, temVoz, WhisperLocal, ErroDeAudio } from "../src/voz/transcricao.js";
import { Repositorio } from "../src/armazenamento/repositorio.js";
import { normalizar } from "../src/clinica/texto.js";

const audio = (nome: string) => readFileSync(new URL(`./audio/${nome}`, import.meta.url));

describe("Decodificação em memória", () => {
  it("lê Opus e devolve PCM 16 kHz", async () => {
    const pcm = await decodificar(audio("escola.webm"));
    expect(pcm.length / 16000).toBeGreaterThan(2);
    expect(pcm.length / 16000).toBeLessThan(6);
    expect(temVoz(pcm)).toBe(true);
  });
  it("silêncio não vai para o modelo", async () => {
    expect(temVoz(await decodificar(audio("silencio.webm")))).toBe(false);
  });
  it("recusa lixo, vazio e áudio grande demais", async () => {
    await expect(decodificar(Buffer.from("não é áudio"))).rejects.toBeInstanceOf(ErroDeAudio);
    await expect(decodificar(Buffer.alloc(0))).rejects.toBeInstanceOf(ErroDeAudio);
    await expect(decodificar(Buffer.alloc(300 * 1024))).rejects.toThrow(/grande demais/);
  });
});

describe.runIf(process.env.TUI_TESTE_WHISPER === "1")("Whisper local", () => {
  const w = new WhisperLocal();
  it("transcreve pt-BR e a regra de presença entende", { timeout: 600_000 }, async () => {
    const r = await w.transcrever(audio("sozinho.webm"));
    expect(normalizar(r.texto)).toContain("estou sozinho");
    const escola = await w.transcrever(audio("escola.webm"));
    expect(normalizar(escola.texto)).toContain("escola");
    const nada = await w.transcrever(audio("silencio.webm"));
    expect(nada.texto).toBe("");
  });
});

describe("Chave do aparelho", () => {
  it("só a chave emitida para aquele jovem autoriza", () => {
    const repo = new Repositorio();
    const a = repo.criarCrianca({ apelido: "A", nascimento: "2013-01", falar: "geral", linguasDaCasa: [] });
    const b = repo.criarCrianca({ apelido: "B", nascimento: "2013-01", falar: "geral", linguasDaCasa: [] });
    const chave = repo.emitirChaveDeAparelho(a.id);
    expect(chave.length).toBeGreaterThanOrEqual(40);
    expect(repo.aparelhoAutorizado(a.id, chave)).toBe(true);
    expect(repo.aparelhoAutorizado(b.id, chave)).toBe(false);
    expect(repo.aparelhoAutorizado(a.id, undefined)).toBe(false);
    expect(repo.aparelhoAutorizado(a.id, chave.slice(0, -1) + (chave.endsWith("A") ? "B" : "A"))).toBe(false);
    expect(JSON.stringify(repo.exportarDadosDoJovem(a.id))).not.toContain(chave);
    repo.eliminarDadosDoJovem(a.id);
    expect(repo.aparelhoAutorizado(a.id, chave)).toBe(false);
  });
});
