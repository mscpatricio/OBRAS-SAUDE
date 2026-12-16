/**
 * Deterministic plan for the fictitious seed. Pure data: no database, no clock
 * (the caller passes the anchor date), so it can be unit-tested and reused by
 * later stages to check analytics against known numbers.
 *
 * ALL PEOPLE, SCHOOLS AND EVENTS HERE ARE FICTITIOUS.
 *
 * Design (patient "Lucas", 30 days ending on a Sunday):
 *  - one sleep entry every morning (sleepHoursPreviousNight);
 *  - 8 nights with < 6 h of sleep: 6 before school days, 2 before weekends;
 *  - school crises on 5 of the 6 school days after a short night,
 *    and on only 2 of the 14 school days after a normal night.
 */

export const SEED_DAYS = 30;
export const SLEEP_THRESHOLD_HOURS = 6;

/** São Paulo has had no DST since 2019: fixed UTC-3. */
const SAO_PAULO_OFFSET_HOURS = -3;

export const ids = {
  clinic: "seed-clinic-horizonte",
  users: {
    admin: "00000000-0000-4000-8000-000000000001",
    therapistAba: "00000000-0000-4000-8000-000000000002",
    therapistFono: "00000000-0000-4000-8000-000000000003",
    parentLucas: "00000000-0000-4000-8000-000000000004",
    parentMarina: "00000000-0000-4000-8000-000000000005",
    teacher: "00000000-0000-4000-8000-000000000006",
  },
  patients: {
    lucas: "seed-patient-lucas",
    marina: "seed-patient-marina",
  },
} as const;

export const SCHOOL_NAME = "Escola Municipal Fictícia Arco-Íris";

/** Weekday (0 = Sunday … 6 = Saturday) of day `index`, given the last day is a Sunday. */
export function weekdayOf(index: number): number {
  return (((index - (SEED_DAYS - 1)) % 7) + 7) % 7;
}

export function isSchoolDay(index: number): boolean {
  const weekday = weekdayOf(index);
  return weekday >= 1 && weekday <= 5;
}

export const schoolDayIndexes: readonly number[] = Array.from(
  { length: SEED_DAYS },
  (_, i) => i,
).filter(isSchoolDay);

/** Positions (within schoolDayIndexes) whose previous night was short. */
const SHORT_SLEEP_SCHOOL_POSITIONS = [1, 4, 8, 11, 15, 18] as const;
/** Of those, the ones with NO crisis at school. */
const SHORT_SLEEP_NO_CRISIS_POSITIONS = [11] as const;
/** Positions with a normal previous night that still had a crisis. */
const NORMAL_SLEEP_CRISIS_POSITIONS = [6, 13] as const;

const shortSleepSchoolDays = new Set<number>(
  SHORT_SLEEP_SCHOOL_POSITIONS.map((p) => schoolDayIndexes[p]),
);
const shortSleepNoCrisisDays = new Set<number>(
  SHORT_SLEEP_NO_CRISIS_POSITIONS.map((p) => schoolDayIndexes[p]),
);
const normalSleepCrisisDays = new Set<number>(
  NORMAL_SLEEP_CRISIS_POSITIONS.map((p) => schoolDayIndexes[p]),
);
/** Short nights before a non-school day (no school, so no school crisis possible). */
const shortSleepWeekendDays = new Set<number>([7, 21]);

export interface DayPlan {
  index: number;
  weekday: number;
  schoolDay: boolean;
  sleepHoursPreviousNight: number;
  schoolCrisis: boolean;
}

const SHORT_SLEEP_VALUES = [4.5, 5, 5.5] as const;
const NORMAL_SLEEP_VALUES = [7.5, 8, 8.5, 9] as const;

export const dayPlans: readonly DayPlan[] = Array.from({ length: SEED_DAYS }, (_, index) => {
  const short = shortSleepSchoolDays.has(index) || shortSleepWeekendDays.has(index);
  const sleepHoursPreviousNight = short
    ? SHORT_SLEEP_VALUES[index % SHORT_SLEEP_VALUES.length]
    : NORMAL_SLEEP_VALUES[index % NORMAL_SLEEP_VALUES.length];
  const schoolCrisis =
    (shortSleepSchoolDays.has(index) && !shortSleepNoCrisisDays.has(index)) ||
    normalSleepCrisisDays.has(index);
  return {
    index,
    weekday: weekdayOf(index),
    schoolDay: isSchoolDay(index),
    sleepHoursPreviousNight,
    schoolCrisis,
  };
});

/**
 * Numbers the seed is built to produce. ETAPA 7 analytics tests must find
 * exactly these for patient Lucas over the full 30 days.
 */
export const expectedSleepVsSchoolCrisis = {
  shortSleepNights: 8,
  shortSleepSchoolDays: 6,
  schoolCrisesAfterShortSleep: 5,
  normalSleepSchoolDays: 14,
  schoolCrisesAfterNormalSleep: 2,
  totalSchoolCrises: 7,
} as const;

/**
 * Most recent Sunday (São Paulo calendar) on or before `now`, as the UTC
 * instant of local midnight. Day SEED_DAYS - 1 falls on this date.
 */
export function anchorSunday(now: Date): Date {
  const local = new Date(now.getTime() + SAO_PAULO_OFFSET_HOURS * 3_600_000);
  const daysSinceSunday = local.getUTCDay();
  return new Date(
    Date.UTC(
      local.getUTCFullYear(),
      local.getUTCMonth(),
      local.getUTCDate() - daysSinceSunday,
      -SAO_PAULO_OFFSET_HOURS,
    ),
  );
}

/** UTC instant for day `index` at local São Paulo time hh:mm. */
export function atLocalTime(anchor: Date, index: number, hours: number, minutes = 0): Date {
  const dayOffset = index - (SEED_DAYS - 1);
  return new Date(anchor.getTime() + ((dayOffset * 24 + hours) * 60 + minutes) * 60_000);
}
