import { describe, expect, it } from 'vitest';
import {
  BLOCKED,
  CAPTION_ZONE,
  CREDIT_ZONE,
  HEIGHT,
  HOOK_ZONE,
  REACTION_HOOK,
  REACTION_VIDEO,
  WIDTH,
  intersects,
  isSafe,
} from '../src/safe-zones';

describe('zonele sigure', () => {
  it('au valorile din andrei.md', () => {
    expect(BLOCKED.top.height).toBe(Math.round(0.09 * HEIGHT));
    expect(BLOCKED.bottom.y).toBe(Math.round(0.76 * HEIGHT));
    expect(BLOCKED.buttons).toEqual({ x: 918, y: 768, width: 162, height: 653 });
  });

  it('zona hook-ului și zona caption-ului nu ating nimic interzis', () => {
    expect(isSafe(HOOK_ZONE)).toBe(true);
    expect(isSafe(CAPTION_ZONE)).toBe(true);
  });

  it('rândul cu autorul filmării e sigur și nu calcă peste caption', () => {
    expect(isSafe(CREDIT_ZONE)).toBe(true);
    expect(intersects(CREDIT_ZONE, CAPTION_ZONE)).toBe(false);
  });

  it('zonele șablonului „Reacție” sunt sigure și nu se calcă între ele', () => {
    expect(isSafe(REACTION_VIDEO)).toBe(true);
    expect(isSafe(REACTION_HOOK)).toBe(true);
    expect(intersects(REACTION_VIDEO, REACTION_HOOK)).toBe(false);
  });

  it('prinde un dreptunghi care intră în coloana de butoane', () => {
    expect(isSafe({ x: 800, y: 900, width: 200, height: 100 })).toBe(false);
    expect(isSafe({ x: 0, y: 0, width: WIDTH, height: 10 })).toBe(false);
  });
});
