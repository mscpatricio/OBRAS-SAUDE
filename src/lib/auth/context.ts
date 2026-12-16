import { z } from "zod";

export const ROLES = ["CLINIC_ADMIN", "THERAPIST", "PARENT", "TEACHER"] as const;
export type AppRole = (typeof ROLES)[number];

/** Roles that must use MFA and get the 30-minute inactivity timeout (spec 2.4). */
export const PROFESSIONAL_ROLES: readonly AppRole[] = ["CLINIC_ADMIN", "THERAPIST"];

export function isProfessionalRole(role: AppRole): boolean {
  return PROFESSIONAL_ROLES.includes(role);
}

/**
 * Who is asking, always derived from the session — never from the request body
 * (spec 2.3, rule 1). Every helper in src/lib/db requires one.
 */
export interface AccessContext {
  userId: string;
  clinicId: string;
  role: AppRole;
  /** For AuditLog only. Never used for authorization. */
  request?: { ipAddress?: string; userAgent?: string };
}

export const accessContextSchema = z.object({
  userId: z.string().min(1),
  clinicId: z.string().min(1),
  role: z.enum(ROLES),
});

export interface MembershipSummary {
  id: string;
  clinicId: string;
  clinicName: string;
  role: AppRole;
}

export type AuthenticatorLevel = "aal1" | "aal2";

export type ContextResolution =
  | { kind: "ok"; context: AccessContext; membership: MembershipSummary }
  | { kind: "no-membership" }
  | { kind: "select-clinic"; memberships: MembershipSummary[] }
  | { kind: "mfa-required"; membership: MembershipSummary };

/**
 * Pure decision: which membership the session acts under and whether MFA is
 * still missing. `selectedMembershipId` comes from the clinic-selector cookie
 * and is only honoured if it belongs to this user's active memberships.
 */
export function resolveContext(input: {
  userId: string;
  authenticatorLevel: AuthenticatorLevel;
  memberships: MembershipSummary[];
  selectedMembershipId: string | undefined;
}): ContextResolution {
  const { memberships } = input;
  if (memberships.length === 0) {
    return { kind: "no-membership" };
  }

  const membership =
    memberships.length === 1
      ? memberships[0]
      : memberships.find((m) => m.id === input.selectedMembershipId);

  if (!membership) {
    return { kind: "select-clinic", memberships };
  }

  if (isProfessionalRole(membership.role) && input.authenticatorLevel !== "aal2") {
    return { kind: "mfa-required", membership };
  }

  return {
    kind: "ok",
    membership,
    context: { userId: input.userId, clinicId: membership.clinicId, role: membership.role },
  };
}

/** 30 minutes of inactivity ends a professional's session (spec 2.4). */
export const PROFESSIONAL_IDLE_TIMEOUT_MS = 30 * 60 * 1000;

export function isIdleExpired(lastSeenMs: number | undefined, nowMs: number): boolean {
  if (lastSeenMs === undefined || !Number.isFinite(lastSeenMs)) {
    return false;
  }
  return nowMs - lastSeenMs > PROFESSIONAL_IDLE_TIMEOUT_MS;
}
