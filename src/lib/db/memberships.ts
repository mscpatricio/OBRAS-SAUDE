import type { MembershipSummary } from "@/lib/auth/context";
import { getPrisma } from "./client";

/**
 * Active memberships of the signed-in user. Runs before a clinic is chosen,
 * so there is no clinic context yet; it only ever reads the caller's own rows.
 */
export async function listActiveMemberships(userId: string): Promise<MembershipSummary[]> {
  const rows = await getPrisma().membership.findMany({
    where: { userId, active: true },
    select: { id: true, clinicId: true, role: true, clinic: { select: { name: true } } },
    orderBy: [{ clinic: { name: "asc" } }, { role: "asc" }],
  });
  return rows.map((row) => ({
    id: row.id,
    clinicId: row.clinicId,
    clinicName: row.clinic.name,
    role: row.role,
  }));
}
