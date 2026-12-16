import { hasActiveConsentRecord } from "@/lib/db/consent";
import type { ConsentScopeName } from "./scopes";

export { CONSENT_SCOPES, CONSENT_SCOPE_LABELS, type ConsentScopeName } from "./scopes";

/**
 * Consent gate (spec 3/Module B and 7). Call before any external AI call or any
 * sharing; revocation takes effect on the next call, with no caching.
 */
export async function hasActiveConsent(patientId: string, scope: ConsentScopeName): Promise<boolean> {
  return hasActiveConsentRecord(patientId, scope);
}
