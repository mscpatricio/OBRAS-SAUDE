"use server";

import { redirect } from "next/navigation";
import { z } from "zod";
import { selectMembershipCookie } from "@/lib/auth/session-cookies";
import { createSupabaseServerClient } from "@/lib/auth/supabase/server";
import { auditStandalone } from "@/lib/db/audit";
import { listActiveMemberships } from "@/lib/db/memberships";

const schema = z.object({ membershipId: z.string().min(1).max(64) });

export async function selectClinicAction(form: FormData): Promise<void> {
  const parsed = schema.safeParse({ membershipId: form.get("membershipId") });
  const supabase = await createSupabaseServerClient();
  const user = supabase ? (await supabase.auth.getUser()).data.user : null;
  if (!user) {
    redirect("/login");
  }
  if (!parsed.success) {
    redirect("/select-clinic");
  }
  // Only accept one of the caller's own active memberships.
  const membership = (await listActiveMemberships(user.id)).find((m) => m.id === parsed.data.membershipId);
  if (!membership) {
    redirect("/select-clinic");
  }
  await selectMembershipCookie(membership.id);
  await auditStandalone(
    { userId: user.id, clinicId: membership.clinicId },
    { action: "SELECT_CLINIC", resourceType: "Membership", resourceId: membership.id, metadata: { role: membership.role } },
  );
  redirect("/home");
}
