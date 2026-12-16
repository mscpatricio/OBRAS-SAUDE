import { describe, expect, it } from "vitest";
import { CONSENT_SCOPES } from "./scopes";
import { CURRENT_CONSENT_TERM_VERSION, loadConsentTerm, parseConsentTerm } from "./terms";

describe("consent term v1", () => {
  it("has one section per scope and a stable hash", async () => {
    const term = await loadConsentTerm();
    expect(term.version).toBe(CURRENT_CONSENT_TERM_VERSION);
    expect(term.hash).toMatch(/^[0-9a-f]{64}$/);
    for (const scope of CONSENT_SCOPES) {
      expect(term.scopes[scope].length).toBeGreaterThan(50);
    }
    expect((await loadConsentTerm()).hash).toBe(term.hash);
  });

  it("is clearly marked as a draft pending legal review", async () => {
    const term = await loadConsentTerm();
    expect(term.intro).toContain("RASCUNHO — revisar com jurídico");
  });

  it("covers the points required by spec 7.2", async () => {
    const term = await loadConsentTerm();
    const all = [term.intro, ...Object.values(term.scopes), term.closing].join("\n");
    expect(all).toMatch(/não pode ser anonimizado/);
    expect(all).toMatch(/fora do Brasil/);
    expect(all).toMatch(/transferência internacional/);
    expect(all).toMatch(/30 dias/);
    expect(all).toMatch(/20 anos/);
    expect(all).toMatch(/Retirar autorização/);
    expect(all).toMatch(/OpenAI|Deepgram/);
    expect(all).toMatch(/Anthropic/);
  });

  it("fails loudly if a scope section is missing", () => {
    expect(() => parseConsentTerm("vX", "intro\n<!-- scope: AI_PROCESSING -->\ntexto")).toThrow(/SCHOOL_SHARING/);
  });

  it("rejects path-like versions", async () => {
    await expect(loadConsentTerm("../../etc/passwd")).rejects.toThrow(/Invalid/);
  });

  it("changes the hash when the text changes", () => {
    const base = CONSENT_SCOPES.map((s) => `<!-- scope: ${s} -->\ntexto ${s}`).join("\n");
    expect(parseConsentTerm("v9", `a\n${base}`).hash).not.toBe(parseConsentTerm("v9", `b\n${base}`).hash);
  });
});
