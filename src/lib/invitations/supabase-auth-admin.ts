import { createClient } from "@supabase/supabase-js";
import type { AuthAdmin } from "./ports";

/**
 * Creates invited accounts with the service-role key (server only) and sends
 * the magic link through Supabase Auth's own e-mail.
 */
export class SupabaseAuthAdmin implements AuthAdmin {
  readonly isFake = false;

  constructor(
    private readonly url: string,
    private readonly anonKey: string,
    private readonly serviceRoleKey: string,
  ) {}

  async ensureUser(email: string, knownUserId: string | null): Promise<string> {
    if (knownUserId) {
      return knownUserId;
    }
    const admin = createClient(this.url, this.serviceRoleKey, {
      auth: { autoRefreshToken: false, persistSession: false },
    });
    const { data, error } = await admin.auth.admin.createUser({ email, email_confirm: true });
    if (error || !data.user) {
      throw new Error("Could not create the invited account");
    }
    return data.user.id;
  }

  async sendSignInLink(email: string, redirectTo: string): Promise<void> {
    const client = createClient(this.url, this.anonKey, { auth: { persistSession: false } });
    const { error } = await client.auth.signInWithOtp({
      email,
      options: { shouldCreateUser: false, emailRedirectTo: redirectTo },
    });
    if (error) {
      throw new Error("Could not send the sign-in link");
    }
  }
}
