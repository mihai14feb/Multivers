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
  decision?: Decision;
  status?: CaseStatus;
  history?: (Decision | Resolved)[];
}

export type CaseStatus = "nou" | "trimis" | "rezolvat";
export type Resolved = Omit<Decision, "action"> & { action: "rezolvat" };

export type CloneAction = "licenta" | "eliminare" | "venituri";
export type Step = CloneAction | "rezolvat";
export type Signer = "artist" | "label";

export interface Decision {
  action: CloneAction;
  by: string;
  at: string;
  key_id: string;
  signature: string;
  verified: boolean;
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
  license?: { by: string; at: string; key_id: string; signature: string; verified: boolean };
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

async function sign(payload: Record<string, string>): Promise<Protection> {
  const res = await fetch("/protectie-raport", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
  const body = (await res.json().catch(() => null)) as (Protection & { message?: string }) | null;
  if (!res.ok || !body) throw new Error(body?.message ?? "Nu s-a semnat. Încearcă din nou.");
  return body;
}

export const licenseSample = (track_id: string, ref_id: string, by: Signer) => sign({ track_id, ref_id, by });
export const decideClone = (youtube_id: string, action: Step, by: Signer) => sign({ youtube_id, action, by });


export const FINAL: Record<CloneAction, string> = { licenta: "Licențiată", eliminare: "Eliminată", venituri: "Venituri încasate" };
export const SENT: Record<CloneAction, string> = { licenta: "Licență trimisă", eliminare: "Eliminare cerută", venituri: "Venituri revendicate" };
export const STEP_LABEL: Record<Step, string> = { ...SENT, rezolvat: "Rezolvat" };
export const RPM_EUR = 1;

export function lostEur(views: number, rpm = RPM_EUR): number {
  return Math.round((views / 1000) * rpm);
}

export function statusOf(c: Clone): CaseStatus {
  return c.status ?? (c.decision ? "trimis" : "nou");
}

export function prioritize(clones: Clone[]): Clone[] {
  const rank: Record<CaseStatus, number> = { nou: 0, trimis: 1, rezolvat: 2 };
  return [...clones].sort((a, b) => rank[statusOf(a)] - rank[statusOf(b)] || b.views - a.views || b.score - a.score);
}

export function atStake(clones: Clone[]): number {
  return clones.filter((c) => statusOf(c) !== "rezolvat" && c.verdict === "clona").reduce((sum, c) => sum + lostEur(c.views), 0);
}

export function samplesByRisk<T extends { licensed: boolean; start_sec: number; end_sec: number }>(items: T[]): T[] {
  return [...items].sort((a, b) => Number(a.licensed) - Number(b.licensed) || b.end_sec - b.start_sec - (a.end_sec - a.start_sec));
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
    decision: clone.decision ?? null,
    artist: report.artist,
    official_catalog: report.catalog,
    catalog_signature: report.signature,
    passports: report.passports,
  };
}
