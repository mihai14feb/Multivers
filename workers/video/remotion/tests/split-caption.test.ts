import { describe, expect, it } from 'vitest';
import { splitCaption } from '../src/lib/split-caption';

describe('caption pe două niveluri', () => {
  it('împarte la punctul din mijloc', () => {
    expect(splitCaption('varianta slowed e aici · link în bio')).toEqual({
      primary: 'varianta slowed e aici',
      secondary: 'link în bio',
    });
  });
  it('fără punct, totul e mesajul principal', () => {
    expect(splitCaption('sped up, cum ați cerut')).toEqual({ primary: 'sped up, cum ați cerut', secondary: '' });
  });
});
