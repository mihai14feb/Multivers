import type { RadarVideo } from "./types";

/** De la acest scor în sus, amprenta audio confirmă varianta (același prag ca în workers/radar). */
export const AUDIO_CONFIRMED_PCT = 40;

/** Confirmat după sunet: de amprenta audio sau de al doilea ascultător. */
export const isConfirmed = (v: RadarVideo) => v.audio_judge === "listener" || (v.audio_pct != null && v.audio_pct >= AUDIO_CONFIRMED_PCT);

/** Găsit, dar neascultat încă: candidat, nu intră în cifre. */
export const isCandidate = (v: RadarVideo) => v.audio_pct == null && v.audio_judge == null;

/**
 * Videourile care intră în cifrele arătate: variante (nu reîncărcări ale originalului) confirmate după sunet.
 * La o piesă din care radarul n-a ascultat încă nimic (calculator fără amprentă audio), intră toate variantele.
 */
export function counted(videos: RadarVideo[]): RadarVideo[] {
  const heard = new Set(videos.filter((v) => !isCandidate(v)).map((v) => v.track_id));
  return videos.filter((v) => v.variant_type !== "original" && (heard.has(v.track_id) ? isConfirmed(v) : true));
}

export const norm = (t: string) => t.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

export function unique(videos: RadarVideo[], titleOf: (trackId: string) => string | undefined): RadarVideo[] {
  const fits = (v: RadarVideo) => {
    const t = titleOf(v.track_id);
    return t ? norm(v.title).includes(norm(t)) : false;
  };
  const best = new Map<string, RadarVideo>();
  for (const v of videos) {
    const had = best.get(v.youtube_id);
    if (!had || (fits(v) && !fits(had)) || (fits(v) === fits(had) && v.match_pct > had.match_pct)) best.set(v.youtube_id, v);
  }
  return [...best.values()];
}

