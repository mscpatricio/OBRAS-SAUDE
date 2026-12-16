import { describe, expect, it } from "vitest";
import {
  type MembershipSummary,
  PROFESSIONAL_IDLE_TIMEOUT_MS,
  isIdleExpired,
  resolveContext,
} from "./context";

const m = (id: string, role: MembershipSummary["role"], clinicId = "c1"): MembershipSummary => ({
  id,
  clinicId,
  clinicName: `Clínica ${clinicId}`,
  role,
});

describe("resolveContext", () => {
  it("uses the only membership directly", () => {
    const result = resolveContext({
      userId: "u1",
      authenticatorLevel: "aal1",
      memberships: [m("m1", "PARENT")],
      selectedMembershipId: undefined,
    });
    expect(result).toMatchObject({ kind: "ok", context: { userId: "u1", clinicId: "c1", role: "PARENT" } });
  });

  it("asks to pick a clinic when there are several and none is selected", () => {
    const result = resolveContext({
      userId: "u1",
      authenticatorLevel: "aal1",
      memberships: [m("m1", "PARENT", "c1"), m("m2", "PARENT", "c2")],
      selectedMembershipId: undefined,
    });
    expect(result.kind).toBe("select-clinic");
  });

  it("ignores a selected membership that is not the user's", () => {
    const result = resolveContext({
      userId: "u1",
      authenticatorLevel: "aal2",
      memberships: [m("m1", "PARENT", "c1"), m("m2", "PARENT", "c2")],
      selectedMembershipId: "someone-elses",
    });
    expect(result.kind).toBe("select-clinic");
  });

  it("honours a valid selection", () => {
    const result = resolveContext({
      userId: "u1",
      authenticatorLevel: "aal1",
      memberships: [m("m1", "PARENT", "c1"), m("m2", "TEACHER", "c2")],
      selectedMembershipId: "m2",
    });
    expect(result).toMatchObject({ kind: "ok", context: { clinicId: "c2", role: "TEACHER" } });
  });

  it.each(["CLINIC_ADMIN", "THERAPIST"] as const)("requires MFA (aal2) for %s", (role) => {
    const base = { userId: "u1", memberships: [m("m1", role)], selectedMembershipId: undefined };
    expect(resolveContext({ ...base, authenticatorLevel: "aal1" }).kind).toBe("mfa-required");
    expect(resolveContext({ ...base, authenticatorLevel: "aal2" }).kind).toBe("ok");
  });

  it.each(["PARENT", "TEACHER"] as const)("does not require MFA for %s", (role) => {
    const result = resolveContext({
      userId: "u1",
      authenticatorLevel: "aal1",
      memberships: [m("m1", role)],
      selectedMembershipId: undefined,
    });
    expect(result.kind).toBe("ok");
  });

  it("reports users without any active membership", () => {
    const result = resolveContext({
      userId: "u1",
      authenticatorLevel: "aal2",
      memberships: [],
      selectedMembershipId: undefined,
    });
    expect(result.kind).toBe("no-membership");
  });
});

describe("isIdleExpired (30 minutes)", () => {
  const now = 1_000_000_000;
  it("keeps sessions active up to 30 minutes", () => {
    expect(isIdleExpired(now - PROFESSIONAL_IDLE_TIMEOUT_MS, now)).toBe(false);
  });
  it("expires after 30 minutes without activity", () => {
    expect(isIdleExpired(now - PROFESSIONAL_IDLE_TIMEOUT_MS - 1, now)).toBe(true);
  });
  it("does not expire when there is no previous activity mark", () => {
    expect(isIdleExpired(undefined, now)).toBe(false);
    expect(isIdleExpired(Number.NaN, now)).toBe(false);
  });
});
