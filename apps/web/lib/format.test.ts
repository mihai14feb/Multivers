import { expect, test } from "vitest";
import { fold, formatAgo, formatCompact, formatDay, formatNumber, formatSigned, formatTime, handleOf, initials, plural } from "./format";
import { normalizeIsrc, titleFromFile } from "./upload";

test("timp și numere", () => {
  expect(formatTime(221)).toBe("3:41");
  expect(formatSigned(-18, "%")).toBe("−18 %");
  expect(formatSigned(20, "%")).toBe("+20 %");
  expect(formatNumber(1284302)).toBe("1.284.302");
  expect(formatNumber(4210)).toBe("4.210");
  expect(formatCompact(3_200_000)).toBe("3,2 mil.");
});

test("pluralul românesc", () => {
  expect(plural(1, "clip", "clipuri")).toBe("1 clip");
  expect(plural(2, "clip", "clipuri")).toBe("2 clipuri");
  expect(plural(20, "clip", "clipuri")).toBe("20 de clipuri");
  expect(plural(101, "clip", "clipuri")).toBe("101 clipuri");
});

test("date", () => {
  const now = new Date(2026, 11, 12, 15, 0);
  expect(formatDay(new Date(2026, 11, 12, 14, 5).toISOString(), now)).toBe("azi, 14:05");
  expect(formatDay(new Date(2026, 11, 11, 23, 0).toISOString(), now)).toBe("ieri");
  expect(formatAgo(new Date(now.getTime() - 12 * 60_000).toISOString(), now)).toBe("acum 12 minute");
});

test("o dată din viitor are și ea nume", () => {
  const now = new Date(2026, 11, 12, 15, 0);
  expect(formatDay(new Date(2026, 11, 13, 10, 0).toISOString(), now)).toBe("mâine");
  expect(formatDay(new Date(2026, 11, 19, 10, 0).toISOString(), now)).toBe("19 dec.");
});

test("texte", () => {
  expect(initials("Vară fără tine")).toBe("VFT");
  expect(fold("Vară ȘȚ")).toBe("vara st");
  expect(handleOf("Artist Demo")).toBe("@artistdemo");
  expect(titleFromFile("noapte-pe-a2_master.wav")).toBe("Noapte pe a2");
  expect(normalizeIsrc("roa12 26 00417")).toBe("RO-A12-26-00417");
  expect(normalizeIsrc("123")).toBeNull();
});
