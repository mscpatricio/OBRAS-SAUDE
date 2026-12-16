import { afterAll, describe, expect, it } from "vitest";
import { hasActiveConsent } from "@/lib/consent";
import { getPrisma } from "@/lib/db/client";
import { grantConsent, listConsentsForGuardian, revokeConsent } from "@/lib/db/consent";
import { NotFoundError } from "@/lib/db/errors";
import { getPatientForUser } from "@/lib/db/patients";
import { createFamily, createUser, ctxFor, evidence, seed } from "./fixtures";
import { prisma } from "./prisma";

afterAll(async () => {
  await prisma.$disconnect();
  await getPrisma().$disconnect();
});

async function addTeacher(patientId: string, grantedById: string) {
  const teacherId = await createUser("Professor(a) de teste");
  await prisma.membership.create({ data: { userId: teacherId, clinicId: seed.clinic, role: "TEACHER" } });
  const access = await prisma.schoolAccess.create({
    data: { patientId, userId: teacherId, schoolName: "Escola de teste", grantedById },
  });
  return { teacher: ctxFor(teacherId, "TEACHER"), accessId: access.id };
}

describe("hasActiveConsent", () => {
  it("is false until granted, true after, false right after revocation, true again on re-grant", async () => {
    const { patientId, parent } = await createFamily();
    expect(await hasActiveConsent(patientId, "AI_PROCESSING")).toBe(false);

    await grantConsent(parent, { patientId, scope: "AI_PROCESSING", evidence });
    expect(await hasActiveConsent(patientId, "AI_PROCESSING")).toBe(true);
    expect(await hasActiveConsent(patientId, "SCHOOL_SHARING")).toBe(false);

    await revokeConsent(parent, { patientId, scope: "AI_PROCESSING", evidence });
    expect(await hasActiveConsent(patientId, "AI_PROCESSING")).toBe(false);

    await grantConsent(parent, { patientId, scope: "AI_PROCESSING", evidence });
    expect(await hasActiveConsent(patientId, "AI_PROCESSING")).toBe(true);
  });

  it("stores term version, hash, IP and browser with each decision", async () => {
    const { patientId, parent, parentId } = await createFamily();
    await grantConsent(parent, { patientId, scope: "AUDIO_RETENTION", evidence });
    await revokeConsent(parent, { patientId, scope: "AUDIO_RETENTION", evidence });
    const records = await prisma.consentRecord.findMany({ where: { patientId }, orderBy: { recordedAt: "asc" } });
    expect(records).toHaveLength(2);
    for (const record of records) {
      expect(record).toMatchObject({ guardianId: parentId, ...evidence });
    }
    expect(records[0]).toMatchObject({ granted: true });
    expect(records[0].revokedAt).not.toBeNull();
    expect(records[1]).toMatchObject({ granted: false, revokedAt: null });
  });

  it("granting twice does not duplicate the record", async () => {
    const { patientId, parent } = await createFamily();
    await grantConsent(parent, { patientId, scope: "AI_PROCESSING", evidence });
    await grantConsent(parent, { patientId, scope: "AI_PROCESSING", evidence });
    expect(await prisma.consentRecord.count({ where: { patientId } })).toBe(1);
  });
});

describe("who may decide", () => {
  it("a guardian who is not the legal guardian cannot grant", async () => {
    const { patientId, parent } = await createFamily({ legalGuardian: false });
    await expect(grantConsent(parent, { patientId, scope: "AI_PROCESSING", evidence })).rejects.toBeInstanceOf(
      NotFoundError,
    );
  });

  it("another family's parent, a therapist and the admin cannot grant or revoke", async () => {
    const { patientId } = await createFamily();
    for (const ctx of [
      ctxFor(seed.users.parentLucas, "PARENT"),
      ctxFor(seed.users.therapistAba, "THERAPIST"),
      ctxFor(seed.users.admin, "CLINIC_ADMIN"),
    ]) {
      await expect(grantConsent(ctx, { patientId, scope: "AI_PROCESSING", evidence })).rejects.toBeInstanceOf(
        NotFoundError,
      );
      await expect(revokeConsent(ctx, { patientId, scope: "AI_PROCESSING", evidence })).rejects.toBeInstanceOf(
        NotFoundError,
      );
    }
    expect(await prisma.consentRecord.count({ where: { patientId } })).toBe(0);
  });

  it("the guardian sees the status of each scope for their children only", async () => {
    const { patientId, parent } = await createFamily();
    await grantConsent(parent, { patientId, scope: "SCHOOL_SHARING", evidence });
    const views = await listConsentsForGuardian(parent);
    expect(views.map((v) => v.patientId)).toEqual([patientId]);
    expect(views[0].scopes.SCHOOL_SHARING.active).toBe(true);
    expect(views[0].scopes.AI_PROCESSING.active).toBe(false);
  });
});

describe("revoking SCHOOL_SHARING", () => {
  it("ends every SchoolAccess of the patient and teachers lose access at once", async () => {
    const { patientId, parent, parentId } = await createFamily();
    await grantConsent(parent, { patientId, scope: "SCHOOL_SHARING", evidence });
    const a = await addTeacher(patientId, parentId);
    const b = await addTeacher(patientId, parentId);
    await expect(getPatientForUser(a.teacher, patientId)).resolves.toMatchObject({ scope: "school" });

    await revokeConsent(parent, { patientId, scope: "SCHOOL_SHARING", evidence });

    const accesses = await prisma.schoolAccess.findMany({ where: { patientId } });
    expect(accesses).toHaveLength(2);
    expect(accesses.every((x) => x.revokedAt !== null)).toBe(true);
    for (const { teacher } of [a, b]) {
      await expect(getPatientForUser(teacher, patientId)).rejects.toBeInstanceOf(NotFoundError);
    }
  });

  it("does not touch other patients' school access", async () => {
    const one = await createFamily();
    const two = await createFamily();
    await grantConsent(one.parent, { patientId: one.patientId, scope: "SCHOOL_SHARING", evidence });
    await grantConsent(two.parent, { patientId: two.patientId, scope: "SCHOOL_SHARING", evidence });
    const other = await addTeacher(two.patientId, two.parentId);

    await revokeConsent(one.parent, { patientId: one.patientId, scope: "SCHOOL_SHARING", evidence });

    await expect(getPatientForUser(other.teacher, two.patientId)).resolves.toBeTruthy();
  });

  it("audits the revocation and each closed school access", async () => {
    const { patientId, parent, parentId } = await createFamily();
    await grantConsent(parent, { patientId, scope: "SCHOOL_SHARING", evidence });
    const { accessId } = await addTeacher(patientId, parentId);
    await revokeConsent(parent, { patientId, scope: "SCHOOL_SHARING", evidence });

    const actions = await prisma.auditLog.findMany({
      where: { userId: parentId },
      select: { action: true, resourceId: true },
    });
    expect(actions.map((a) => a.action)).toEqual(
      expect.arrayContaining(["GRANT_CONSENT", "REVOKE_CONSENT", "REVOKE_SCHOOL_ACCESS"]),
    );
    expect(actions).toContainEqual({ action: "REVOKE_SCHOOL_ACCESS", resourceId: accessId });
  });
});
