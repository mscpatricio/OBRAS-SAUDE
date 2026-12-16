import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";
import path from "node:path";
import { CONSENT_SCOPES, type ConsentScopeName } from "./scopes";

/** Version shown to guardians right now. Bump when the text changes. */
export const CURRENT_CONSENT_TERM_VERSION = "v1";

export interface ConsentTerm {
  version: string;
  /** SHA-256 of the exact text shown, stored with every consent record. */
  hash: string;
  intro: string;
  scopes: Record<ConsentScopeName, string>;
  closing: string;
}

const MARKER = /<!-- scope: ([A-Z_]+) -->/g;

/** Splits the term into intro, one section per scope and a closing part. */
export function parseConsentTerm(version: string, text: string): ConsentTerm {
  const parts = text.split(MARKER);
  // parts = [intro, NAME, body, NAME, body, ...]
  const intro = parts[0].trim();
  const sections = new Map<string, string>();
  for (let i = 1; i < parts.length; i += 2) {
    sections.set(parts[i], parts[i + 1].trim());
  }
  const scopes = {} as Record<ConsentScopeName, string>;
  for (const scope of CONSENT_SCOPES) {
    const body = sections.get(scope);
    if (!body) {
      throw new Error(`Consent term ${version} has no section for ${scope}`);
    }
    scopes[scope] = body;
  }
  return {
    version,
    hash: createHash("sha256").update(text, "utf8").digest("hex"),
    intro,
    scopes,
    closing: sections.get("END") ?? "",
  };
}

export async function loadConsentTerm(version: string = CURRENT_CONSENT_TERM_VERSION): Promise<ConsentTerm> {
  if (!/^v\d+$/.test(version)) {
    throw new Error("Invalid consent term version");
  }
  const file = path.join(process.cwd(), "src", "content", "consent", `${version}.md`);
  return parseConsentTerm(version, await readFile(file, "utf8"));
}
