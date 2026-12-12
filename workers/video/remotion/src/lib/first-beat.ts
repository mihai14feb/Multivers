// Găsește primul beat din audio: primul salt mare de energie din primele `maxSec` secunde.
// Worker-ul de clipuri pornește secvența pe un beat, deci de obicei rezultatul e aproape de 0;
// funcția prinde și cazul în care prima lovitură vine puțin mai târziu.

export type FirstBeatOptions = {
  /** Cât de departe căutăm. Hook-ul nu trebuie să apară mai târziu de atât. */
  maxSec?: number;
  /** Lungimea unei ferestre de energie, în milisecunde. */
  windowMs?: number;
  /** Cât din saltul maxim trebuie să atingă o fereastră ca să fie beat. */
  threshold?: number;
};

export const firstBeatSec = (
  samples: Float32Array,
  sampleRate: number,
  { maxSec = 1, windowMs = 20, threshold = 0.5 }: FirstBeatOptions = {},
): number => {
  const win = Math.max(1, Math.round((sampleRate * windowMs) / 1000));
  const end = Math.min(samples.length, Math.round(sampleRate * maxSec));
  const count = Math.floor(end / win);
  if (count < 2) return 0;

  const rms = new Float64Array(count);
  for (let w = 0; w < count; w++) {
    let sum = 0;
    for (let i = w * win; i < (w + 1) * win; i++) sum += samples[i] * samples[i];
    rms[w] = Math.sqrt(sum / win);
  }

  // Saltul de energie față de fereastra de dinainte (onset strength).
  // Prima fereastră se compară cu liniștea, ca un beat chiar la început să conteze.
  const flux = new Float64Array(count);
  flux[0] = rms[0];
  for (let w = 1; w < count; w++) flux[w] = Math.max(0, rms[w] - rms[w - 1]);

  const peak = Math.max(...flux);
  if (peak < 1e-4) return 0; // liniște

  for (let w = 0; w < count; w++) {
    if (flux[w] >= peak * threshold) return (w * win) / sampleRate;
  }
  return 0;
};

/** Același rezultat, ca număr de cadru. */
export const firstBeatFrame = (
  samples: Float32Array,
  sampleRate: number,
  fps: number,
  options?: FirstBeatOptions,
): number => Math.floor(firstBeatSec(samples, sampleRate, options) * fps);
