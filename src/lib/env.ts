import { z } from "zod";

/** Empty strings in .env files are treated as "not set". */
const optionalString = z.preprocess(
  (value) => (value === "" ? undefined : value),
  z.string().optional(),
);

const intWithDefault = (fallback: number, min: number, max: number) =>
  z.preprocess(
    (value) => (value === "" || value === undefined ? fallback : value),
    z.coerce.number().int().min(min).max(max),
  );

export const serverEnvSchema = z.object({
  NEXT_PUBLIC_SUPABASE_URL: optionalString,
  NEXT_PUBLIC_SUPABASE_ANON_KEY: optionalString,
  SUPABASE_SERVICE_ROLE_KEY: optionalString,
  DATABASE_URL: optionalString,
  DIRECT_URL: optionalString,

  FIELD_ENCRYPTION_KEY: optionalString,

  ANTHROPIC_API_KEY: optionalString,
  ANTHROPIC_MODEL: z.preprocess(
    (value) => (value === "" || value === undefined ? "claude-sonnet-5-5" : value),
    z.string().min(1),
  ),
  STT_PROVIDER: z.preprocess(
    (value) => (value === "" || value === undefined ? "openai" : value),
    z.enum(["openai", "deepgram"]),
  ),
  OPENAI_API_KEY: optionalString,
  DEEPGRAM_API_KEY: optionalString,

  TRIGGER_SECRET_KEY: optionalString,

  // Spec section 3, Module C: default window 14 days, configurable 7–30.
  PATTERN_WINDOW_DAYS: intWithDefault(14, 7, 30),
  PATTERN_MIN_EVENTS: intWithDefault(5, 1, 1000),
  SLEEP_THRESHOLD_HOURS: intWithDefault(6, 1, 24),
  AUDIO_RETENTION_DAYS: intWithDefault(30, 1, 3650),
});

export type ServerEnv = z.infer<typeof serverEnvSchema>;

/**
 * Parses environment variables. Error messages list only variable names,
 * never values, so secrets cannot leak into logs.
 */
export function parseServerEnv(source: Record<string, string | undefined>): ServerEnv {
  const result = serverEnvSchema.safeParse(source);
  if (!result.success) {
    const names = result.error.issues.map((issue) => issue.path.join(".")).join(", ");
    throw new Error(`Invalid environment variables: ${names}`);
  }
  return result.data;
}
