"use client";

import { useEffect, useState } from "react";

/** „Reducere mișcare” din sistem. Animațiile desenate din cod o verifică aici; cele din CSS, în bento.css. */
export function useReducedMotion(): boolean {
  const [reduced, setReduced] = useState(false);
  useEffect(() => {
    const query = matchMedia("(prefers-reduced-motion: reduce)");
    const read = () => setReduced(query.matches);
    read();
    query.addEventListener("change", read);
    return () => query.removeEventListener("change", read);
  }, []);
  return reduced;
}

export type Rgb = [number, number, number];

/** „#CCFF00” → [204, 255, 0]. Altceva (culoare lipsă) devine gri. */
export function parseHex(value: string): Rgb {
  const hex = /^#([0-9a-f]{6})$/i.exec(value.trim())?.[1];
  if (!hex) return [128, 128, 128];
  return [0, 2, 4].map((i) => parseInt(hex.slice(i, i + 2), 16)) as Rgb;
}

/** Culoarea de la poziția `at` (0–1) dintr-o paletă cu trepte egale. */
export function paletteAt(palette: Rgb[], at: number): Rgb {
  const x = Math.max(0, Math.min(1, at)) * (palette.length - 1);
  const from = palette[Math.floor(x)]!;
  const to = palette[Math.ceil(x)]!;
  const part = x - Math.floor(x);
  return from.map((v, i) => v + (to[i]! - v) * part) as Rgb;
}

/** Câte măsurători de volum ținem pe secundă. */
export const LEVELS_PER_SEC = 30;

/** Cât de tare sună piesa în fiecare moment, 0–1 față de cel mai tare loc. Din ea se mișcă sculptura. */
export function loudness(samples: Float32Array, sampleRate: number): Float32Array {
  const hop = Math.max(1, Math.round(sampleRate / LEVELS_PER_SEC));
  const out = new Float32Array(Math.ceil(samples.length / hop));
  let top = 0;
  for (let f = 0; f < out.length; f++) {
    const end = Math.min(samples.length, (f + 1) * hop);
    let sum = 0;
    for (let i = f * hop; i < end; i++) sum += samples[i]! ** 2;
    out[f] = Math.sqrt(sum / Math.max(1, end - f * hop));
    top = Math.max(top, out[f]!);
  }
  return top > 0 ? out.map((v) => v / top) : out;
}

/** Puls pe bătaie, pentru ascultările scurte care nu au unda decodată în browser. */
export function beatLevel(seconds: number, bpm: number): number {
  const phase = ((seconds * bpm) / 60) % 1;
  return 0.35 + 0.6 * Math.exp(-phase * 4.5);
}
