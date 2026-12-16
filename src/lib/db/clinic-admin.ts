import type { AccessContext } from "@/lib/auth/context";
import { CONSENT_SCOPES, type ConsentScopeName } from "@/lib/consent/scopes";
import { encryptField, parseEncryptionKey } from "@/lib/security/crypto";
import { decryptField } from "@/lib/security/crypto";
import { hasActiveMembership } from "./access";
import { auditInTx, auditStandalone } from "./audit";
import { isConsentActive } from "./consent";
import { NotFoundError } from "./errors";
import { type Tx, withAccessContext } from "./rls";

/**
 * Clinic administration (spec 2.2, CLINIC_ADMIN): patients, care team, links
 * and invitations. The admin never reads clinical content here.
 */

export class ForbiddenError extends Error {
  constructor() {
    super("Forbidden");
    this.name = "ForbiddenError";
  }
}

function fieldKey(): Buffer {
  return parseEncryptionKey(process.env.FIELD_ENCRYPTION_KEY);
}

async function requireAdmin(tx: Tx, ctx: AccessContext): Promise<void> {
  if (ctx.role !== "CLINIC_ADMIN" || !(await hasActiveMembership(tx, ctx))) {
    throw new ForbiddenError();
  }
}

async function denyAndThrow(ctx: AccessContext, resourceType: string, resourceId: string, error: Error): Promise<never> {
  await auditStandalone(ctx, { action: "ACCESS_DENIED", resourceType, resourceId, metadata: { role: ctx.role } });
  throw error;
}

/** Runs an admin operation; denials are audited and rethrown. */
async function asAdmin<T>(ctx: AccessContext, resourceId: string, fn: (tx: Tx) => Promise<T>): Promise<T> {
  try {
    return await withAccessContext(ctx, async (tx) => {
      await requireAdmin(tx, ctx);
      return fn(tx);
    });
  } catch (error) {
    if (error instanceof ForbiddenError || error instanceof NotFoundError) {
      return denyAndThrow(ctx, "Clinic", resourceId, error);
    }
    throw error;
  }
}

export interface PatientListItem {
  id: string;
  displayName: string;
  birthDate: Date;
  careTeamCount: number;
  guardianCount: number;
}

export async function listPatientsForAdmin(ctx: AccessContext): Promise<PatientListItem[]> {
  return asAdmin(ctx, ctx.clinicId, async (tx) => {
    const rows = await tx.patient.findMany({
      where: { clinicId: ctx.clinicId },
      select: {
        id: true,
        displayName: true,
        birthDate: true,
        _count: { select: { careTeam: { where: { active: true } }, guardians: true } },
      },
      orderBy: { displayName: "asc" },
    });
    await auditInTx(tx, ctx, {
      action: "LIST_PATIENTS",
      resourceType: "Clinic",
      resourceId: ctx.clinicId,
      metadata: { count: rows.length },
    });
    return rows.map((r) => ({
      id: r.id,
      displayName: r.displayName,
      birthDate: r.birthDate,
      careTeamCount: r._count.careTeam,
      guardianCount: r._count.guardians,
    }));
  });
}

export interface NewPatientInput {
  fullName: string;
  displayName: string;
  birthDate: Date;
  supportLevel: 1 | 2 | 3 | null;
}

export async function createPatient(ctx: AccessContext, input: NewPatientInput): Promise<string> {
  return asAdmin(ctx, ctx.clinicId, async (tx) => {
    const patient = await tx.patient.create({
      data: {
        clinicId: ctx.clinicId,
        fullNameEnc: encryptField(input.fullName, fieldKey()),
        displayName: input.displayName,
        birthDate: input.birthDate,
        supportLevel: input.supportLevel,
      },
      select: { id: true },
    });
    await auditInTx(tx, ctx, { action: "CREATE_PATIENT", resourceType: "Patient", resourceId: patient.id });
    return patient.id;
  });
}

export interface PatientAdminDetail {
  id: string;
  displayName: string;
  fullName: string;
  birthDate: Date;
  careTeam: { userId: string; name: string; professionalReg: string | null; specialty: string; active: boolean }[];
  availableTherapists: { userId: string; name: string }[];
  guardians: { userId: string; name: string; relationship: string; isLegalGuardian: boolean }[];
  schoolAccess: {
    id: string;
    teacherName: string;
    schoolName: string;
    expiresAt: Date | null;
    revokedAt: Date | null;
  }[];
  pendingInvitations: { id: string; name: string; role: "PARENT" | "TEACHER"; expiresAt: Date }[];
  consents: Record<ConsentScopeName, boolean>;
}

async function requirePatientInClinic(tx: Tx, ctx: AccessContext, patientId: string) {
  const patient = await tx.patient.findFirst({ where: { id: patientId, clinicId: ctx.clinicId } });
  if (!patient) {
    throw new NotFoundError("Patient");
  }
  return patient;
}

export async function getPatientAdminDetail(ctx: AccessContext, patientId: string): Promise<PatientAdminDetail> {
  return asAdmin(ctx, patientId, async (tx) => {
    const patient = await requirePatientInClinic(tx, ctx, patientId);
    const [careTeam, therapists, guardians, schoolAccess, invitations] = await Promise.all([
      tx.careTeamMember.findMany({ where: { patientId }, orderBy: { specialty: "asc" } }),
      tx.membership.findMany({
        where: { clinicId: ctx.clinicId, role: "THERAPIST", active: true },
        select: { user: { select: { id: true, name: true, professionalReg: true } } },
      }),
      tx.guardianship.findMany({ where: { patientId } }),
      tx.schoolAccess.findMany({ where: { patientId }, orderBy: { schoolName: "asc" } }),
      tx.invitation.findMany({
        where: { patientId, clinicId: ctx.clinicId, usedAt: null, revokedAt: null, expiresAt: { gt: new Date() } },
        orderBy: { createdAt: "desc" },
      }),
    ]);

    const userIds = [...new Set([...guardians.map((g) => g.userId), ...schoolAccess.map((s) => s.userId)])];
    const users = await tx.user.findMany({ where: { id: { in: userIds } }, select: { id: true, name: true } });
    const nameOf = (id: string) => users.find((u) => u.id === id)?.name ?? "—";
    const therapistById = new Map(therapists.map((t) => [t.user.id, t.user]));

    const consents = {} as Record<ConsentScopeName, boolean>;
    for (const scope of CONSENT_SCOPES) {
      consents[scope] = await isConsentActive(tx, patientId, scope);
    }

    await auditInTx(tx, ctx, {
      action: "VIEW_PATIENT",
      resourceType: "Patient",
      resourceId: patientId,
      metadata: { role: ctx.role, view: "admin" },
    });

    return {
      id: patient.id,
      displayName: patient.displayName,
      fullName: decryptField(patient.fullNameEnc, fieldKey()),
      birthDate: patient.birthDate,
      careTeam: careTeam.map((c) => ({
        userId: c.userId,
        name: therapistById.get(c.userId)?.name ?? "—",
        professionalReg: therapistById.get(c.userId)?.professionalReg ?? null,
        specialty: c.specialty,
        active: c.active,
      })),
      availableTherapists: therapists
        .filter((t) => !careTeam.some((c) => c.userId === t.user.id && c.active))
        .map((t) => ({ userId: t.user.id, name: t.user.name })),
      guardians: guardians.map((g) => ({
        userId: g.userId,
        name: nameOf(g.userId),
        relationship: g.relationship,
        isLegalGuardian: g.isLegalGuardian,
      })),
      schoolAccess: schoolAccess.map((s) => ({
        id: s.id,
        teacherName: nameOf(s.userId),
        schoolName: s.schoolName,
        expiresAt: s.expiresAt,
        revokedAt: s.revokedAt,
      })),
      pendingInvitations: invitations.map((i) => ({
        id: i.id,
        name: i.name,
        role: i.role === "TEACHER" ? "TEACHER" : "PARENT",
        expiresAt: i.expiresAt,
      })),
      consents,
    };
  });
}

export async function addCareTeamMember(
  ctx: AccessContext,
  input: { patientId: string; userId: string; specialty: string },
): Promise<void> {
  await asAdmin(ctx, input.patientId, async (tx) => {
    await requirePatientInClinic(tx, ctx, input.patientId);
    const therapist = await tx.membership.findFirst({
      where: { userId: input.userId, clinicId: ctx.clinicId, role: "THERAPIST", active: true },
      select: { id: true },
    });
    if (!therapist) {
      throw new NotFoundError("Therapist");
    }
    const member = await tx.careTeamMember.upsert({
      where: { patientId_userId: { patientId: input.patientId, userId: input.userId } },
      create: { patientId: input.patientId, userId: input.userId, specialty: input.specialty },
      update: { specialty: input.specialty, active: true },
    });
    await auditInTx(tx, ctx, {
      action: "ADD_CARE_TEAM_MEMBER",
      resourceType: "CareTeamMember",
      resourceId: member.id,
      metadata: { patientId: input.patientId, specialty: input.specialty },
    });
  });
}

export async function removeCareTeamMember(
  ctx: AccessContext,
  input: { patientId: string; userId: string },
): Promise<void> {
  await asAdmin(ctx, input.patientId, async (tx) => {
    await requirePatientInClinic(tx, ctx, input.patientId);
    const member = await tx.careTeamMember.update({
      where: { patientId_userId: { patientId: input.patientId, userId: input.userId } },
      data: { active: false },
    });
    await auditInTx(tx, ctx, {
      action: "REMOVE_CARE_TEAM_MEMBER",
      resourceType: "CareTeamMember",
      resourceId: member.id,
      metadata: { patientId: input.patientId },
    });
  });
}

export { requirePatientInClinic, asAdmin };
