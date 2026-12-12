import type { GoldmineItem, RadarVideo } from "./types";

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

const counts = (v: RadarVideo) => v.status !== "ignored" && v.variant_type !== "original";

export function withoutDuplicates(items: GoldmineItem[], videos: RadarVideo[], titleOf: (trackId: string) => string | undefined): GoldmineItem[] {
  const kept = new Set(unique(videos, titleOf));
  return items
    .map((item) => {
      const mine = videos.filter((v) => v.track_id === item.track_id && counts(v));
      const dropped = mine.filter((v) => !kept.has(v));
      if (!dropped.length) return item;
      const rest = mine.filter((v) => kept.has(v));
      const demand = item.demand
        .map((d) => ({ ...d, views: d.views - dropped.filter((v) => v.variant_type === d.variant_type).reduce((s, v) => s + v.views, 0) }))
        .filter((d) => d.views > 0)
        .sort((a, b) => b.views - a.views);
      return {
        ...item,
        unofficial_views: Math.max(0, item.unofficial_views - dropped.reduce((s, v) => s + v.views, 0)),
        videos_count: Math.max(0, item.videos_count - dropped.length),
        channels_count: Math.min(item.channels_count, new Set(rest.map((v) => v.channel)).size),
        demand,
        top_variant: demand[0]?.variant_type ?? item.top_variant,
      };
    })
    .filter((item) => item.videos_count > 0)
    .sort((a, b) => b.unofficial_views - a.unofficial_views);
}
