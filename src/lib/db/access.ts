import type { AccessContext, AppRole } from "@/lib/auth/context";
import type { Prisma, Visibility } from "@/generated/prisma/client";
import type { Tx } from "./rls";

/**
 * Application-level access rules (spec 2.3). The same rules are enforced again
 * by Postgres RLS (prisma/migrations/*_rls), so a bug in one layer alone does
 * not expose data.
 */

/** Entry visibilities each role may read. */
export function readableVisibilities(role: AppRole): Visibility[] {
  switch (role) {
    case "THERAPIST":
      return ["CLINIC_ONLY", "FAMILY", "SCHOOL"];
    case "PARENT":
      return ["FAMILY", "SCHOOL"];
    case "TEACHER":
      return ["SCHOOL"];
    case "CLINIC_ADMIN":
      return [];
  }
}

/** Clinical content (entries, reports, alerts) is never shown to the admin role. */
export function canReadClinicalContent(role: AppRole): boolean {
  return role !== "CLINIC_ADMIN";
}

/** Tenant + explicit link with the patient, as a Prisma filter. */
export function patientAccessWhere(ctx: AccessContext, now: Date = new Date()): Prisma.PatientWhereInput {
  const tenant: Prisma.PatientWhereInput = { clinicId: ctx.clinicId };
  switch (ctx.role) {
    case "CLINIC_ADMIN":
      return tenant;
    case "THERAPIST":
      return { ...tenant, careTeam: { some: { userId: ctx.userId, active: true } } };
    case "PARENT":
      return { ...tenant, guardians: { some: { userId: ctx.userId } } };
    case "TEACHER":
      return {
        ...tenant,
        schoolAccess: {
          some: {
            userId: ctx.userId,
            revokedAt: null,
            OR: [{ expiresAt: null }, { expiresAt: { gt: now } }],
          },
        },
      };
  }
}

/** The session's membership must still be active (it may be deactivated mid-session). */
export async function hasActiveMembership(tx: Tx, ctx: AccessContext): Promise<boolean> {
  const membership = await tx.membership.findFirst({
    where: { userId: ctx.userId, clinicId: ctx.clinicId, role: ctx.role, active: true },
    select: { id: true },
  });
  return membership !== null;
}

/** Returns the patient id if the caller may access it, otherwise null. */
export async function findAccessiblePatientId(
  tx: Tx,
  ctx: AccessContext,
  patientId: string,
): Promise<string | null> {
  if (!(await hasActiveMembership(tx, ctx))) {
    return null;
  }
  const patient = await tx.patient.findFirst({
    where: { id: patientId, ...patientAccessWhere(ctx) },
    select: { id: true },
  });
  return patient?.id ?? null;
}
