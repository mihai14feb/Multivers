/** ISRC scris oricum („roa122600417”, „RO A12 26 00417”) → „RO-A12-26-00417”. Gol sau greșit → null. */
export function normalizeIsrc(text: string): string | null {
  const m = /^([A-Z]{2})([A-Z0-9]{3})(\d{2})(\d{5})$/.exec(text.toUpperCase().replace(/[\s-]/g, ""));
  return m ? m.slice(1).join("-") : null;
}

/** „noapte-pe-a2_master.wav” → „Noapte pe a2”. Doar o propunere; titlul se poate schimba. */
export function titleFromFile(name: string): string {
  const base = name
    .replace(/\.[^.]+$/, "")
    .replace(/[_-]+/g, " ")
    .replace(/\b(final|master(ed)?|mix|v\d+|\d{2}bit|wav|flac)\b/gi, "")
    .replace(/\s+/g, " ")
    .trim();
  return base.charAt(0).toLocaleUpperCase("ro-RO") + base.slice(1);
}
