import { describe, expect, it } from "vitest";
import { beatLevel, LEVELS_PER_SEC, loudness, paletteAt, parseHex, type Rgb } from "./motion";

describe("loudness", () => {
  it("dă o valoare pe cadru, față de cel mai tare loc", () => {
    const rate = 3000;
    const samples = new Float32Array(rate * 2).map((_, i) => (i < rate ? 0.25 : 0.5) * (i % 2 ? 1 : -1));
    const levels = loudness(samples, rate);
    expect(levels).toHaveLength(2 * LEVELS_PER_SEC);
    expect(levels[0]).toBeCloseTo(0.5);
    expect(levels.at(-1)).toBeCloseTo(1);
  });
  it("liniștea rămâne zero", () => {
    expect([...loudness(new Float32Array(900), 300)].every((v) => v === 0)).toBe(true);
  });
});

describe("culori", () => {
  it("citește un cod hex și întoarce gri pentru altceva", () => {
    expect(parseHex(" #CCFF00")).toEqual([204, 255, 0]);
    expect(parseHex("")).toEqual([128, 128, 128]);
  });
  it("amestecă treptele vecine și se oprește la capete", () => {
    const palette: Rgb[] = [[0, 0, 0], [100, 100, 100], [200, 0, 0]];
    expect(paletteAt(palette, 0.25)).toEqual([50, 50, 50]);
    expect(paletteAt(palette, 2)).toEqual([200, 0, 0]);
  });
});

it("pulsul e cel mai tare pe bătaie", () => {
  expect(beatLevel(0, 120)).toBeGreaterThan(beatLevel(0.25, 120));
  expect(beatLevel(0.5, 120)).toBeCloseTo(beatLevel(0, 120));
});
