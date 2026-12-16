import { describe, expect, it } from "vitest";
import { canReadClinicalContent, patientAccessWhere, readableVisibilities } from "./access";

describe("readableVisibilities", () => {
  it("teacher only reads SCHOOL", () => {
    expect(readableVisibilities("TEACHER")).toEqual(["SCHOOL"]);
  });
  it("parent reads FAMILY and SCHOOL, never CLINIC_ONLY", () => {
    expect(readableVisibilities("PARENT")).toEqual(["FAMILY", "SCHOOL"]);
  });
  it("therapist reads everything", () => {
    expect(readableVisibilities("THERAPIST")).toEqual(["CLINIC_ONLY", "FAMILY", "SCHOOL"]);
  });
  it("admin reads no entries", () => {
    expect(readableVisibilities("CLINIC_ADMIN")).toEqual([]);
    expect(canReadClinicalContent("CLINIC_ADMIN")).toBe(false);
  });
});

describe("patientAccessWhere", () => {
  const base = { userId: "u1", clinicId: "c1" };
  it("always scopes by the session clinic", () => {
    for (const role of ["CLINIC_ADMIN", "THERAPIST", "PARENT", "TEACHER"] as const) {
      expect(patientAccessWhere({ ...base, role })).toMatchObject({ clinicId: "c1" });
    }
  });
  it("requires an active care-team link for therapists", () => {
    expect(patientAccessWhere({ ...base, role: "THERAPIST" })).toMatchObject({
      careTeam: { some: { userId: "u1", active: true } },
    });
  });
  it("requires a non-revoked, non-expired school access for teachers", () => {
    const now = new Date("2026-12-16T12:00:00Z");
    expect(patientAccessWhere({ ...base, role: "TEACHER" }, now)).toMatchObject({
      schoolAccess: {
        some: { userId: "u1", revokedAt: null, OR: [{ expiresAt: null }, { expiresAt: { gt: now } }] },
      },
    });
  });
});
