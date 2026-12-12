import { counted } from "./radar";
import type { RadarVideo, TrackListItem, Variant } from "./types";
import { stageOf } from "./variants";

/** Cifrele de pe Acasă și din capul catalogului. */
export interface Overview {
  official: number;
  approved: number;
  pending: number;
  clips: number;
  /** Videouri neoficiale găsite de radar și nerevendicate. */
  unofficial: number;
  /** Vizualizările acelorași videouri. `content_id_claimed` din Mina de aur e pe toată piesa: un singur video revendicat ar duce cifra la 0. */
  lostViews: number | undefined;
}

export function overviewOf(tracks: TrackListItem[], radar: RadarVideo[] | undefined): Overview {
  const variants = tracks.flatMap((t) => t.variants).filter((v) => v.type !== "original");
  return {
    official: variants.length,
    approved: variants.filter((v) => stageOf(v) === "approved").length,
    pending: variants.filter((v) => stageOf(v) === "pending").length,
    clips: tracks.reduce((sum, t) => sum + t.clips_count, 0),
    unofficial: tracks.reduce((sum, t) => sum + t.unofficial_count, 0),
    // doar variantele confirmate după sunet; reîncărcările originalului și candidații neascultați rămân în Radar
    lostViews: radar && counted(radar).filter((v) => v.status === "new").reduce((sum, v) => sum + v.views, 0),
  };
}

/** Piesa din cardul erou: ultima modificată dintre cele care au ceva de ascultat. */
export function latestPlayable(tracks: TrackListItem[]): TrackListItem | undefined {
  return tracks
    .filter((t) => t.variants.some((v) => v.type !== "original" && v.status === "ready"))
    .sort((a, b) => b.track.updated_at.localeCompare(a.track.updated_at))[0];
}

/** Varianta din cardul erou: întâi cea care așteaptă artistul, apoi cea mai nouă. */
export function variantToHear(variants: Variant[]): Variant | undefined {
  const ready = variants.filter((v) => v.type !== "original" && v.status === "ready");
  return [...ready].sort((a, b) => Number(b.approval === "pending") - Number(a.approval === "pending") || b.created_at.localeCompare(a.created_at))[0];
}

/** Treapta de culoare, 0–4, față de cea mai mare valoare din hartă. Orice cerere, cât de mică, are cel puțin treapta 1. */
export function heatStep(value: number, top: number): number {
  return value <= 0 || top <= 0 ? 0 : Math.max(1, Math.min(4, Math.ceil((value / top) * 4)));
}

/** Câteva zile la rând, începând cu `from`, ca „2026-12-12”. */
export function daysFrom(from: Date, count: number): { iso: string; day: number; weekday: string }[] {
  const names = ["Dum", "Lun", "Mar", "Mie", "Joi", "Vin", "Sâm"];
  return Array.from({ length: count }, (_, i) => {
    const d = new Date(from.getFullYear(), from.getMonth(), from.getDate() + i);
    const two = (n: number) => String(n).padStart(2, "0");
    return { iso: `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())}`, day: d.getDate(), weekday: names[d.getDay()]! };
  });
}
