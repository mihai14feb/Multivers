import { proofOf } from "./radar";

/** Procentul întreg de arătat. Rotunjirea nu trece un prag: 39,7 rămâne 39 %, altfel ar părea confirmat. */
export function shownPct(pct: number): number {
  const proof = (audio_pct: number) => proofOf({ audio_pct, audio_judge: null });
  const rounded = Math.round(pct);
  return proof(rounded) === proof(pct) ? rounded : Math.floor(pct);
}

/** Cine a judecat sunetul. Gol pentru o valoare pe care n-o cunoaștem. */
export function judgeWords(judge: string | null | undefined): string | null {
  return judge === "fingerprint" ? "amprenta audio" : judge === "listener" ? "al doilea ascultător" : null;
}

/** Vârfurile undei, câte unul pe bară, între 0 și 1. Se calculează doar din sunetul decodat. */
export function peaksOf(samples: Float32Array, bars: number): number[] {
  const peaks = Array.from({ length: bars }, (_, i) => {
    const end = Math.floor(((i + 1) * samples.length) / bars);
    let top = 0;
    for (let s = Math.floor((i * samples.length) / bars); s < end; s++) top = Math.max(top, Math.abs(samples[s]!));
    return top;
  });
  const loudest = Math.max(...peaks);
  return loudest === 0 ? peaks : peaks.map((p) => p / loudest);
}
