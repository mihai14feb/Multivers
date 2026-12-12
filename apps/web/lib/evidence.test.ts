import { describe, expect, it } from "vitest";
import { judgeWords, peaksOf, shownPct } from "./evidence";

describe("panoul de dovadă", () => {
  it("rotunjește procentul fără să treacă pragul de 40 sau de 10", () => {
    expect([89.5, 100, 40, 39.7, 39.4, 31.7, 9.6, 4.9, 0].map(shownPct)).toEqual([90, 100, 40, 39, 39, 32, 9, 5, 0]);
  });
  it("numește cine a judecat sunetul, doar când știe", () => {
    expect(["fingerprint", "listener", "altcineva", null, undefined].map(judgeWords)).toEqual(["amprenta audio", "al doilea ascultător", null, null, null]);
  });
  it("scoate vârfurile undei din sunetul decodat", () => {
    const peaks = peaksOf(Float32Array.from([0, 0.1, -0.5, 0.2, 0, 0, 0.25, -0.25]), 4);
    expect(peaks.map((p) => +p.toFixed(2))).toEqual([0.2, 1, 0, 0.5]);
    expect(peaksOf(new Float32Array(8), 2)).toEqual([0, 0]);
  });
});
