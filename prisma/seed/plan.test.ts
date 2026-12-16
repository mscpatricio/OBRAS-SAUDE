import { describe, expect, it } from "vitest";
import {
  SEED_DAYS,
  SLEEP_THRESHOLD_HOURS,
  anchorSunday,
  atLocalTime,
  dayPlans,
  expectedSleepVsSchoolCrisis,
} from "./plan";

describe("seed plan", () => {
  it("covers 30 days ending on a Sunday with 20 school days", () => {
    expect(dayPlans).toHaveLength(SEED_DAYS);
    expect(dayPlans[SEED_DAYS - 1].weekday).toBe(0);
    expect(dayPlans.filter((d) => d.schoolDay)).toHaveLength(20);
  });

  it("only places school crises on school days", () => {
    expect(dayPlans.filter((d) => d.schoolCrisis && !d.schoolDay)).toHaveLength(0);
  });

  it("builds a clear relation between short nights and school crises", () => {
    const short = dayPlans.filter((d) => d.sleepHoursPreviousNight < SLEEP_THRESHOLD_HOURS);
    const shortSchool = short.filter((d) => d.schoolDay);
    const normalSchool = dayPlans.filter(
      (d) => d.schoolDay && d.sleepHoursPreviousNight >= SLEEP_THRESHOLD_HOURS,
    );

    const actual = {
      shortSleepNights: short.length,
      shortSleepSchoolDays: shortSchool.length,
      schoolCrisesAfterShortSleep: shortSchool.filter((d) => d.schoolCrisis).length,
      normalSleepSchoolDays: normalSchool.length,
      schoolCrisesAfterNormalSleep: normalSchool.filter((d) => d.schoolCrisis).length,
      totalSchoolCrises: dayPlans.filter((d) => d.schoolCrisis).length,
    };
    expect(actual).toEqual(expectedSleepVsSchoolCrisis);

    const rateShort = actual.schoolCrisesAfterShortSleep / actual.shortSleepSchoolDays;
    const rateNormal = actual.schoolCrisesAfterNormalSleep / actual.normalSleepSchoolDays;
    expect(rateShort).toBeGreaterThan(rateNormal * 4);
  });
});

describe("seed dates (São Paulo, UTC-3)", () => {
  it("anchors on the most recent local Sunday", () => {
    // Wednesday 2026-12-16 10:00 in São Paulo -> Sunday 2026-12-13 00:00 local.
    const anchor = anchorSunday(new Date("2026-12-16T13:00:00Z"));
    expect(anchor.toISOString()).toBe("2026-12-13T03:00:00.000Z");
  });

  it("treats a Sunday 22:00 local as still that Sunday", () => {
    const anchor = anchorSunday(new Date("2026-12-14T01:00:00Z"));
    expect(anchor.toISOString()).toBe("2026-12-13T03:00:00.000Z");
  });

  it("converts local times to UTC instants", () => {
    const anchor = new Date("2026-12-13T03:00:00Z");
    expect(atLocalTime(anchor, SEED_DAYS - 1, 10, 15).toISOString()).toBe("2026-12-13T13:15:00.000Z");
    expect(atLocalTime(anchor, 0, 7, 30).toISOString()).toBe("2026-11-14T10:30:00.000Z");
  });
});
