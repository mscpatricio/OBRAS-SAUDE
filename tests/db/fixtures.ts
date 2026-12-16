import { randomUUID } from "node:crypto";
import type { AccessContext, AppRole } from "@/lib/auth/context";
import { encryptField, parseEncryptionKey } from "@/lib/security/crypto";
import { ids } from "../../prisma/seed/plan";
import { prisma } from "./prisma";

export const seed = ids;

export function ctxFor(userId: string, role: AppRole, clinicId: string = ids.clinic): AccessContext {
  return { userId, clinicId, role };
}

export async function createUser(name: string): Promise<string> {
  const id = randomUUID();
  await prisma.user.create({ data: { id, name, email: `${id}@teste.autuam.test` } });
  return id;
}

/** A second, unrelated clinic with one patient and one therapist linked to it. */
export async function createClinicB() {
  const suffix = randomUUID().slice(0, 8);
  const clinicId = `test-clinic-b-${suffix}`;
  const patientId = `test-patient-b-${suffix}`;
  await prisma.clinic.create({ data: { id: clinicId, name: "Clínica B (teste)" } });
  const therapistId = await createUser("Terapeuta da Clínica B");
  await prisma.membership.create({ data: { userId: therapistId, clinicId, role: "THERAPIST" } });
  await prisma.patient.create({
    data: {
      id: patientId,
      clinicId,
      fullNameEnc: encryptField("Paciente B Fictício", parseEncryptionKey(process.env.FIELD_ENCRYPTION_KEY)),
      displayName: "Paciente B",
      birthDate: new Date("2021-01-01T00:00:00Z"),
    },
  });
  await prisma.careTeamMember.create({ data: { patientId, userId: therapistId, specialty: "TO" } });
  await prisma.timelineEntry.create({
    data: {
      clinicId,
      patientId,
      authorId: therapistId,
      source: "THERAPY_SESSION",
      visibility: "CLINIC_ONLY",
      status: "DONE",
      occurredAt: new Date(),
    },
  });
  return { clinicId, patientId, therapistId };
}

/** A teacher of Lucas's school with their own SchoolAccess row. */
export async function createTeacherForLucas(access: { expiresAt?: Date | null; revokedAt?: Date | null } = {}) {
  const teacherId = await createUser("Professor(a) de teste");
  await prisma.membership.create({ data: { userId: teacherId, clinicId: ids.clinic, role: "TEACHER" } });
  const schoolAccess = await prisma.schoolAccess.create({
    data: {
      patientId: ids.patients.lucas,
      userId: teacherId,
      schoolName: "Escola de teste",
      grantedById: ids.users.parentLucas,
      expiresAt: access.expiresAt ?? null,
      revokedAt: access.revokedAt ?? null,
    },
  });
  return { teacherId, schoolAccessId: schoolAccess.id };
}

export async function entryIdOf(visibility: "CLINIC_ONLY" | "FAMILY" | "SCHOOL"): Promise<string> {
  const entry = await prisma.timelineEntry.findFirstOrThrow({
    where: { patientId: ids.patients.lucas, visibility },
    select: { id: true },
  });
  return entry.id;
}

/** A new patient in the seed clinic with its own legal guardian (PARENT). */
export async function createFamily(options: { legalGuardian?: boolean } = {}) {
  const suffix = randomUUID().slice(0, 8);
  const patientId = `test-family-${suffix}`;
  await prisma.patient.create({
    data: {
      id: patientId,
      clinicId: ids.clinic,
      fullNameEnc: encryptField("Criança de Teste", parseEncryptionKey(process.env.FIELD_ENCRYPTION_KEY)),
      displayName: `Criança ${suffix}`,
      birthDate: new Date("2020-06-01T00:00:00Z"),
    },
  });
  const parentId = await createUser("Responsável de teste");
  await prisma.membership.create({ data: { userId: parentId, clinicId: ids.clinic, role: "PARENT" } });
  await prisma.guardianship.create({
    data: { patientId, userId: parentId, relationship: "MAE", isLegalGuardian: options.legalGuardian ?? true },
  });
  return { patientId, parentId, parent: ctxFor(parentId, "PARENT") };
}

export const evidence = {
  termVersion: "v1",
  termHash: "a".repeat(64),
  ipAddress: "203.0.113.7",
  userAgent: "vitest",
};

export async function auditActions(resourceId: string): Promise<string[]> {
  const rows = await prisma.auditLog.findMany({ where: { resourceId }, orderBy: { createdAt: "asc" } });
  return rows.map((r) => r.action);
}
