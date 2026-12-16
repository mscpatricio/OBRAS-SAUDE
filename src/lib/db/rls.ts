import type { AccessContext } from "@/lib/auth/context";
import type { Prisma } from "@/generated/prisma/client";
import { getPrisma } from "./client";

export type Tx = Prisma.TransactionClient;

/**
 * Runs `fn` in a transaction where Postgres RLS sees the caller:
 * sets app.user_id / app.clinic_id / app.role and switches to the
 * non-owner role `autuam_app`, so policies apply even if the connection
 * user owns the tables. Everything is LOCAL to the transaction.
 */
export async function withAccessContext<T>(ctx: AccessContext, fn: (tx: Tx) => Promise<T>): Promise<T> {
  return getPrisma().$transaction(async (tx) => {
    await tx.$executeRaw`
      SELECT set_config('app.user_id', ${ctx.userId}, true),
             set_config('app.clinic_id', ${ctx.clinicId}, true),
             set_config('app.role', ${ctx.role}, true)`;
    await tx.$executeRawUnsafe("SET LOCAL ROLE autuam_app");
    return fn(tx);
  });
}
