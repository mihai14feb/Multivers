import { describe, expect, it } from 'vitest';
import { currentWord, wordTimes } from '../src/lib/word-times';

const beats = Array.from({ length: 18 }, (_, i) => 0.4 + i * (60 / 72)); // 72 BPM, de la 0,4 s

describe('versuri pe ecran: timpii cuvintelor', () => {
  it('câte un cuvânt pe beat, de la primul beat', () => {
    const t = wordTimes(4, beats, 15);
    expect(t[0]).toBeCloseTo(0.4);
    expect(t[1] - t[0]).toBeCloseTo(60 / 72);
    expect(t).toHaveLength(4);
  });

  it('multe cuvinte: pasul se înjumătățește ca să încapă în prima parte a clipului', () => {
    const t = wordTimes(13, beats, 15);
    expect(t[12]).toBeLessThanOrEqual(15 * 0.6 + 0.01);
    expect(t[1] - t[0]).toBeCloseTo(60 / 72 / 2);
  });

  it('fără beat-uri, pornește de la 0 cu pasul de rezervă', () => {
    expect(wordTimes(3, [], 15)).toEqual([0, 0.5, 1]);
  });

  it('timpii sunt crescători și nu ies din clip', () => {
    const t = wordTimes(12, beats, 6);
    for (let i = 1; i < t.length; i++) expect(t[i]).toBeGreaterThanOrEqual(t[i - 1]);
    expect(Math.max(...t)).toBeLessThanOrEqual(6);
  });

  it('cuvântul curent', () => {
    const t = [0.4, 1.2, 2.0];
    expect(currentWord(t, 0.1)).toBe(-1);
    expect(currentWord(t, 0.4)).toBe(0);
    expect(currentWord(t, 1.9)).toBe(1);
    expect(currentWord(t, 9)).toBe(2);
  });
});
