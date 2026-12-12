/**
 * Estimare rapidă de tempo și tonalitate, în browser, ca să ai ceva de văzut înainte de încărcare.
 * Valorile oficiale le dă worker-ul audio, după POST /tracks.
 */

const HOP = 256;

/** Cât crește energia de la un cadru la altul: vârfurile sunt bătăile. */
function onsets(samples: Float32Array): Float32Array {
  const frames = Math.floor(samples.length / HOP);
  const out = new Float32Array(frames);
  let previous = 0;
  for (let f = 0; f < frames; f++) {
    let energy = 0;
    for (let i = f * HOP; i < (f + 1) * HOP; i++) energy += samples[i]! * samples[i]!;
    const level = Math.log1p(energy * 100);
    out[f] = Math.max(0, level - previous);
    previous = level;
  }
  const mean = out.reduce((a, b) => a + b, 0) / Math.max(1, frames);
  return out.map((v) => v - mean);
}

/** Autocorelația la o întârziere fracționară. */
function correlation(env: Float32Array, lag: number): number {
  const whole = Math.floor(lag);
  const part = lag - whole;
  let sum = 0;
  const n = env.length - whole - 1;
  for (let i = 0; i < n; i++) sum += env[i]! * (env[i + whole]! * (1 - part) + env[i + whole + 1]! * part);
  return n > 0 ? sum / n : 0;
}

/** Tempo-ul între 70 și 180 BPM, sau null dacă nu se aude un ritm clar. */
export function estimateBpm(samples: Float32Array, sampleRate: number): number | null {
  const env = onsets(samples);
  const fps = sampleRate / HOP;
  // Un tempo bun se repetă și la 2, 4 și 8 bătăi; cele lungi dau precizia.
  const score = (bpm: number) => {
    const beat = (60 * fps) / bpm;
    return [1, 2, 4, 8].reduce((sum, k) => sum + (beat * k < env.length / 2 ? correlation(env, beat * k) : 0), 0);
  };
  let best = 0;
  let bestScore = 0;
  for (let bpm = 70; bpm <= 180; bpm += 0.5) {
    // Ușoară preferință pentru zona de mijloc, ca să alegem 128 și nu 64 sau 192.
    const value = score(bpm) * Math.exp(-0.5 * (Math.log2(bpm / 120) / 0.9) ** 2);
    if (value > bestScore) {
      bestScore = value;
      best = bpm;
    }
  }
  return bestScore > 1e-4 ? Math.round(best) : null;
}

const NOTES = ["Do", "Do#", "Re", "Mi♭", "Mi", "Fa", "Fa#", "Sol", "La♭", "La", "Si♭", "Si"];
/** Profilurile Krumhansl–Kessler: cât de des apare fiecare treaptă în gama respectivă. */
const PROFILE = {
  major: [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88],
  minor: [6.33, 2.68, 3.52, 5.38, 2.6, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17],
};

/** Energia fiecărei note, cu filtre Goertzel, de la Mi-ul grav al basului până sus la voce. */
function chroma(samples: Float32Array, sampleRate: number): number[] {
  const out = new Array<number>(12).fill(0);
  // Ferestre de 0,37 s: destul cât să despartă semitonurile din bas.
  const size = Math.round(sampleRate * 0.37);
  for (let midi = 28; midi < 84; midi++) {
    const coeff = 2 * Math.cos((2 * Math.PI * 440 * 2 ** ((midi - 69) / 12)) / sampleRate);
    for (let from = 0; from + size <= samples.length; from += size * 2) {
      let a = 0;
      let b = 0;
      for (let i = 0; i < size; i++) {
        const window = 0.5 - 0.5 * Math.cos((2 * Math.PI * i) / size);
        const next = samples[from + i]! * window + coeff * a - b;
        b = a;
        a = next;
      }
      out[midi % 12]! += Math.sqrt(Math.max(0, a * a + b * b - coeff * a * b));
    }
  }
  return out;
}

function pearson(x: number[], y: number[]): number {
  const mean = (v: number[]) => v.reduce((a, b) => a + b, 0) / v.length;
  const mx = mean(x);
  const my = mean(y);
  let xy = 0;
  let xx = 0;
  let yy = 0;
  x.forEach((v, i) => {
    xy += (v - mx) * (y[i]! - my);
    xx += (v - mx) ** 2;
    yy += (y[i]! - my) ** 2;
  });
  return xx && yy ? xy / Math.sqrt(xx * yy) : 0;
}

/** Tonalitatea cu numele din contract („Fa minor”), sau null pentru un fragment fără note. */
export function estimateKey(samples: Float32Array, sampleRate: number): string | null {
  const energy = chroma(samples, sampleRate);
  let best = { score: 0.2, key: null as string | null };
  for (const mode of ["major", "minor"] as const) {
    for (let root = 0; root < 12; root++) {
      const score = pearson(energy.map((_, i) => energy[(i + root) % 12]!), PROFILE[mode]);
      if (score > best.score) best = { score, key: `${NOTES[root]} ${mode}` };
    }
  }
  return best.key;
}

export interface LocalAnalysis {
  durationSec: number;
  bpm: number | null;
  key: string | null;
  samples: Float32Array;
}

const RATE = 11_025;
const WINDOW_SEC = 45;

/** Decodează fișierul în browser. Ajung 45 de secunde din zona primului refren. */
export async function analyzeFile(file: File): Promise<LocalAnalysis> {
  const decoded = await new OfflineAudioContext(1, 1, RATE).decodeAudioData(await file.arrayBuffer());
  const samples = decoded.getChannelData(0);
  const from = Math.min(Math.floor(samples.length * 0.22), Math.max(0, samples.length - WINDOW_SEC * RATE));
  const part = samples.subarray(from, from + WINDOW_SEC * RATE);
  return { durationSec: decoded.duration, bpm: estimateBpm(part, RATE), key: estimateKey(part, RATE), samples };
}
