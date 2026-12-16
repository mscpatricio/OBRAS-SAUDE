import { execSync } from "node:child_process";
import { createPrismaClient } from "@/lib/db/client";
import { getTestDatabaseUrl } from "./test-database";

/**
 * Rebuilds the test database from scratch before the DB test run:
 * drop schema -> apply every migration (including the hand-written SQL) -> seed.
 * Doubles as the acceptance check that the database can be recreated from zero.
 */
export default async function setup(): Promise<void> {
  const url = getTestDatabaseUrl();

  const prisma = createPrismaClient(url);
  try {
    await prisma.$executeRawUnsafe("DROP SCHEMA IF EXISTS public CASCADE");
    await prisma.$executeRawUnsafe("CREATE SCHEMA public");
  } finally {
    await prisma.$disconnect();
  }

  const env = { ...process.env, DATABASE_URL: url, DIRECT_URL: url };
  execSync("pnpm exec prisma migrate deploy", { env, stdio: "pipe" });
  execSync("pnpm exec tsx prisma/seed/index.ts", { env, stdio: "pipe" });
}
