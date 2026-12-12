// Alege cel mai mare corp de literă la care textul încape în cutie,
// pe cel mult `maxLines` rânduri. Măsurarea vine din afară, ca funcția să poată fi testată fără browser.

export type Measure = (text: string, fontSize: number) => number;

export type FitOptions = {
  maxWidth: number;
  maxHeight: number;
  maxLines: number;
  lineHeight: number;
  sizes: readonly number[]; // de la mare la mic
};

export type FitResult = { fontSize: number; lines: string[] };

/** Împarte textul pe rânduri, cuvânt cu cuvânt, la un corp de literă dat. */
export const wrap = (text: string, fontSize: number, maxWidth: number, measure: Measure): string[] => {
  const words = text.trim().split(/\s+/).filter(Boolean);
  const lines: string[] = [];
  let line = '';
  for (const word of words) {
    const candidate = line ? `${line} ${word}` : word;
    if (!line || measure(candidate, fontSize) <= maxWidth) {
      line = candidate;
    } else {
      lines.push(line);
      line = word;
    }
  }
  if (line) lines.push(line);
  return lines;
};

export const fitText = (text: string, measure: Measure, o: FitOptions): FitResult => {
  for (const fontSize of o.sizes) {
    const lines = wrap(text, fontSize, o.maxWidth, measure);
    const widest = Math.max(0, ...lines.map((l) => measure(l, fontSize)));
    const height = lines.length * fontSize * o.lineHeight;
    if (lines.length <= o.maxLines && widest <= o.maxWidth && height <= o.maxHeight) {
      return { fontSize, lines };
    }
  }
  const fontSize = o.sizes[o.sizes.length - 1];
  return { fontSize, lines: wrap(text, fontSize, o.maxWidth, measure) };
};
