import type { RadarVideo } from "./types";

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

