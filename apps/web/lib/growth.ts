import { confirmedVariants } from "./radar";
import type { RadarVideo } from "./types";

export interface GrowthPoint {
  quarter: string;
  views: number;
  videos: number;
}

export interface Growth {
  points: GrowthPoint[];
  undated: number;
  recent: { videos: number; views: number };
}

const quarterOf = (iso: string) => `${iso.slice(0, 4)} T${Math.floor((Number(iso.slice(5, 7)) - 1) / 3) + 1}`;

function nextQuarter(q: string): string {
  const [year, n] = [Number(q.slice(0, 4)), Number(q.slice(6))];
  return n === 4 ? `${year + 1} T1` : `${year} T${n + 1}`;
}

export function growthOf(videos: RadarVideo[], now: Date): Growth {
  const confirmed = confirmedVariants(videos);
  const dated = confirmed.filter((v) => v.published_at).sort((a, b) => a.published_at!.localeCompare(b.published_at!));
  const since = new Date(now.getTime() - 365 * 864e5).toISOString();
  const recentOnes = dated.filter((v) => v.published_at! >= since);
  const recent = { videos: recentOnes.length, views: recentOnes.reduce((s, v) => s + v.views, 0) };
  if (dated.length === 0) return { points: [], undated: confirmed.length, recent };
  const per = new Map<string, { views: number; videos: number }>();
  for (const v of dated) {
    const q = quarterOf(v.published_at!);
    const had = per.get(q) ?? { views: 0, videos: 0 };
    per.set(q, { views: had.views + v.views, videos: had.videos + 1 });
  }
  const last = quarterOf(now.toISOString());
  const points: GrowthPoint[] = [];
  let views = 0, count = 0;
  for (let q = quarterOf(dated[0]!.published_at!); ; q = nextQuarter(q)) {
    const here = per.get(q);
    views += here?.views ?? 0;
    count += here?.videos ?? 0;
    points.push({ quarter: q, views, videos: count });
    if (q >= last || points.length > 200) break;
  }
  return { points, undated: confirmed.length - dated.length, recent };
}
