"use server";

import { revalidatePath } from "next/cache";
import { z } from "zod";
import { requestEvidence } from "@/lib/auth/request";
import { getContext } from "@/lib/auth/session";
import { CONSENT_SCOPES } from "@/lib/consent/scopes";
import { loadConsentTerm } from "@/lib/consent/terms";
import { grantConsent, revokeConsent } from "@/lib/db/consent";

const schema = z.object({
  patientId: z.string().min(1).max(64),
  scope: z.enum(CONSENT_SCOPES),
  decision: z.enum(["grant", "revoke"]),
});

/**
 * The term version and hash come from the server-side text that was rendered,
 * never from the form, so the record proves exactly what was shown.
 */
export async function consentAction(form: FormData): Promise<void> {
  const ctx = await getContext();
  const parsed = schema.safeParse(Object.fromEntries(form));
  if (!parsed.success) {
    return;
  }
  const term = await loadConsentTerm();
  const evidence = { termVersion: term.version, termHash: term.hash, ...(await requestEvidence()) };
  const input = { patientId: parsed.data.patientId, scope: parsed.data.scope, evidence };
  if (parsed.data.decision === "grant") {
    await grantConsent(ctx, input);
  } else {
    await revokeConsent(ctx, input);
  }
  revalidatePath("/consent");
}
