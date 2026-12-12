import { expect, test } from "vitest";
import { hash } from "./covers";
import { estimateBpm, estimateKey } from "./analyze";
import { arrangement, compose, mixFor } from "./demo-audio";

const song = { bpm: 128, key: "Fa minor", durationSec: 60, seed: 1, transpose: 0 };

test("straturile: acapella e vocea, karaoke e instrumentalul", () => {
  const stems = compose({ ...song, durationSec: 20 });
  expect(mixFor("acapella", stems)).toBe(stems.voice);
  expect(mixFor("karaoke", stems)).toBe(stems.backing);
  const peak = mixFor("original", stems).reduce((m, v) => Math.max(m, Math.abs(v)), 0);
  expect(peak).toBeGreaterThan(0.2);
  expect(peak).toBeLessThanOrEqual(1);
});

test("refrenul e cel mai plin moment", () => {
  const level = (at: number) => Object.values(arrangement(at)).reduce((a, b) => a + b, 0);
  expect(level(0.3)).toBeGreaterThan(level(0.15));
  expect(level(0.3)).toBeGreaterThan(level(0.9));
});

// Compune și analizează piese întregi: pe un laptop mai lent trece de cele 5 s implicite.
test("estimează tempo-ul exact și tonalitatea la majoritatea pieselor", () => {
  const keys = ["Do minor", "Mi♭ minor", "Fa minor", "Sol minor", "Do major", "Fa major", "La♭ major", "Si major"];
  let right = 0;
  keys.forEach((key, i) => {
    const bpm = 92 + i * 8;
    const stems = compose({ ...song, key, bpm, seed: i });
    const mix = mixFor("original", stems).subarray(15 * stems.sampleRate, 40 * stems.sampleRate);
    expect(estimateBpm(mix, stems.sampleRate)).toBe(bpm);
    if (estimateKey(mix, stems.sampleRate) === key) right++;
  });
  // Piesele cu acorduri comune între două game rămân ambigue; valoarea oficială o dă worker-ul.
  expect(right).toBeGreaterThanOrEqual(6);
}, 20_000);

test("piesa demo e recunoscută", () => {
  const stems = compose({ ...song, seed: hash("trk_noapte") });
  const mix = mixFor("original", stems).subarray(15 * stems.sampleRate, 45 * stems.sampleRate);
  expect([estimateBpm(mix, stems.sampleRate), estimateKey(mix, stems.sampleRate)]).toEqual([128, "Fa minor"]);
});

test("liniștea nu are tempo sau tonalitate", () => {
  const silence = new Float32Array(220_500);
  expect(estimateBpm(silence, 22_050)).toBeNull();
  expect(estimateKey(silence, 22_050)).toBeNull();
});
