import { formatCompact, plural } from "./format";
import { confirmedVariants, demandOf, isConfirmed, summaryOf, uniqueVideos, type RadarSummary } from "./radar";
import type { RadarVideo, Track, TrackListItem, Variant, VariantType } from "./types";
import { GENERATED_TYPES, stageOf } from "./variants";

/** Cifrele de pe Acasă și din capul catalogului. */
export interface Overview {
  official: number;
  approved: number;
  pending: number;
  clips: number;
  /** Variante neoficiale confirmate după sunet, la care n-ai hotărât încă. Gol cât se încarcă radarul. */
  confirmed: number | undefined;
  /** Vizualizările acelorași videouri. */
  lostViews: number | undefined;
  /** Reîncărcări ale originalului confirmate după sunet și nerevendicate, numărate separat de variante. */
  reuploads: number | undefined;
  /** Vizualizările acelorași reîncărcări. */
  reuploadViews: number | undefined;
  /** Videouri găsite, dar neascultate încă: candidați, nu intră în cifre. */
  unheard: number | undefined;
}

/** Variantele confirmate după sunet pentru care n-ai hotărât încă nimic: nici revendicate, nici parteneri, nici cerute spre ștergere. */
export const openVariants = (videos: RadarVideo[]): RadarVideo[] => confirmedVariants(videos).filter((v) => v.status === "new");

/** Reîncărcările originalului confirmate după sunet și nerevendicate, separat de variante. */
export const openReuploads = (videos: RadarVideo[]): RadarVideo[] =>
  videos.filter((v) => v.status === "new" && v.variant_type === "original" && isConfirmed(v));

/** Totalul pe tot catalogul din Radar, fără să numere de două ori un video găsit la mai multe piese. */
export const catalogSummary = (videos: RadarVideo[]): RadarSummary => summaryOf(uniqueVideos(videos));

export function overviewOf(tracks: TrackListItem[], found: RadarVideo[] | undefined): Overview {
  const radar = found && uniqueVideos(found); // ca în Radar, la „Toate piesele”
  const variants = tracks.flatMap((t) => t.variants).filter((v) => v.type !== "original");
  const open = radar && openVariants(radar);
  const copies = radar && openReuploads(radar);
  return {
    official: variants.length,
    approved: variants.filter((v) => stageOf(v) === "approved").length,
    pending: variants.filter((v) => stageOf(v) === "pending").length,
    clips: tracks.reduce((sum, t) => sum + t.clips_count, 0),
    confirmed: open?.length,
    lostViews: open?.reduce((sum, v) => sum + v.views, 0),
    reuploads: copies?.length,
    reuploadViews: copies?.reduce((sum, v) => sum + v.views, 0),
    unheard: radar && summaryOf(radar).unheard,
  };
}

/** Ce se cere dintr-o piesă. `summary` desparte confirmatele de candidați, `demand` are doar confirmate. */
export interface TrackDemand {
  track: Track;
  official: TrackListItem["variants"];
  videos: RadarVideo[];
  summary: RadarSummary;
  demand: ReturnType<typeof demandOf>;
}

/** Piesele la care radarul a găsit ceva, cele mai cerute întâi. Cele fără nimic confirmat rămân la urmă. */
export function demandByTrack(tracks: TrackListItem[], radar: RadarVideo[]): TrackDemand[] {
  return tracks
    .map(({ track, variants }) => {
      const videos = radar.filter((v) => v.track_id === track.id && v.status !== "ignored");
      return { track, official: variants, videos, summary: summaryOf(videos), demand: demandOf(videos) };
    })
    .filter((t) => t.videos.length > 0)
    .sort((a, b) => b.summary.variants.views - a.summary.variants.views || b.videos.length - a.videos.length);
}

/** Ce se cere, se poate genera și nu există încă la piesă, în ordinea cererii. */
export function missingTypes({ demand, official }: Pick<TrackDemand, "demand" | "official">): VariantType[] {
  const existing = new Set(official.map((v) => v.type));
  return demand.map((d) => d.type).filter((t) => (GENERATED_TYPES as readonly VariantType[]).includes(t) && !existing.has(t));
}

/** 2140882 → „2,1 mil. de vizualizări”, 366 → „366 de vizualizări”, 12 → „12 vizualizări”. */
export function compactPlural(n: number, one: string, many: string): string {
  return n >= 1000 ? `${formatCompact(n)} de ${many}` : plural(n, one, many);
}

/** Cuvântul de lângă o cifră scrisă separat, mare: „de vizualizări”, „vizualizări” sau „vizualizare”. */
export const viewsWord = (n: number): string => compactPlural(n, "vizualizare", "vizualizări").slice(formatCompact(n).length + 1);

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
