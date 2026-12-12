import { expect, test } from "vitest";
import { encodeWav, peaks, readAudioInfo } from "./wav";

test("un WAV scris de noi se citește la loc", async () => {
  const blob = encodeWav([new Float32Array(44_100), new Float32Array(44_100)], 44_100);
  const info = readAudioInfo(await blob.slice(0, 65_536).arrayBuffer(), blob.size);
  expect(info).toEqual({ format: "WAV", sampleRate: 44_100, bits: 16, channels: 2, durationSec: 1 });
});

test("antetul FLAC", () => {
  const bytes = new Uint8Array(42);
  bytes.set([0x66, 0x4c, 0x61, 0x43, 0x00, 0x00, 0x00, 0x22]);
  const view = new DataView(bytes.buffer);
  view.setUint32(18, ((48_000 << 12) | (1 << 9) | (23 << 4)) >>> 0);
  view.setUint32(22, 480_000);
  expect(readAudioInfo(bytes.buffer, 42)).toEqual({ format: "FLAC", sampleRate: 48_000, bits: 24, channels: 2, durationSec: 10 });
});

test("alt fișier nu e audio", () => {
  expect(readAudioInfo(new TextEncoder().encode("ID3 nu e wav deloc, zău").buffer as ArrayBuffer, 24)).toBeNull();
});

test("vârfurile sunt normalizate", () => {
  const data = new Float32Array(1000).fill(0.1, 0, 500).fill(0.5, 500);
  const [quiet, loud] = peaks(data, 2);
  expect(loud).toBeCloseTo(1);
  expect(quiet).toBeCloseTo(0.2);
});
