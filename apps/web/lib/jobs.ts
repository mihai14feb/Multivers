import type { Clip, Job, Variant } from "./types";
import { VARIANT_LABEL } from "./variants";

const isActive = (job: Job) => job.status === "queued" || job.status === "running";

/** Lotul în lucru: job-urile active, plus cele terminate care au pornit odată cu ele. Gol când nu mai rulează nimic. */
export function currentBatch(jobs: Job[]): Job[] {
  const work = jobs.filter((j) => j.kind !== "radar_scan" && j.kind !== "release_export");
  const starts = work.filter(isActive).map((j) => Date.parse(j.created_at));
  if (starts.length === 0) return [];
  const order = ["analyze", "separate", "variant", "mashup", "clip"];
  return work
    .filter((j) => isActive(j) || starts.some((s) => Math.abs(Date.parse(j.created_at) - s) <= 5000))
    .sort((a, b) => order.indexOf(a.kind) - order.indexOf(b.kind) || a.created_at.localeCompare(b.created_at) || a.id.localeCompare(b.id));
}

/** Numele unui job, așa cum îl recunoaște omul: „Karaoke”, „Clip · Karaoke”. */
export function jobName(job: Job, variants: Variant[], clips: Clip[]): string {
  const variantName = (id: string | null | undefined) => {
    const type = variants.find((v) => v.id === id)?.type;
    return type ? VARIANT_LABEL[type] : "Variantă";
  };
  switch (job.kind) {
    case "analyze": return "Analiza piesei";
    case "separate": return "Voce și instrumental";
    case "clip": return `Clip · ${variantName(clips.find((c) => c.id === job.target_id)?.variant_id)}`;
    case "radar_scan": return "Radar";
    case "release_export": return "Pachetul de lansare";
    default: return variantName(job.target_id);
  }
}
