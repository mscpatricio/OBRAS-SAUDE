import { randomUUID } from "node:crypto";
import { afterAll, describe, expect, it } from "vitest";
import { prisma } from "./prisma";

afterAll(() => prisma.$disconnect());

async function insertAuditLog(): Promise<string> {
  const row = await prisma.auditLog.create({
    data: {
      userId: randomUUID(),
      action: "VIEW_PATIENT",
      resourceType: "Patient",
      resourceId: "test-resource",
    },
  });
  return row.id;
}

describe("AuditLog is append-only", () => {
  it("accepts inserts", async () => {
    const id = await insertAuditLog();
    expect(await prisma.auditLog.findUnique({ where: { id } })).not.toBeNull();
  });

  it("rejects UPDATE, even from the table owner", async () => {
    const id = await insertAuditLog();
    await expect(
      prisma.auditLog.update({ where: { id }, data: { action: "TAMPERED" } }),
    ).rejects.toThrow(/append-only/);
    const row = await prisma.auditLog.findUnique({ where: { id } });
    expect(row?.action).toBe("VIEW_PATIENT");
  });

  it("rejects DELETE, even from the table owner", async () => {
    const id = await insertAuditLog();
    await expect(prisma.auditLog.delete({ where: { id } })).rejects.toThrow(/append-only/);
    expect(await prisma.auditLog.findUnique({ where: { id } })).not.toBeNull();
  });

  it("rejects TRUNCATE", async () => {
    await expect(prisma.$executeRawUnsafe('TRUNCATE "AuditLog"')).rejects.toThrow(/append-only/);
  });

  it("the application role has no UPDATE or DELETE privilege on AuditLog", async () => {
    const id = await insertAuditLog();
    for (const statement of [
      `UPDATE "AuditLog" SET action = 'TAMPERED' WHERE id = '${id}'`,
      `DELETE FROM "AuditLog" WHERE id = '${id}'`,
    ]) {
      await expect(
        prisma.$transaction(async (tx) => {
          await tx.$executeRawUnsafe("SET LOCAL ROLE autuam_app");
          await tx.$executeRawUnsafe(statement);
        }),
      ).rejects.toThrow(/permission denied/);
    }
  });

  it("the application role can still insert and read AuditLog", async () => {
    const id = randomUUID();
    const found = await prisma.$transaction(async (tx) => {
      await tx.$executeRawUnsafe("SET LOCAL ROLE autuam_app");
      await tx.$executeRawUnsafe(
        `INSERT INTO "AuditLog" (id, "userId", action, "resourceType", "resourceId")
         VALUES ('${id}', 'u', 'VIEW_ENTRY', 'TimelineEntry', 'r')`,
      );
      return tx.$queryRawUnsafe<{ id: string }[]>(`SELECT id FROM "AuditLog" WHERE id = '${id}'`);
    });
    expect(found).toHaveLength(1);
  });
});
