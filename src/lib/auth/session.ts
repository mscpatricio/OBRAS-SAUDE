import { cookies, headers } from "next/headers";
import { redirect } from "next/navigation";
import { listActiveMemberships } from "@/lib/db/memberships";
import {
  type AccessContext,
  type AuthenticatorLevel,
  type ContextResolution,
  resolveContext,
} from "./context";
import { COOKIE_MEMBERSHIP } from "./supabase/config";
import { createSupabaseServerClient } from "./supabase/server";

export type SessionResolution = ContextResolution | { kind: "signed-out" } | { kind: "auth-not-configured" };

async function requestMeta(): Promise<AccessContext["request"]> {
  const h = await headers();
  const forwarded = h.get("x-forwarded-for")?.split(",")[0]?.trim();
  return { ipAddress: forwarded || h.get("x-real-ip") || undefined, userAgent: h.get("user-agent") ?? undefined };
}

/** Reads the Supabase session and the selected clinic. Never trusts request bodies. */
export async function resolveSession(): Promise<SessionResolution> {
  // Read cookies first, unconditionally: this marks every caller as dynamic,
  // so Next.js never prerenders a session-dependent page at build time.
  const cookieStore = await cookies();
  const supabase = await createSupabaseServerClient();
  if (!supabase) {
    return { kind: "auth-not-configured" };
  }
  const { data, error } = await supabase.auth.getUser();
  if (error || !data.user) {
    return { kind: "signed-out" };
  }
  const { data: aal } = await supabase.auth.mfa.getAuthenticatorAssuranceLevel();
  const authenticatorLevel: AuthenticatorLevel = aal?.currentLevel === "aal2" ? "aal2" : "aal1";

  const resolution = resolveContext({
    userId: data.user.id,
    authenticatorLevel,
    memberships: await listActiveMemberships(data.user.id),
    selectedMembershipId: cookieStore.get(COOKIE_MEMBERSHIP)?.value,
  });
  if (resolution.kind === "ok") {
    return { ...resolution, context: { ...resolution.context, request: await requestMeta() } };
  }
  return resolution;
}

/**
 * `{ userId, clinicId, role }` of the current session, for pages and actions.
 * Redirects to login, clinic selection or MFA when the session is not ready.
 */
export async function getContext(): Promise<AccessContext> {
  const session = await resolveSession();
  switch (session.kind) {
    case "ok":
      return session.context;
    case "signed-out":
    case "auth-not-configured":
      redirect("/login");
    case "no-membership":
      redirect("/login?erro=sem-vinculo");
    case "select-clinic":
      redirect("/select-clinic");
    case "mfa-required":
      redirect("/mfa");
  }
}

/** Same, for API routes: null instead of a redirect (the route answers 401). */
export async function getApiContext(): Promise<AccessContext | null> {
  const session = await resolveSession();
  return session.kind === "ok" ? session.context : null;
}
