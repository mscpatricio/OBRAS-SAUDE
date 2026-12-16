"use server";

import { headers } from "next/headers";
import { redirect } from "next/navigation";
import { z } from "zod";
import { markSignedIn } from "@/lib/auth/session-cookies";
import { createSupabaseServerClient } from "@/lib/auth/supabase/server";
import { auditStandalone } from "@/lib/db/audit";

export interface LoginState {
  error?: string;
  info?: string;
}

const passwordSchema = z.object({
  email: z.email("Informe um e-mail válido."),
  password: z.string().min(1, "Informe a senha."),
});

const magicLinkSchema = z.object({
  email: z.email("Informe um e-mail válido."),
});

const NOT_CONFIGURED = "O login ainda não está configurado neste ambiente.";

export async function passwordLoginAction(_prev: LoginState, form: FormData): Promise<LoginState> {
  const parsed = passwordSchema.safeParse({ email: form.get("email"), password: form.get("password") });
  if (!parsed.success) {
    return { error: parsed.error.issues[0]?.message };
  }
  const supabase = await createSupabaseServerClient();
  if (!supabase) {
    return { error: NOT_CONFIGURED };
  }
  const { data, error } = await supabase.auth.signInWithPassword(parsed.data);
  if (error || !data.user) {
    // Same message whatever the cause, so accounts cannot be enumerated.
    return { error: "E-mail ou senha incorretos." };
  }
  await markSignedIn(data.user.id);
  await auditStandalone(
    { userId: data.user.id },
    { action: "SIGN_IN", resourceType: "User", resourceId: data.user.id, metadata: { method: "password" } },
  );
  redirect("/home");
}

export async function magicLinkAction(_prev: LoginState, form: FormData): Promise<LoginState> {
  const parsed = magicLinkSchema.safeParse({ email: form.get("email") });
  if (!parsed.success) {
    return { error: parsed.error.issues[0]?.message };
  }
  const supabase = await createSupabaseServerClient();
  if (!supabase) {
    return { error: NOT_CONFIGURED };
  }
  const origin = (await headers()).get("origin") ?? "";
  // shouldCreateUser: false — accounts only come from clinic invitations.
  await supabase.auth.signInWithOtp({
    email: parsed.data.email,
    options: { shouldCreateUser: false, emailRedirectTo: `${origin}/auth/callback` },
  });
  return { info: "Se este e-mail tiver acesso, enviamos um link para entrar. Ele vale por pouco tempo." };
}
