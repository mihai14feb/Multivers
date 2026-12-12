/** Compatibilitatea a două piese, pe datele de test. API-ul real o calculează în `services/music.py`. */
import type { MashupFit, Track } from "./types";

export const PITCH: Record<string, number> = {
  Do: 0, "Do#": 1, "Re♭": 1, Re: 2, "Re#": 3, "Mi♭": 3, Mi: 4, Fa: 5, "Fa#": 6, "Sol♭": 6,
  Sol: 7, "Sol#": 8, "La♭": 8, La: 9, "La#": 10, "Si♭": 10, Si: 11,
};

/** Ora de pe roata Camelot: 4A = Fa minor, 4B = La♭ major. */
export function toCamelot(key: string | null): { hour: number; minor: boolean } | null {
  const [note = "", mode] = (key ?? "").split(" ");
  const pitch = PITCH[note];
  if (pitch === undefined || (mode !== "minor" && mode !== "major")) return null;
  const minor = mode === "minor";
  // Minorul împarte ora cu majorul lui relativ, aflat cu 3 semitonuri mai sus.
  const major = minor ? (pitch + 3) % 12 : pitch;
  return { hour: ((major * 7 + 7) % 12) + 1, minor };
}

export function keyPenalty(a: string | null, b: string | null): number {
  const ca = toCamelot(a);
  const cb = toCamelot(b);
  if (!ca || !cb) return 25;
  const gap = Math.abs(ca.hour - cb.hour);
  const distance = Math.min(gap, 12 - gap);
  if (distance === 0) return 0;
  return distance === 1 && ca.minor === cb.minor ? 16 : 25;
}

/** Ca în API: o piesă încă neanalizată contează ca 120 BPM, cu tonalitate necunoscută. */
export function mashupFit(a: Track, b: Track): MashupFit {
  const bpmA = a.bpm || 120;
  const bpmB = b.bpm || 120;
  const change = ((bpmA - bpmB) / bpmB) * 100;
  const shift = Math.abs(change);
  const tempoPenalty = Math.min(34, shift * 2 + Math.max(0, shift - 4) * 2.5);
  const penalty = keyPenalty(a.key, b.key);
  return {
    track_a_id: a.id, track_b_id: b.id, score_pct: Math.max(0, Math.round(100 - tempoPenalty - penalty)), target_bpm: bpmA,
    b_tempo_change_pct: Math.round(change * 10) / 10, key_a: a.key ?? "necunoscută", key_b: b.key ?? "necunoscută", keys_compatible: penalty < 25,
  };
}

/** Durata în secunde a unui număr de măsuri în 4/4. */
export function barsToSeconds(bars: number, bpm: number): number {
  return (bars * 4 * 60) / bpm;
}
