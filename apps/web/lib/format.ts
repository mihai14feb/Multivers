const MINUS = "−";
const NBSP = " ";

export function formatTime(totalSec: number): string {
  const s = Math.max(0, Math.floor(totalSec));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

/** 18 → „+18 %”, −18 → „−18 %” (minus tipografic, spațiu neseparabil). */
export function formatSigned(value: number, unit: string): string {
  const sign = value > 0 ? "+" : value < 0 ? MINUS : "";
  return `${sign}${Math.abs(value)}${NBSP}${unit}`;
}

export function formatLufs(value: number): string {
  return formatSigned(value, "LUFS").replace("+", "");
}

export function formatPercent(value: number): string {
  return `${Math.round(value)}${NBSP}%`;
}

const integer = new Intl.NumberFormat("ro-RO");

export function formatNumber(value: number): string {
  // ro-RO nu grupează numerele de 4 cifre; în tabele le vrem aliniate cu restul.
  return integer.format(value).replace(/^(\d)(\d{3})$/, "$1.$2");
}

export function formatCompact(value: number): string {
  if (value >= 1_000_000) return `${(value / 1_000_000).toFixed(1).replace(".", ",").replace(",0", "")}${NBSP}mil.`;
  if (value >= 1_000) return `${Math.round(value / 1_000)}${NBSP}mii`;
  return String(value);
}

/** Pluralul românesc: 1 clip, 2 clipuri, 20 de clipuri, 101 clipuri, 120 de clipuri. */
export function plural(n: number, one: string, many: string): string {
  if (n === 1) return `1 ${one}`;
  const rest = Math.abs(n) % 100;
  const needsDe = n !== 0 && (rest === 0 || rest >= 20);
  return `${formatNumber(n)} ${needsDe ? "de " : ""}${many}`;
}

const MONTHS = ["ian.", "feb.", "mar.", "apr.", "mai", "iun.", "iul.", "aug.", "sept.", "oct.", "nov.", "dec."];

/** „azi, 14:20”, „ieri”, „3 dec.”, „3 dec. 2025” */
export function formatDay(iso: string, now: Date = new Date()): string {
  const d = new Date(iso);
  const dayStart = (x: Date) => new Date(x.getFullYear(), x.getMonth(), x.getDate()).getTime();
  const days = Math.round((dayStart(now) - dayStart(d)) / 86_400_000);
  if (days === 0) return `azi, ${d.getHours()}:${String(d.getMinutes()).padStart(2, "0")}`;
  if (days === 1) return "ieri";
  if (days === -1) return "mâine";
  const base = `${d.getDate()} ${MONTHS[d.getMonth()]}`;
  return d.getFullYear() === now.getFullYear() ? base : `${base} ${d.getFullYear()}`;
}

/** „acum 12 minute”, „chiar acum”, „acum 3 ore”, „acum 2 zile” */
export function formatAgo(iso: string, now: Date = new Date()): string {
  const min = Math.floor((now.getTime() - new Date(iso).getTime()) / 60_000);
  if (min < 1) return "chiar acum";
  if (min < 60) return `acum ${min === 1 ? "un minut" : plural(min, "minut", "minute")}`;
  const h = Math.floor(min / 60);
  if (h < 24) return `acum ${h === 1 ? "o oră" : plural(h, "oră", "ore")}`;
  const z = Math.floor(h / 24);
  return `acum ${z === 1 ? "o zi" : plural(z, "zi", "zile")}`;
}

/** 2026-02-14 → 14.02.2026 */
export function formatDate(isoDate: string): string {
  const [y, m, d] = isoDate.slice(0, 10).split("-");
  return `${d}.${m}.${y}`;
}

export function formatBytes(bytes: number): string {
  return `${(bytes / 1_000_000).toFixed(1).replace(".", ",")}${NBSP}MB`;
}

/** Inițialele de pe copertă: „Vară fără tine” → „VFT”. */
export function initials(title: string): string {
  return title
    .split(/\s+/)
    .filter(Boolean)
    .map((w) => w[0]!.toLocaleUpperCase("ro-RO"))
    .slice(0, 3)
    .join("");
}

/** Căutare fără diacritice: „vara” găsește „Vară”. */
export function fold(text: string): string {
  return text.normalize("NFD").replace(/[̀-ͯ]/g, "").toLocaleLowerCase("ro-RO");
}

/** „Artist Demo” → „@artistdemo” */
export function handleOf(artist: string): string {
  return `@${fold(artist).replace(/[^a-z0-9]/g, "")}`;
}
