import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { getPrisma } from "@/lib/db/client";
import { NotFoundError } from "@/lib/db/errors";
import { getPatientForUser } from "@/lib/db/patients";
import { getTimelineEntryForUser, listTimelineEntriesForUser } from "@/lib/db/timeline";
import { createClinicB, createTeacherForLucas, ctxFor, entryIdOf, seed } from "./fixtures";
import { prisma } from "./prisma";

const { users, patients } = seed;
const bruno = ctxFor(users.therapistAba, "THERAPIST");
const carla = ctxFor(users.therapistFono, "THERAPIST");
const daniela = ctxFor(users.parentLucas, "PARENT");
const fernanda = ctxFor(users.teacher, "TEACHER");
const ana = ctxFor(users.admin, "CLINIC_ADMIN");

let clinicB: Awaited<ReturnType<typeof createClinicB>>;

beforeAll(async () => {
  clinicB = await createClinicB();
});

afterAll(async () => {
  await prisma.$disconnect();
  await getPrisma().$disconnect();
});

async function lastAudit(userId: string) {
  return prisma.auditLog.findFirst({ where: { userId }, orderBy: { createdAt: "desc" } });
}

describe("tenant isolation", () => {
  it("a user of clinic A gets NotFound for a patient of clinic B", async () => {
    await expect(getPatientForUser(bruno, clinicB.patientId)).rejects.toBeInstanceOf(NotFoundError);
    await expect(listTimelineEntriesForUser(bruno, clinicB.patientId)).rejects.toBeInstanceOf(NotFoundError);
  });

  it("the admin of clinic A cannot see clinic B's patient either", async () => {
    await expect(getPatientForUser(ana, clinicB.patientId)).rejects.toBeInstanceOf(NotFoundError);
  });

  it("claiming clinic B in the context without a membership there gives nothing", async () => {
    const spoofed = ctxFor(users.therapistAba, "THERAPIST", clinicB.clinicId);
    await expect(getPatientForUser(spoofed, clinicB.patientId)).rejects.toBeInstanceOf(NotFoundError);
  });

  it("records the denied attempt in AuditLog without clinical content", async () => {
    await expect(getPatientForUser(bruno, clinicB.patientId)).rejects.toThrow();
    const audit = await lastAudit(users.therapistAba);
    expect(audit).toMatchObject({
      action: "ACCESS_DENIED",
      resourceType: "Patient",
      resourceId: clinicB.patientId,
      clinicId: seed.clinic,
    });
    expect(JSON.stringify(audit?.metadata)).not.toMatch(/Paciente B|Fictício/);
  });
});

describe("care-team link", () => {
  it("a linked therapist sees the patient, and the read is audited", async () => {
    const patient = await getPatientForUser(bruno, patients.marina);
    expect(patient).toMatchObject({ scope: "clinical", displayName: "Marina", fullName: "Marina Teste Fictícia" });
    expect(await lastAudit(users.therapistAba)).toMatchObject({
      action: "VIEW_PATIENT",
      resourceId: patients.marina,
    });
  });

  it("a therapist of the same clinic WITHOUT a link gets NotFound", async () => {
    // Carla (fono) follows Lucas only.
    await expect(getPatientForUser(carla, patients.marina)).rejects.toBeInstanceOf(NotFoundError);
    await expect(listTimelineEntriesForUser(carla, patients.marina)).rejects.toBeInstanceOf(NotFoundError);
  });

  it("an inactive care-team link stops access", async () => {
    await prisma.careTeamMember.update({
      where: { patientId_userId: { patientId: patients.lucas, userId: users.therapistFono } },
      data: { active: false },
    });
    try {
      await expect(getPatientForUser(carla, patients.lucas)).rejects.toBeInstanceOf(NotFoundError);
    } finally {
      await prisma.careTeamMember.update({
        where: { patientId_userId: { patientId: patients.lucas, userId: users.therapistFono } },
        data: { active: true },
      });
    }
  });

  it("a deactivated membership stops access mid-session", async () => {
    const membership = await prisma.membership.findFirstOrThrow({
      where: { userId: users.therapistAba, clinicId: seed.clinic, role: "THERAPIST" },
    });
    await prisma.membership.update({ where: { id: membership.id }, data: { active: false } });
    try {
      await expect(getPatientForUser(bruno, patients.lucas)).rejects.toBeInstanceOf(NotFoundError);
    } finally {
      await prisma.membership.update({ where: { id: membership.id }, data: { active: true } });
    }
  });
});

describe("visibility by role", () => {
  it("the teacher reads only SCHOOL entries", async () => {
    const entries = await listTimelineEntriesForUser(fernanda, patients.lucas);
    expect(entries.length).toBeGreaterThan(0);
    expect(new Set(entries.map((e) => e.visibility))).toEqual(new Set(["SCHOOL"]));
  });

  it("the teacher cannot open a CLINIC_ONLY or FAMILY entry by id", async () => {
    for (const visibility of ["CLINIC_ONLY", "FAMILY"] as const) {
      const id = await entryIdOf(visibility);
      await expect(getTimelineEntryForUser(fernanda, id)).rejects.toBeInstanceOf(NotFoundError);
    }
    await expect(getTimelineEntryForUser(fernanda, await entryIdOf("SCHOOL"))).resolves.toMatchObject({
      visibility: "SCHOOL",
    });
  });

  it("the teacher sees only the display name of the patient", async () => {
    expect(await getPatientForUser(fernanda, patients.lucas)).toEqual({
      scope: "school",
      id: patients.lucas,
      displayName: "Lucas",
    });
  });

  it("the parent reads FAMILY and SCHOOL, never CLINIC_ONLY", async () => {
    const entries = await listTimelineEntriesForUser(daniela, patients.lucas);
    expect(new Set(entries.map((e) => e.visibility))).toEqual(new Set(["FAMILY", "SCHOOL"]));
    await expect(getTimelineEntryForUser(daniela, await entryIdOf("CLINIC_ONLY"))).rejects.toBeInstanceOf(
      NotFoundError,
    );
  });

  it("the parent cannot see another family's child", async () => {
    await expect(getPatientForUser(daniela, patients.marina)).rejects.toBeInstanceOf(NotFoundError);
  });

  it("a linked therapist reads every visibility", async () => {
    const entries = await listTimelineEntriesForUser(bruno, patients.lucas);
    expect(new Set(entries.map((e) => e.visibility))).toEqual(new Set(["CLINIC_ONLY", "FAMILY", "SCHOOL"]));
  });

  it("the clinic admin manages patients but reads no clinical content", async () => {
    const patient = await getPatientForUser(ana, patients.lucas);
    expect(patient.scope).toBe("administrative");
    expect(patient).not.toHaveProperty("sensoryProfile");
    await expect(listTimelineEntriesForUser(ana, patients.lucas)).rejects.toBeInstanceOf(NotFoundError);
  });
});

describe("school access lifecycle", () => {
  it("revoking SchoolAccess removes access immediately", async () => {
    const { teacherId, schoolAccessId } = await createTeacherForLucas();
    const teacher = ctxFor(teacherId, "TEACHER");
    await expect(getPatientForUser(teacher, patients.lucas)).resolves.toMatchObject({ scope: "school" });

    await prisma.schoolAccess.update({ where: { id: schoolAccessId }, data: { revokedAt: new Date() } });

    await expect(getPatientForUser(teacher, patients.lucas)).rejects.toBeInstanceOf(NotFoundError);
    await expect(listTimelineEntriesForUser(teacher, patients.lucas)).rejects.toBeInstanceOf(NotFoundError);
  });

  it("an expired SchoolAccess gives no access", async () => {
    const { teacherId } = await createTeacherForLucas({ expiresAt: new Date(Date.now() - 60_000) });
    await expect(getPatientForUser(ctxFor(teacherId, "TEACHER"), patients.lucas)).rejects.toBeInstanceOf(
      NotFoundError,
    );
  });

  it("access that expires in the future still works", async () => {
    const { teacherId } = await createTeacherForLucas({ expiresAt: new Date(Date.now() + 86_400_000) });
    await expect(getPatientForUser(ctxFor(teacherId, "TEACHER"), patients.lucas)).resolves.toBeTruthy();
  });
});
