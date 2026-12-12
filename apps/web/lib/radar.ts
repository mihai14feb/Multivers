import { fold } from "./format";
import type { RadarVideo, VariantType } from "./types";

/** De la cât în sus spunem „confirmat după sunet” (pragul din contract, la `audio_pct`). */
export const CONFIRMED_PCT = 40;
/** Alias păstrat pentru codul din `main` (același prag ca în `workers/radar`). */
export const AUDIO_CONFIRMED_PCT = CONFIRMED_PCT;
/** Sub atât, sunetul nu mai seamănă deloc cu originalul. */
const WEAK_PCT = 10;

/** Dovada unui video: confirmat după sunet, seamănă puțin, altă înregistrare sau încă neascultat. */
export type Proof = "confirmed" | "weak" | "different" | "unheard";

/** Confirmat după sunet: de amprenta audio (≥ 40 %) sau de al doilea ascultător. */
export const isConfirmed = (video: Pick<RadarVideo, "audio_pct" | "audio_judge">): boolean =>
  video.audio_judge === "listener" || (video.audio_pct != null && video.audio_pct >= CONFIRMED_PCT);

/** Găsit, dar neascultat încă: candidat, nu intră în cifre. */
export const isCandidate = (video: Pick<RadarVideo, "audio_pct" | "audio_judge">): boolean =>
  video.audio_pct == null && video.audio_judge == null;

export function proofOf(video: Pick<RadarVideo, "audio_pct" | "audio_judge">): Proof {
  if (isConfirmed(video)) return "confirmed";
  const pct = video.audio_pct ?? null; // datele mai vechi nu au câmpul deloc
  if (pct === null) return "unheard";
  return pct >= WEAK_PCT ? "weak" : "different";
}

export const PROOF_LABEL: Record<Proof, string> = {
  confirmed: "Confirmat după sunet",
  weak: "Seamănă puțin",
  different: "Nu seamănă la sunet",
  unheard: "Candidat, neascultat încă",
};

/** 1.25 → „cu 25 % mai repede”. Gol când viteza nu e măsurată. */
export function speedWords(speed: number | null | undefined): string | null {
  if (!speed) return null;
  const pct = Math.round((speed - 1) * 100);
  if (pct === 0) return "la viteza originalului";
  return `cu ${Math.abs(pct)} % mai ${pct > 0 ? "repede" : "încet"}`;
}

/** 1.26 → „cu 4 semitonuri mai sus”. Gol când înălțimea nu e măsurată. */
export function pitchWords(pitch: number | null | undefined): string | null {
  if (!pitch) return null;
  const st = Math.round(12 * Math.log2(pitch));
  if (st === 0) return "pe tonul originalului";
  return `cu ${Math.abs(st) === 1 ? "un semiton" : `${Math.abs(st)} semitonuri`} mai ${st > 0 ? "sus" : "jos"}`;
}

/** Rândul de dovadă din listă: „Confirmat după sunet · cu 25 % mai repede”. Viteza se spune doar la cele confirmate. */
export function proofText(video: RadarVideo): string {
  const proof = proofOf(video);
  const speed = proof === "confirmed" ? speedWords(video.audio_speed) : null;
  return speed ? `${PROOF_LABEL[proof]} · ${speed}` : PROOF_LABEL[proof];
}

export interface Tally {
  videos: number;
  views: number;
  channels: number;
}

export const tally = (videos: RadarVideo[]): Tally => ({
  videos: videos.length,
  views: videos.reduce((sum, v) => sum + v.views, 0),
  channels: new Set(videos.map((v) => v.channel)).size,
});

/**
 * Videourile care intră în cifrele arătate: variante (nu reîncărcări ale originalului) confirmate după sunet.
 * La o piesă din care radarul n-a ascultat încă nimic (calculator fără amprentă audio), intră toate variantele.
 */
export function counted(videos: RadarVideo[]): RadarVideo[] {
  const heard = new Set(videos.filter((v) => !isCandidate(v)).map((v) => v.track_id));
  return videos.filter((v) => v.variant_type !== "original" && (heard.has(v.track_id) ? isConfirmed(v) : true));
}

/** Variantele neoficiale dovedite: confirmate după sunet, fără reîncărcările originalului și fără cele ignorate. Doar ele intră în cifre. */
export const confirmedVariants = (videos: RadarVideo[]): RadarVideo[] =>
  videos.filter((v) => v.status !== "ignored" && v.variant_type !== "original" && isConfirmed(v));

export interface RadarSummary {
  /** Variante neoficiale confirmate după sunet. */
  variants: Tally;
  /** Reîncărcări ale originalului, confirmate după sunet. Nu sunt variante cerute de fani, deci stau separat. */
  reuploads: Tally;
  /** Tot ce nu e confirmat: neascultate și cele la care sunetul nu ajunge la prag. */
  candidates: Tally;
  /** Dintre candidați, câți n-au fost ascultați încă. */
  unheard: number;
}

export function summaryOf(videos: RadarVideo[]): RadarSummary {
  const kept = videos.filter((v) => v.status !== "ignored");
  return {
    variants: tally(confirmedVariants(kept)),
    reuploads: tally(kept.filter((v) => v.variant_type === "original" && isConfirmed(v))),
    candidates: tally(kept.filter((v) => !isConfirmed(v))),
    unheard: kept.filter((v) => proofOf(v) === "unheard").length,
  };
}

/** Map.groupBy lipsește din browserele mai vechi. */
function groupBy<K>(videos: RadarVideo[], keyOf: (v: RadarVideo) => K): Map<K, RadarVideo[]> {
  const groups = new Map<K, RadarVideo[]>();
  for (const v of videos) groups.set(keyOf(v), [...(groups.get(keyOf(v)) ?? []), v]);
  return groups;
}

/** Pe tipuri de variantă, de la cele mai multe vizualizări la cele mai puține. Doar confirmatele. */
export function demandOf(videos: RadarVideo[]): (Tally & { type: VariantType })[] {
  const groups = groupBy(confirmedVariants(videos), (v) => v.variant_type);
  return [...groups].map(([type, list]) => ({ type, ...tally(list) })).sort((a, b) => b.views - a.views);
}

/** „Cine câștigă în locul tău”: primele canale după vizualizările variantelor confirmate. */
export function topChannels(videos: RadarVideo[], count = 5): { channel: string; subscribers: number | null; videos: number; views: number }[] {
  const groups = groupBy(confirmedVariants(videos), (v) => v.channel);
  return [...groups]
    .map(([channel, list]) => ({ channel, subscribers: list[0]!.channel_subscribers, videos: list.length, views: tally(list).views }))
    .sort((a, b) => b.views - a.views)
    .slice(0, count);
}

/* ---------- lista din Radar ---------- */

export type RadarSort = "views" | "match" | "date";
export interface RadarFilter {
  text: string;
  state: "new" | "handled" | "all";
  type: VariantType | "all";
  proof: "confirmed" | "candidate" | "unheard" | "all";
  sort: RadarSort;
}

const dateOf = (v: RadarVideo) => Date.parse(v.published_at ?? v.found_at);
const ORDER: Record<RadarSort, (a: RadarVideo, b: RadarVideo) => number> = {
  views: (a, b) => b.views - a.views,
  match: (a, b) => b.match_pct - a.match_pct || b.views - a.views,
  date: (a, b) => dateOf(b) - dateOf(a),
};

export function filterVideos(videos: RadarVideo[], filter: RadarFilter): RadarVideo[] {
  const words = fold(filter.text).split(/\s+/).filter(Boolean);
  return videos
    .filter((v) => {
      if (filter.state !== "all" && (filter.state === "new") !== (v.status === "new")) return false;
      if (filter.type !== "all" && v.variant_type !== filter.type) return false;
      const proof = proofOf(v);
      if (filter.proof === "confirmed" && proof !== "confirmed") return false;
      if (filter.proof === "candidate" && proof === "confirmed") return false;
      if (filter.proof === "unheard" && proof !== "unheard") return false;
      if (words.length === 0) return true;
      const where = fold(`${v.title} ${v.channel}`);
      return words.every((w) => where.includes(w));
    })
    .sort(ORDER[filter.sort]);
}

/** Face același lucru pentru multe videouri, câte `lanes` deodată. O cerere picată nu le oprește pe celelalte. */
export async function forEachVideo<T>(videos: RadarVideo[], act: (video: RadarVideo) => Promise<T>, onDone: (result: T) => void, lanes = 6): Promise<{ done: number; failed: number }> {
  const queue = [...videos];
  let done = 0;
  let failed = 0;
  const work = async () => {
    for (let video = queue.shift(); video; video = queue.shift()) {
      try {
        onDone(await act(video));
        done += 1;
      } catch {
        failed += 1;
      }
    }
  };
  await Promise.all(Array.from({ length: lanes }, work));
  return { done, failed };
}
