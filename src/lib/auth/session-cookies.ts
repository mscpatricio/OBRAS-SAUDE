import { cookies } from "next/headers";
import { listActiveMemberships } from "@/lib/db/memberships";
import { isProfessionalRole } from "./context";
import { COOKIE_LAST_SEEN, COOKIE_MEMBERSHIP, COOKIE_PROFESSIONAL } from "./supabase/config";

const baseOptions = {
  httpOnly: true,
  secure: process.env.NODE_ENV === "production",
  sameSite: "lax" as const,
  path: "/",
};

/**
 * Called right after sign-in. Marks the session as "professional" when the
 * user has any CLINIC_ADMIN/THERAPIST membership, so the proxy applies the
 * 30-minute inactivity timeout (spec 2.4). Only server actions and route
 * handlers may call this (cookies are read-only in Server Components).
 */
export async function markSignedIn(userId: string): Promise<void> {
  const memberships = await listActiveMemberships(userId);
  const store = await cookies();
  store.set(COOKIE_LAST_SEEN, String(Date.now()), baseOptions);
  if (memberships.some((m) => isProfessionalRole(m.role))) {
    store.set(COOKIE_PROFESSIONAL, "1", baseOptions);
  } else {
    store.delete(COOKIE_PROFESSIONAL);
  }
  if (memberships.length === 1) {
    store.set(COOKIE_MEMBERSHIP, memberships[0].id, baseOptions);
  } else {
    store.delete(COOKIE_MEMBERSHIP);
  }
}

export async function selectMembershipCookie(membershipId: string): Promise<void> {
  const store = await cookies();
  store.set(COOKIE_MEMBERSHIP, membershipId, baseOptions);
}

export async function clearSessionCookies(): Promise<void> {
  const store = await cookies();
  for (const name of [COOKIE_MEMBERSHIP, COOKIE_PROFESSIONAL, COOKIE_LAST_SEEN]) {
    store.delete(name);
  }
}
