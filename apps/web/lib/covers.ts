/** Contractul nu are copertă pentru piese, deci o alegem din id: aceeași piesă, aceeași copertă, peste tot. */
const ART = ["a2", "buc", "vara", "lips", "tura", "neon"] as const;
export type CoverArt = (typeof ART)[number];

const KNOWN: Record<string, CoverArt> = {
  trk_noapte: "a2", trk_bucuresti: "buc", trk_vara: "vara", trk_lipscani: "lips", trk_tura: "tura", trk_neon: "neon",
};

export function hash(text: string): number {
  let h = 2166136261;
  for (let i = 0; i < text.length; i++) h = Math.imul(h ^ text.charCodeAt(i), 16777619) >>> 0;
  return h;
}

export function coverFor(trackId: string): CoverArt {
  return KNOWN[trackId] ?? ART[hash(trackId) % ART.length]!;
}
