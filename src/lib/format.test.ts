import { describe, expect, it } from "vitest";
import { formatDate, formatDateTime } from "./format";

describe("format", () => {
  it("keeps calendar dates on the same day", () => {
    expect(formatDate(new Date("2019-04-12T00:00:00Z"))).toBe("12/04/2019");
  });
  it("shows instants in São Paulo time", () => {
    expect(formatDateTime(new Date("2026-12-16T13:15:00Z"))).toBe("16/12/2026, 10:15");
  });
});
