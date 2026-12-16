import type { AccessContext } from "@/lib/auth/context";
import type { Prisma } from "@/generated/prisma/client";
import { getPrisma } from "./client";
import type { Tx } from "./rls";

export type AuditAction =
  | "VIEW_PATIENT"
  | "VIEW_TIMELINE"
  | "VIEW_ENTRY"
  | "ACCESS_DENIED"
  | "SELECT_CLINIC"
  | "SIGN_IN"
  | "SIGN_OUT"
  | "VIEW_CONSENT"
  | "GRANT_CONSENT"
  | "REVOKE_CONSENT"
  | "REVOKE_SCHOOL_ACCESS"
  | "LIST_PATIENTS"
  | "CREATE_PATIENT"
  | "ADD_CARE_TEAM_MEMBER"
  | "REMOVE_CARE_TEAM_MEMBER"
  | "CREATE_INVITATION"
  | "REVOKE_INVITATION"
  | "ACCEPT_INVITATION";

/** Metadata must never contain clinical content, names or transcripts. */
export type AuditMetadata = Record<string, string | number | boolean | null>;

export interface AuditEvent {
  action: AuditAction;
  resourceType: string;
  resourceId: string;
  metadata?: AuditMetadata;
}

function toRow(ctx: Pick<AccessContext, "userId" | "request"> & { clinicId?: string }, event: AuditEvent) {
  return {
    clinicId: ctx.clinicId ?? null,
    userId: ctx.userId,
    action: event.action,
    resourceType: event.resourceType,
    resourceId: event.resourceId,
    ipAddress: ctx.request?.ipAddress ?? null,
    userAgent: ctx.request?.userAgent ?? null,
    metadata: (event.metadata ?? undefined) as Prisma.InputJsonValue | undefined,
  };
}

/** Writes inside the caller's transaction (commits with the read it records). */
export async function auditInTx(tx: Tx, ctx: AccessContext, event: AuditEvent): Promise<void> {
  await tx.auditLog.create({ data: toRow(ctx, event) });
}

/**
 * Writes on its own connection. Used for denials, whose transaction is
 * rolled back, and for events outside a clinic context (sign-in).
 */
export async function auditStandalone(
  ctx: Pick<AccessContext, "userId" | "request"> & { clinicId?: string },
  event: AuditEvent,
): Promise<void> {
  await getPrisma().auditLog.create({ data: toRow(ctx, event) });
}
