import assert from "node:assert/strict";
import { test } from "vitest";

import { formatDateTimeIST, formatInr, formatRelativeMinutes, INVALID_FALLBACK } from "./format";

test("converts UTC to IST", () => {
  const out = formatDateTimeIST("2026-12-22T10:18:02Z");
  assert.match(out, /22 Dec 2026.*03:48\s?pm IST/i);
});

test("crosses the date boundary", () => {
  assert.match(formatDateTimeIST("2026-12-31T20:00:00Z"), /01 Jan 2027.*01:30\s?am IST/i);
});

test("reads every supported input form as the same instant", () => {
  const expected = formatDateTimeIST("2026-12-22T10:18:02Z");
  for (const value of [
    "2026-12-22 10:18:02 UTC",
    "2026-12-22T10:18:02",
    "2026-12-22T15:48:02+05:30",
    "2026-12-22T10:18:02.123456+00:00",
    new Date("2026-12-22T10:18:02Z"),
  ]) {
    assert.equal(formatDateTimeIST(value), expected);
  }
});

test("falls back on invalid dates", () => {
  for (const value of ["", "soon", "2026-02-30T10:00:00Z", "2026-13-01T10:00:00Z", new Date("x"), null, undefined]) {
    assert.equal(formatDateTimeIST(value), INVALID_FALLBACK);
  }
});

test("honours a time zone override and survives a bad one", () => {
  assert.match(formatDateTimeIST("2026-12-22T10:18:00Z", { timeZone: "UTC" }), /10:18\s?am UTC/i);
  assert.match(formatDateTimeIST("2026-12-22T10:18:00Z", { timeZone: "Mars/Base" }), /IST/);
});

test("formats relative minutes", () => {
  assert.equal(formatRelativeMinutes(145), "in 2h 25m");
  assert.equal(formatRelativeMinutes(-5), "5m ago");
  assert.equal(formatRelativeMinutes(120), "in 2h");
  assert.equal(formatRelativeMinutes(0), "now");
  assert.equal(formatRelativeMinutes(NaN), INVALID_FALLBACK);
});

test("formats rupees", () => {
  assert.equal(formatInr(125000), "₹1,25,000");
  assert.equal(formatInr(24, 2), "₹24.00");
  assert.equal(formatInr(undefined), INVALID_FALLBACK);
});
