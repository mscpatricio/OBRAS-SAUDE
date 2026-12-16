import { afterAll, beforeAll, describe, expect, it } from "vitest";
import type { AccessContext } from "@/lib/auth/context";
import { getPrisma } from "@/lib/db/client";
import { withAccessContext } from "@/lib/db/rls";
import { createClinicB, createTeacherForLucas, ctxFor, seed } from "./fixtures";
import { prisma } from "./prisma";

/**
 * Defence in depth: these queries deliberately carry NO tenant or link filter.
 * Whatever they return is what Postgres RLS alone lets through.
 */
const { users, patients } = seed;

let clinicB: Awaited<ReturnType<typeof createClinicB>>;

beforeAll(async () => {
  clinicB = await createClinicB();
});

afterAll(async () => {
  await prisma.$disconnect();
  await getPrisma().$disconnect();
});

const visiblePatients = (ctx: AccessContext) =>
  withAccessContext(ctx, async (tx) => (await tx.patient.findMany({ select: { id: true } })).map((p) => p.id).sort());

const visibleEntryVisibilities = (ctx: AccessContext) =>
  withAccessContext(ctx, async (tx) =>
    [...new Set((await tx.timelineEntry.findMany({ select: { visibility: true } })).map((e) => e.visibility))].sort(),
  );

describe("Row Level Security", () => {
  it("a therapist sees only linked patients of their own clinic", async () => {
    expect(await visiblePatients(ctxFor(users.therapistAba, "THERAPIST"))).toEqual(
      [patients.lucas, patients.marina].sort(),
    );
    expect(await visiblePatients(ctxFor(users.therapistFono, "THERAPIST"))).toEqual([patients.lucas]);
    expect(await visiblePatients(ctxFor(clinicB.therapistId, "THERAPIST", clinicB.clinicId))).toEqual([
      clinicB.patientId,
    ]);
  });

  it("a forged clinic in the context returns nothing without a membership there", async () => {
    expect(await visiblePatients(ctxFor(users.therapistAba, "THERAPIST", clinicB.clinicId))).toEqual([]);
  });

  it("a forged role returns nothing without that membership", async () => {
    expect(await visiblePatients(ctxFor(users.teacher, "THERAPIST"))).toEqual([]);
  });

  it("the teacher sees only SCHOOL entries of their student", async () => {
    expect(await visiblePatients(ctxFor(users.teacher, "TEACHER"))).toEqual([patients.lucas]);
    expect(await visibleEntryVisibilities(ctxFor(users.teacher, "TEACHER"))).toEqual(["SCHOOL"]);
  });

  it("the parent sees FAMILY and SCHOOL entries of their own child only", async () => {
    expect(await visiblePatients(ctxFor(users.parentLucas, "PARENT"))).toEqual([patients.lucas]);
    expect(await visibleEntryVisibilities(ctxFor(users.parentLucas, "PARENT"))).toEqual(["FAMILY", "SCHOOL"]);
  });

  it("the admin sees the clinic's patients but no entries, reports or alerts", async () => {
    const ana = ctxFor(users.admin, "CLINIC_ADMIN");
    const seen = await visiblePatients(ana);
    expect(seen).toEqual(expect.arrayContaining([patients.lucas, patients.marina]));
    expect(seen).not.toContain(clinicB.patientId);
    const clinics = await prisma.patient.findMany({ where: { id: { in: seen } }, select: { clinicId: true } });
    expect(new Set(clinics.map((c) => c.clinicId))).toEqual(new Set([seed.clinic]));
    const counts = await withAccessContext(ana, async (tx) => ({
      entries: await tx.timelineEntry.count(),
      reports: await tx.report.count(),
      alerts: await tx.alert.count(),
    }));
    expect(counts).toEqual({ entries: 0, reports: 0, alerts: 0 });
  });

  it("a revoked or expired school access is cut off by the database too", async () => {
    const revoked = await createTeacherForLucas({ revokedAt: new Date() });
    const expired = await createTeacherForLucas({ expiresAt: new Date(Date.now() - 60_000) });
    expect(await visiblePatients(ctxFor(revoked.teacherId, "TEACHER"))).toEqual([]);
    expect(await visiblePatients(ctxFor(expired.teacherId, "TEACHER"))).toEqual([]);
  });

  it("families and schools see only approved reports of their own type", async () => {
    const reportTypes = (ctx: AccessContext) =>
      withAccessContext(ctx, (tx) => tx.report.findMany({ select: { type: true, status: true } }));
    // Seed: Lucas has an APPROVED PARENT_SUMMARY and a DRAFT_AI SCHOOL_PEI_GUIDANCE.
    expect(await reportTypes(ctxFor(users.parentLucas, "PARENT"))).toEqual([
      { type: "PARENT_SUMMARY", status: "APPROVED" },
    ]);
    expect(await reportTypes(ctxFor(users.teacher, "TEACHER"))).toEqual([]);
    expect(await reportTypes(ctxFor(users.therapistAba, "THERAPIST"))).toHaveLength(2);
  });

  it("without any context, the application role sees nothing", async () => {
    const rows = await prisma.$transaction(async (tx) => {
      await tx.$executeRawUnsafe("SET LOCAL ROLE autuam_app");
      return tx.patient.count();
    });
    expect(rows).toBe(0);
  });

  it("a teacher cannot insert an entry that the school may not see", async () => {
    const fernanda = ctxFor(users.teacher, "TEACHER");
    await expect(
      withAccessContext(fernanda, (tx) =>
        tx.timelineEntry.create({
          data: {
            clinicId: seed.clinic,
            patientId: patients.lucas,
            authorId: users.teacher,
            source: "SCHOOL_LOG",
            visibility: "CLINIC_ONLY",
            occurredAt: new Date(),
          },
        }),
      ),
    ).rejects.toThrow(/row-level security/);
  });
});
