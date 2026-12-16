import { afterAll, beforeAll, describe, expect, it } from "vitest";
import type { ReportStatus } from "@/generated/prisma/client";
import { prisma } from "./prisma";

const clinicId = `test-clinic-${Date.now()}`;
const patientId = `test-patient-${Date.now()}`;

beforeAll(async () => {
  await prisma.clinic.create({ data: { id: clinicId, name: "Clínica de Teste" } });
  await prisma.patient.create({
    data: {
      id: patientId,
      clinicId,
      fullNameEnc: "v1:placeholder",
      displayName: "Teste",
      birthDate: new Date("2020-01-01T00:00:00Z"),
    },
  });
});

afterAll(() => prisma.$disconnect());

async function createReport(status: ReportStatus): Promise<string> {
  const report = await prisma.report.create({
    data: {
      clinicId,
      patientId,
      type: "PARENT_SUMMARY",
      contentMd: "Texto original",
      contentHash: status === "APPROVED" || status === "SHARED" ? "hash-original" : null,
      status,
      periodStart: new Date("2026-01-01T00:00:00Z"),
      periodEnd: new Date("2026-01-07T00:00:00Z"),
    },
  });
  return report.id;
}

describe("Report immutability after approval", () => {
  it("allows editing a draft and moving it through review to approval", async () => {
    const id = await createReport("DRAFT_AI");
    await prisma.report.update({ where: { id }, data: { contentMd: "Texto revisado" } });
    await prisma.report.update({ where: { id }, data: { status: "IN_REVIEW" } });
    const approved = await prisma.report.update({
      where: { id },
      data: { status: "APPROVED", contentHash: "hash-revisado", approvedAt: new Date() },
    });
    expect(approved.contentMd).toBe("Texto revisado");
  });

  it.each(["APPROVED", "SHARED"] as const)("rejects changing contentMd of a %s report", async (status) => {
    const id = await createReport(status);
    await expect(
      prisma.report.update({ where: { id }, data: { contentMd: "Texto alterado" } }),
    ).rejects.toThrow(/immutable/);
    const row = await prisma.report.findUnique({ where: { id } });
    expect(row?.contentMd).toBe("Texto original");
  });

  it("rejects changing contentHash of an approved report", async () => {
    const id = await createReport("APPROVED");
    await expect(
      prisma.report.update({ where: { id }, data: { contentHash: "outro-hash" } }),
    ).rejects.toThrow(/immutable/);
  });

  it("rejects moving an approved report back to draft (which would allow editing)", async () => {
    const id = await createReport("APPROVED");
    await expect(
      prisma.report.update({ where: { id }, data: { status: "DRAFT_AI" } }),
    ).rejects.toThrow(/cannot go from APPROVED to DRAFT_AI/);
  });

  it("allows APPROVED -> SHARED without touching the content", async () => {
    const id = await createReport("APPROVED");
    const shared = await prisma.report.update({
      where: { id },
      data: { status: "SHARED", sharedAt: new Date() },
    });
    expect(shared.status).toBe("SHARED");
  });

  it("rejects deleting an approved report", async () => {
    const id = await createReport("APPROVED");
    await expect(prisma.report.delete({ where: { id } })).rejects.toThrow(/cannot be deleted/);
  });

  it("keeps the trigger in force for raw SQL too", async () => {
    const id = await createReport("APPROVED");
    await expect(
      prisma.$executeRawUnsafe(`UPDATE "Report" SET "contentMd" = 'x' WHERE id = '${id}'`),
    ).rejects.toThrow(/immutable/);
  });
});
