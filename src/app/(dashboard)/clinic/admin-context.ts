import { notFound } from "next/navigation";
import type { AccessContext } from "@/lib/auth/context";
import { getContext } from "@/lib/auth/session";

/** Clinic pages are for CLINIC_ADMIN only; everyone else gets a 404. */
export async function getAdminContext(): Promise<AccessContext> {
  const ctx = await getContext();
  if (ctx.role !== "CLINIC_ADMIN") {
    notFound();
  }
  return ctx;
}
