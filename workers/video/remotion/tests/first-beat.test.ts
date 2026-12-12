import { describe, expect, it } from 'vitest';
import { firstBeatFrame, firstBeatSec } from '../src/lib/first-beat';

const SR = 44100;

/** Un acord încet de la 0 și lovituri de tobă la fiecare `period` secunde, de la `beatAt`. */
const synth = (beatAt: number, period = 60 / 72, seconds = 3): Float32Array => {
  const out = new Float32Array(SR * seconds);
  for (let i = 0; i < out.length; i++) {
    const t = i / SR;
    let v = 0.05 * Math.sin(2 * Math.PI * 220 * t);
    if (t >= beatAt) {
      const k = (t - beatAt) % period;
      v += 0.6 * Math.sin(2 * Math.PI * 52 * k) * Math.exp(-9 * k);
    }
    out[i] = v;
  }
  return out;
};

describe('primul beat', () => {
  it('găsește lovitura de la 0,4 s, nu începutul acordului', () => {
    expect(firstBeatSec(synth(0.4), SR)).toBeCloseTo(0.4, 1);
  });

  it('un beat chiar la început dă 0', () => {
    expect(firstBeatSec(synth(0), SR)).toBeLessThan(0.05);
  });

  it('liniștea dă 0', () => {
    expect(firstBeatSec(new Float32Array(SR * 2), SR)).toBe(0);
  });

  it('nu caută mai departe de maxSec', () => {
    expect(firstBeatSec(synth(1.6), SR, { maxSec: 1 })).toBeLessThan(1);
  });

  it('întoarce cadrul la 30 fps', () => {
    expect(firstBeatFrame(synth(0.4), SR, 30)).toBeGreaterThanOrEqual(11);
    expect(firstBeatFrame(synth(0.4), SR, 30)).toBeLessThanOrEqual(13);
  });
});
