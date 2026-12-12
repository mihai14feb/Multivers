import { describe, expect, it } from 'vitest';
import { fitText, wrap, type Measure } from '../src/lib/fit-text';
import { HOOK_ZONE } from '../src/safe-zones';
import { theme } from '../src/theme';

// Măsurătoare aproximativă: o literă grasă are cam 0,6 din corp, plus spațiul casetei.
const measure: Measure = (text, size) => text.length * 0.6 * size + 2 * theme.hook.padX * size;

const opts = {
  maxWidth: HOOK_ZONE.width,
  maxHeight: HOOK_ZONE.height,
  maxLines: theme.hook.maxLines,
  lineHeight: theme.hook.lineHeight,
  sizes: theme.hook.sizes,
};

describe('potrivirea hook-ului', () => {
  it('un hook scurt primește corpul cel mai mare', () => {
    expect(fitText('ascultă asta', measure, opts).fontSize).toBe(theme.hook.sizes[0]);
  });

  it('60 de caractere încap în zona sigură, pe cel mult 4 rânduri', () => {
    const text = 'când pui piesa pe repeat la 3 noaptea și nu poți dormi deloc';
    expect(text.length).toBeLessThanOrEqual(60);
    const fit = fitText(text, measure, opts);
    expect(fit.lines.length).toBeLessThanOrEqual(4);
    for (const line of fit.lines) expect(measure(line, fit.fontSize)).toBeLessThanOrEqual(HOOK_ZONE.width);
    expect(fit.lines.length * fit.fontSize * theme.hook.lineHeight).toBeLessThanOrEqual(HOOK_ZONE.height);
  });

  it('un text mai lung scade corpul literei', () => {
    const short = fitText('pe repeat', measure, opts).fontSize;
    const long = fitText('când pui piesa pe repeat la 3 noaptea', measure, opts).fontSize;
    expect(long).toBeLessThan(short);
  });

  it('nu pierde și nu inventează cuvinte', () => {
    const text = 'varianta slowed  e aici';
    expect(wrap(text, 100, 400, measure).join(' ')).toBe('varianta slowed e aici');
  });
});
