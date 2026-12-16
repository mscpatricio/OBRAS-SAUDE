import { PrismaPg } from "@prisma/adapter-pg";
import { PrismaClient } from "@/generated/prisma/client";

/**
 * Raw Prisma client. Only modules inside `src/lib/db` (and the seed/tests)
 * may import this file; routes and components must use the context-aware
 * helpers that arrive in ETAPA 2 (spec section 9, roadmap rule 6).
 */
export function createPrismaClient(connectionString: string | undefined): PrismaClient {
  if (!connectionString) {
    throw new Error("DATABASE_URL is not set");
  }
  return new PrismaClient({ adapter: new PrismaPg({ connectionString }) });
}

const globalForPrisma = globalThis as unknown as { autuamPrisma?: PrismaClient };

export function getPrisma(): PrismaClient {
  globalForPrisma.autuamPrisma ??= createPrismaClient(process.env.DATABASE_URL);
  return globalForPrisma.autuamPrisma;
}
