export interface SupabaseConfig {
  url: string;
  anonKey: string;
}

/** Null until the Supabase project keys are configured (see .env.example). */
export function getSupabaseConfig(): SupabaseConfig | null {
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const anonKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;
  return url && anonKey ? { url, anonKey } : null;
}

export const COOKIE_MEMBERSHIP = "autuam_membership";
export const COOKIE_PROFESSIONAL = "autuam_pro";
export const COOKIE_LAST_SEEN = "autuam_last_seen";
