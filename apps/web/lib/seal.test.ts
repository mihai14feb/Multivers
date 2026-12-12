import { expect, it } from "vitest";
import { sealOf } from "./seal";

const signature = "zI6XmcfXwzIqHPHqADwPv+OFh+t12Oze/e/gVBUNDv9LHWbbgM+68R3u+SQKuvHu".repeat(20);

it("aceeași semnătură dă același sigiliu, cu valori între 0 și 1", () => {
  const seal = sealOf(signature);
  expect(seal).toEqual(sealOf(signature));
  expect(seal).toHaveLength(64);
  expect(seal.every((v) => v >= 0 && v <= 1)).toBe(true);
  expect(new Set(seal).size).toBeGreaterThan(20);
});

it("un singur caracter schimbat, oriunde, schimbă sigiliul", () => {
  for (const at of [0, 700, signature.length - 1]) {
    const other = signature.slice(0, at) + "#" + signature.slice(at + 1);
    expect(sealOf(other)).not.toEqual(sealOf(signature));
  }
});
