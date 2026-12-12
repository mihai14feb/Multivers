import type { ApprovalDecision, Clip, Lang, ProcessStatus, TemplateStyle, TrackListItem, Variant, VariantParams, VariantType } from "./types";

/** Ordinea din design: punctele din catalog și grila de pe ecranul piesei. */
export const OFFICIAL_TYPES = ["sped_up", "slowed_reverb", "bass_boost", "acapella", "karaoke", "mashup"] as const satisfies readonly VariantType[];
export type OfficialType = (typeof OFFICIAL_TYPES)[number];

/** Ce poate porni POST /tracks/{id}/variants. Mashup-ul cere două piese și are ecranul lui. */
export const GENERATED_TYPES = ["sped_up", "slowed_reverb", "bass_boost", "acapella", "karaoke"] as const satisfies readonly VariantType[];

export const VARIANT_LABEL: Record<VariantType, string> = {
  original: "Original",
  sped_up: "Sped up",
  slowed_reverb: "Slowed + reverb",
  bass_boost: "Bass boost",
  acapella: "Acapella",
  karaoke: "Karaoke",
  mashup: "Mashup",
};

/** Aceleași valori ca DEFAULT_PARAMS din contract. */
const ZERO: VariantParams = { tempo_pct: 0, reverb_mix_pct: 0, pitch_st: 0, bass_db: 0 };
export const DEFAULT_PARAMS: Record<VariantType, VariantParams> = {
  original: ZERO,
  sped_up: { ...ZERO, tempo_pct: 20 },
  slowed_reverb: { ...ZERO, tempo_pct: -18, reverb_mix_pct: 35, pitch_st: -2 },
  bass_boost: { ...ZERO, bass_db: 6 },
  acapella: ZERO,
  karaoke: ZERO,
  mashup: ZERO,
};

export const VARIANT_HINT: Record<OfficialType, string> = {
  sped_up: "+20 %",
  slowed_reverb: "−18 %",
  bass_boost: "+6 dB",
  acapella: "stem voce",
  karaoke: "cu versuri",
  mashup: "+ altă piesă",
};

export const TEMPLATES: { id: TemplateStyle; name: string; hint: string }[] = [
  { id: "hook_mare", name: "Hook mare", hint: "Text mare sus, clipul curge" },
  { id: "versuri_pe_ecran", name: "Versuri pe ecran", hint: "Versurile apar pe ritm" },
  { id: "inainte_dupa", name: "Înainte / după", hint: "Original, apoi varianta" },
  { id: "reactie", name: "Reacție", hint: "Clipul tău peste clipul artistului" },
];

export const LANG_LABEL: Record<Lang, string> = { ro: "Română", en: "Engleză", es: "Spaniolă" };
export const LANGS: Lang[] = ["ro", "en", "es"];

export function templateName(id: TemplateStyle): string {
  return TEMPLATES.find((t) => t.id === id)?.name ?? id;
}

/** Starea pe care o vede omul: producția și aprobarea, împreună. */
export type Stage = "rendering" | "failed" | "pending" | "approved" | "rejected";

export function stageOf(item: { status: ProcessStatus; approval: ApprovalDecision }): Stage {
  if (item.status === "queued" || item.status === "processing") return "rendering";
  if (item.status === "failed") return "failed";
  return item.approval;
}

/** Pentru variante, la feminin. */
export const STAGE_TEXT: Record<Stage | "missing", string> = {
  approved: "aprobată",
  pending: "în așteptare",
  rendering: "se randează",
  rejected: "respinsă",
  failed: "randarea a eșuat",
  missing: "lipsește",
};

/** Clipurile variantelor aprobate pe care artistul nu le-a văzut: editate sau făcute după aprobare, poate încă în randare. Aceeași regulă ca în API. */
export function unseenClips<C extends Pick<Clip, "variant_id" | "status" | "approval">>(variants: Pick<Variant, "id" | "approval">[], clips: C[]): C[] {
  const approved = new Set(variants.filter((v) => v.approval === "approved").map((v) => v.id));
  return clips.filter((c) => approved.has(c.variant_id) && c.approval !== "approved" && c.status !== "failed");
}

/** Artistul a răspuns la tot ce se poate lansa, a aprobat cel puțin una și i-a văzut clipurile. Cele respinse sau eșuate nu intră în pachet, ca în API. */
export function isReleasable(variants: Pick<Variant, "id" | "status" | "approval">[], clips: Pick<Clip, "variant_id" | "status" | "approval">[]): boolean {
  const stages = variants.map(stageOf).filter((s) => s !== "failed");
  return stages.includes("approved") && stages.every((s) => s === "approved" || s === "rejected") && unseenClips(variants, clips).length === 0;
}

export type TrackStage = Stage | "empty";

/** O singură stare pe piesă. Întâi ce cere o acțiune, apoi ce e în lucru. */
export function trackStage(variants: TrackListItem["variants"]): TrackStage {
  const stages = new Set(variants.filter((v) => v.type !== "original").map(stageOf));
  for (const stage of ["failed", "pending", "rendering", "rejected", "approved"] as const) if (stages.has(stage)) return stage;
  return "empty";
}
