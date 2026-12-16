"use server";

import { redirect } from "next/navigation";
import { auditStandalone } from "@/lib/db/audit";
import { clearSessionCookies } from "./session-cookies";
import { createSupabaseServerClient } from "./supabase/server";

export async function signOutAction(): Promise<void> {
  const supabase = await createSupabaseServerClient();
  if (supabase) {
    const { data } = await supabase.auth.getUser();
    if (data.user) {
      await auditStandalone(
        { userId: data.user.id },
        { action: "SIGN_OUT", resourceType: "User", resourceId: data.user.id },
      );
    }
    await supabase.auth.signOut();
  }
  await clearSessionCookies();
  redirect("/login");
}
