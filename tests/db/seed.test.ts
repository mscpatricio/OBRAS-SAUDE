import { afterAll, describe, expect, it } from "vitest";
import { decryptField, parseEncryptionKey } from "@/lib/security/crypto";
import { expectedSleepVsSchoolCrisis, ids } from "../../prisma/seed/plan";
import { prisma } from "./prisma";

// Other test files add their own rows; count only what the seed created.
const seedUserIds = Object.values(ids.users) as string[];
const seedPatientIds = Object.values(ids.patients) as string[];

afterAll(() => prisma.$disconnect());

describe("fictitious seed (rebuilt from zero by global setup)", () => {
  it("creates the cast required by ETAPA 1", async () => {
    expect(await prisma.clinic.count()).toBeGreaterThanOrEqual(1);
    const memberships = await prisma.membership.groupBy({
      by: ["role"],
      where: { clinicId: ids.clinic, userId: { in: seedUserIds } },
      _count: true,
    });
    const byRole = Object.fromEntries(memberships.map((m) => [m.role, m._count]));
    expect(byRole).toEqual({ CLINIC_ADMIN: 1, THERAPIST: 2, PARENT: 2, TEACHER: 1 });
    expect(await prisma.patient.count({ where: { id: { in: seedPatientIds } } })).toBe(2);
  });

  it("links therapists, guardians and the teacher to patients", async () => {
    const bySeed = { userId: { in: seedUserIds }, patientId: { in: seedPatientIds } };
    expect(await prisma.careTeamMember.count({ where: bySeed })).toBe(3);
    expect(await prisma.guardianship.count({ where: bySeed })).toBe(2);
    const access = await prisma.schoolAccess.findMany({ where: bySeed });
    expect(access).toHaveLength(1);
    expect(access[0].patientId).toBe(ids.patients.lucas);
    expect(access[0].revokedAt).toBeNull();
  });

  it("records consents: Lucas has AI + school sharing, Marina only AI", async () => {
    const consents = await prisma.consentRecord.findMany({
      where: { granted: true, revokedAt: null },
      select: { patientId: true, scope: true },
    });
    const scopes = (patientId: string) =>
      consents.filter((c) => c.patientId === patientId).map((c) => c.scope).sort();
    expect(scopes(ids.patients.lucas)).toEqual(["AI_PROCESSING", "SCHOOL_SHARING"]);
    expect(scopes(ids.patients.marina)).toEqual(["AI_PROCESSING"]);
  });

  it("stores the patient name encrypted, never in plain text", async () => {
    const lucas = await prisma.patient.findUniqueOrThrow({ where: { id: ids.patients.lucas } });
    expect(lucas.fullNameEnc).not.toContain("Lucas");
    const key = parseEncryptionKey(process.env.FIELD_ENCRYPTION_KEY);
    expect(decryptField(lucas.fullNameEnc, key)).toBe("Lucas Exemplo Fictício");
  });

  it("has 30 days of sleep entries and the designed number of school crises", async () => {
    const where = { patientId: ids.patients.lucas };
    expect(
      await prisma.timelineEntry.count({ where: { ...where, category: "SLEEP_FEEDING_ROUTINE" } }),
    ).toBe(30);
    expect(
      await prisma.timelineEntry.count({
        where: { ...where, source: "SCHOOL_LOG", category: "DYSREGULATION_CRISIS" },
      }),
    ).toBe(expectedSleepVsSchoolCrisis.totalSchoolCrises);
  });

  it("has one approved report and one AI draft", async () => {
    const reports = await prisma.report.findMany({
      where: { patientId: ids.patients.lucas },
      select: { status: true, type: true },
      orderBy: { type: "asc" },
    });
    expect(reports).toEqual([
      { type: "PARENT_SUMMARY", status: "APPROVED" },
      { type: "SCHOOL_PEI_GUIDANCE", status: "DRAFT_AI" },
    ]);
  });
});
