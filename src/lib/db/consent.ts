import type { AccessContext } from "@/lib/auth/context";
import type { ConsentScopeName } from "@/lib/consent/scopes";
import { CONSENT_SCOPES } from "@/lib/consent/scopes";
import { hasActiveMembership } from "./access";
import { auditInTx, auditStandalone } from "./audit";
import { getPrisma } from "./client";
import { NotFoundError } from "./errors";
import { type Tx, withAccessContext } from "./rls";

type Db = Pick<Tx, "consentRecord">;

/**
 * A scope is active when the most recent record for (patient, scope) is a
 * grant that has not been revoked. Used by the AI pipeline (no user context),
 * so it reads with the system connection.
 */
export async function isConsentActive(db: Db, patientId: string, scope: ConsentScopeName): Promise<boolean> {
  const latest = await db.consentRecord.findFirst({
    where: { patientId, scope },
    orderBy: [{ recordedAt: "desc" }, { id: "desc" }],
    select: { granted: true, revokedAt: true },
  });
  return latest !== null && latest.granted && latest.revokedAt === null;
}

export async function hasActiveConsentRecord(patientId: string, scope: ConsentScopeName): Promise<boolean> {
  return isConsentActive(getPrisma(), patientId, scope);
}

/** The guardian who holds the active grant (SchoolAccess.grantedById). */
export async function activeConsentGuardianId(
  db: Db,
  patientId: string,
  scope: ConsentScopeName,
): Promise<string | null> {
  if (!(await isConsentActive(db, patientId, scope))) {
    return null;
  }
  const grant = await db.consentRecord.findFirst({
    where: { patientId, scope, granted: true, revokedAt: null },
    orderBy: [{ recordedAt: "desc" }, { id: "desc" }],
    select: { guardianId: true },
  });
  return grant?.guardianId ?? null;
}

export interface ConsentEvidence {
  termVersion: string;
  termHash: string;
  ipAddress: string;
  userAgent: string;
}

export interface GuardianConsentView {
  patientId: string;
  displayName: string;
  scopes: Record<ConsentScopeName, { active: boolean; since: Date | null }>;
}

/** Only a legal guardian, acting as PARENT in the patient's clinic, decides consent. */
async function isLegalGuardian(tx: Tx, ctx: AccessContext, patientId: string): Promise<boolean> {
  if (ctx.role !== "PARENT" || !(await hasActiveMembership(tx, ctx))) {
    return false;
  }
  const link = await tx.guardianship.findFirst({
    where: { patientId, userId: ctx.userId, isLegalGuardian: true, patient: { clinicId: ctx.clinicId } },
    select: { id: true },
  });
  return link !== null;
}

/** Children the caller is legal guardian of, with the state of every scope. */
export async function listConsentsForGuardian(ctx: AccessContext): Promise<GuardianConsentView[]> {
  if (ctx.role !== "PARENT") {
    return [];
  }
  return withAccessContext(ctx, async (tx) => {
    if (!(await hasActiveMembership(tx, ctx))) {
      return [];
    }
    const links = await tx.guardianship.findMany({
      where: { userId: ctx.userId, isLegalGuardian: true, patient: { clinicId: ctx.clinicId } },
      select: { patient: { select: { id: true, displayName: true } } },
      orderBy: { patient: { displayName: "asc" } },
    });
    const views: GuardianConsentView[] = [];
    for (const { patient } of links) {
      const scopes = {} as GuardianConsentView["scopes"];
      for (const scope of CONSENT_SCOPES) {
        const active = await isConsentActive(tx, patient.id, scope);
        const since = active
          ? ((
              await tx.consentRecord.findFirst({
                where: { patientId: patient.id, scope, granted: true, revokedAt: null },
                orderBy: { recordedAt: "desc" },
                select: { recordedAt: true },
              })
            )?.recordedAt ?? null)
          : null;
        scopes[scope] = { active, since };
      }
      views.push({ patientId: patient.id, displayName: patient.displayName, scopes });
      await auditInTx(tx, ctx, { action: "VIEW_CONSENT", resourceType: "Patient", resourceId: patient.id });
    }
    return views;
  });
}

export async function grantConsent(
  ctx: AccessContext,
  input: { patientId: string; scope: ConsentScopeName; evidence: ConsentEvidence },
): Promise<void> {
  const ok = await withAccessContext(ctx, async (tx) => {
    if (!(await isLegalGuardian(tx, ctx, input.patientId))) {
      return false;
    }
    if (await isConsentActive(tx, input.patientId, input.scope)) {
      return true; // already granted; nothing new to record
    }
    const record = await tx.consentRecord.create({
      data: {
        patientId: input.patientId,
        guardianId: ctx.userId,
        scope: input.scope,
        granted: true,
        ...input.evidence,
      },
    });
    await auditInTx(tx, ctx, {
      action: "GRANT_CONSENT",
      resourceType: "ConsentRecord",
      resourceId: record.id,
      metadata: { scope: input.scope, patientId: input.patientId, termVersion: input.evidence.termVersion },
    });
    return true;
  });
  if (!ok) {
    await auditStandalone(ctx, { action: "ACCESS_DENIED", resourceType: "Patient", resourceId: input.patientId });
    throw new NotFoundError("Patient");
  }
}

/**
 * Revokes with immediate effect: closes the active grant(s), records the
 * revocation itself, and for SCHOOL_SHARING ends every SchoolAccess of the
 * patient and cancels pending teacher invitations — all in one transaction.
 */
export async function revokeConsent(
  ctx: AccessContext,
  input: { patientId: string; scope: ConsentScopeName; evidence: ConsentEvidence },
): Promise<void> {
  const ok = await withAccessContext(ctx, async (tx) => {
    if (!(await isLegalGuardian(tx, ctx, input.patientId))) {
      return false;
    }
    const now = new Date();
    await tx.consentRecord.updateMany({
      where: { patientId: input.patientId, scope: input.scope, granted: true, revokedAt: null },
      data: { revokedAt: now },
    });
    const record = await tx.consentRecord.create({
      data: {
        patientId: input.patientId,
        guardianId: ctx.userId,
        scope: input.scope,
        granted: false,
        recordedAt: now,
        ...input.evidence,
      },
    });
    await auditInTx(tx, ctx, {
      action: "REVOKE_CONSENT",
      resourceType: "ConsentRecord",
      resourceId: record.id,
      metadata: { scope: input.scope, patientId: input.patientId },
    });

    if (input.scope === "SCHOOL_SHARING") {
      const open = await tx.schoolAccess.findMany({
        where: { patientId: input.patientId, revokedAt: null },
        select: { id: true },
      });
      await tx.schoolAccess.updateMany({
        where: { id: { in: open.map((a) => a.id) } },
        data: { revokedAt: now },
      });
      for (const access of open) {
        await auditInTx(tx, ctx, {
          action: "REVOKE_SCHOOL_ACCESS",
          resourceType: "SchoolAccess",
          resourceId: access.id,
          metadata: { reason: "SCHOOL_SHARING_REVOKED" },
        });
      }
      await tx.invitation.updateMany({
        where: { patientId: input.patientId, role: "TEACHER", usedAt: null, revokedAt: null },
        data: { revokedAt: now },
      });
    }
    return true;
  });
  if (!ok) {
    await auditStandalone(ctx, { action: "ACCESS_DENIED", resourceType: "Patient", resourceId: input.patientId });
    throw new NotFoundError("Patient");
  }
}
