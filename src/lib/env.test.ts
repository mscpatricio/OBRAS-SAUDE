import { describe, expect, it } from "vitest";
import { parseServerEnv } from "./env";

describe("parseServerEnv", () => {
  it("applies product defaults when variables are empty", () => {
    const env = parseServerEnv({ PATTERN_WINDOW_DAYS: "", STT_PROVIDER: "" });
    expect(env.PATTERN_WINDOW_DAYS).toBe(14);
    expect(env.PATTERN_MIN_EVENTS).toBe(5);
    expect(env.SLEEP_THRESHOLD_HOURS).toBe(6);
    expect(env.AUDIO_RETENTION_DAYS).toBe(30);
    expect(env.STT_PROVIDER).toBe("openai");
    expect(env.ANTHROPIC_MODEL).toBe("claude-sonnet-5-5");
    expect(env.ANTHROPIC_API_KEY).toBeUndefined();
  });

  it("rejects a pattern window outside 7–30 days", () => {
    expect(() => parseServerEnv({ PATTERN_WINDOW_DAYS: "45" })).toThrow(/PATTERN_WINDOW_DAYS/);
    expect(() => parseServerEnv({ PATTERN_WINDOW_DAYS: "6" })).toThrow(/PATTERN_WINDOW_DAYS/);
  });

  it("rejects an unknown STT provider", () => {
    expect(() => parseServerEnv({ STT_PROVIDER: "whisper-local" })).toThrow(/STT_PROVIDER/);
  });

  it("never includes variable values in the error message", () => {
    const secret = "sk-very-secret-value";
    try {
      parseServerEnv({ STT_PROVIDER: secret });
      expect.unreachable();
    } catch (error) {
      expect(String(error)).not.toContain(secret);
    }
  });
});
