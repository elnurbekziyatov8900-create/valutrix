import { describe, expect, it } from "vitest";

import { isWinter, newYearMoment } from "./season";

/** A UTC instant for a wall-clock time in Tashkent (UTC+5, no daylight saving). */
const tashkent = (iso: string) => new Date(`${iso}+05:00`);

describe("isWinter", () => {
  it("starts on 1 December in Tashkent", () => {
    expect(isWinter(tashkent("2026-11-30T23:59:00"))).toBe(false);
    expect(isWinter(tashkent("2026-12-01T00:00:00"))).toBe(true);
  });

  it("is on through the holidays and the old New Year", () => {
    expect(isWinter(tashkent("2026-12-31T23:00:00"))).toBe(true);
    expect(isWinter(tashkent("2027-01-14T23:59:00"))).toBe(true);
  });

  it("switches itself off from 15 January", () => {
    expect(isWinter(tashkent("2027-01-15T00:00:00"))).toBe(false);
    expect(isWinter(tashkent("2027-07-01T12:00:00"))).toBe(false);
  });

  it("follows Tashkent time, not the device's UTC date", () => {
    // 30 Nov 19:30 UTC is already 1 Dec 00:30 in Tashkent.
    expect(isWinter(new Date("2026-11-30T19:30:00Z"))).toBe(true);
  });
});

describe("newYearMoment", () => {
  it("counts down to midnight on 1 January in Tashkent", () => {
    expect(newYearMoment(tashkent("2026-12-07T10:30:00"))).toEqual({
      kind: "countdown",
      days: 24,
      hours: 13,
      minutes: 30,
    });
  });

  it("shows the last minute before midnight", () => {
    expect(newYearMoment(tashkent("2026-12-31T23:59:00"))).toEqual({
      kind: "countdown",
      days: 0,
      hours: 0,
      minutes: 1,
    });
  });

  it("celebrates once the new year has started", () => {
    expect(newYearMoment(tashkent("2027-01-01T00:00:00"))).toEqual({
      kind: "celebrate",
      year: 2027,
    });
    expect(newYearMoment(tashkent("2027-01-10T08:00:00"))).toEqual({
      kind: "celebrate",
      year: 2027,
    });
  });

  it("is nothing outside the winter season", () => {
    expect(newYearMoment(tashkent("2027-03-01T08:00:00"))).toBeNull();
  });
});
