export interface Clone {
  youtube_id: string;
  url: string;
  title: string;
  channel: string;
  views: number;
  score: number;
  verdict: "clona" | "suspect";
  reasons: string[];
  catalog_track_id: string | null;
}

export interface Sample {
  ref_id: string;
  title: string;
  artist: string;
  licensed: boolean;
  start_sec: number;
  end_sec: number;
  ref_start_sec: number;
  pct: number;
}

export interface SampleCheck {
  checked_at: string;
  duration_sec: number;
  library_size: number;
  items: Sample[];
}

export interface CatalogSignature {
  algorithm: string;
  key_id: string;
  message: string;
  signature: string;
  verified: boolean;
  signed_at: string;
}

export interface Protection {
  demo?: boolean;
  artist?: string;
  catalog?: { track_id: string; title: string }[];
  signature?: CatalogSignature | null;
  passports?: { id: string; track_id: string; title: string; variant_type: string; key_id: string; ok: boolean }[];
  clones?: Clone[];
  clones_at?: string;
  samples: Record<string, SampleCheck>;
}

export async function loadProtection(): Promise<Protection> {
  const res = await fetch("/protectie-raport", { cache: "no-store" });
  if (!res.ok) throw new Error("Raportul radarului nu s-a încărcat. Rulează din nou verificarea.");
  return (await res.json()) as Protection;
}

export const CLONE_LABEL: Record<Clone["verdict"], string> = { clona: "Clonă AI probabilă", suspect: "De verificat" };

export function unlicensed(check: SampleCheck | undefined): Sample[] {
  return check?.items.filter((s) => !s.licensed) ?? [];
}

export function clonedViews(clones: Clone[] | undefined): number {
  return (clones ?? []).filter((c) => c.verdict === "clona").reduce((sum, c) => sum + c.views, 0);
}

export function evidence(report: Protection, clone: Clone) {
  return {
    format: "multivers-dovada-clona/1",
    video: { url: clone.url, title: clone.title, channel: clone.channel, views: clone.views },
    verdict: CLONE_LABEL[clone.verdict],
    score: clone.score,
    reasons: clone.reasons,
    artist: report.artist,
    official_catalog: report.catalog,
    catalog_signature: report.signature,
    passports: report.passports,
  };
}
