// „Versuri pe ecran”: când apare fiecare cuvânt al hook-ului.
// Câte un cuvânt pe beat; dacă așa nu încap toate în prima parte a clipului, pasul se înjumătățește.

export type WordTimesOptions = {
  /** Cât din clip pot ocupa cuvintele (restul rămâne pentru citit). */
  maxShare?: number;
  /** Pasul folosit când nu avem beat-uri, în secunde. */
  fallbackStepSec?: number;
};

/** Secunda la care apare fiecare cuvânt, crescătoare. */
export const wordTimes = (
  wordCount: number,
  beats: readonly number[],
  durationSec: number,
  { maxShare = 0.6, fallbackStepSec = 0.5 }: WordTimesOptions = {},
): number[] => {
  if (wordCount <= 0) return [];
  const usable = beats.filter((b) => b >= 0 && b < durationSec).sort((a, b) => a - b);
  const start = usable[0] ?? 0;
  const beatStep = usable.length >= 2 ? (usable[usable.length - 1] - usable[0]) / (usable.length - 1) : fallbackStepSec;

  // Cel mai lung pas (un beat, o jumătate, un sfert…) cu care toate cuvintele încap în prima parte a clipului.
  const budget = Math.max(0.5, durationSec * maxShare - start);
  let step = beatStep;
  while (wordCount > 1 && step * (wordCount - 1) > budget && step > 0.12) step /= 2;

  return Array.from({ length: wordCount }, (_, i) => Math.min(durationSec, start + i * step));
};

/** Indicele cuvântului curent la un moment dat; -1 înainte de primul. */
export const currentWord = (times: readonly number[], sec: number): number => {
  let index = -1;
  for (let i = 0; i < times.length; i++) if (sec >= times[i] - 1e-6) index = i;
  return index;
};
