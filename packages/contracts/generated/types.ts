/* Contractul Multivers. Generat din packages/contracts; nu edita de mână. */

/**
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "VariantType".
 */
export type VariantType = "original" | "sped_up" | "slowed_reverb" | "bass_boost" | "acapella" | "karaoke" | "mashup";
/**
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "ApprovalDecision".
 */
export type ApprovalDecision = "pending" | "approved" | "rejected";
/**
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "TemplateStyle".
 */
export type TemplateStyle = "hook_mare" | "versuri_pe_ecran" | "inainte_dupa" | "reactie";
/**
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "Lang".
 */
export type Lang = "ro" | "en" | "es";
/**
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "VideoSource".
 */
export type VideoSource = "artist" | "pexels";
/**
 * Starea unei variante sau a unui clip în producție.
 *
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "ProcessStatus".
 */
export type ProcessStatus = "queued" | "processing" | "ready" | "failed";
/**
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "JobKind".
 */
export type JobKind = "analyze" | "separate" | "variant" | "clip" | "mashup" | "radar_scan" | "release_export";
/**
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "JobStatus".
 */
export type JobStatus = "queued" | "running" | "done" | "failed";
/**
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "MashupMode".
 */
export type MashupMode = "vocals_a_instrumental_b" | "alternate_choruses";
/**
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "RadarAction".
 */
export type RadarAction = "claim" | "partner" | "takedown" | "ignore";
/**
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "RadarStatus".
 */
export type RadarStatus = "new" | "claimed" | "partner" | "takedown" | "ignored";
/**
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "ReleaseStatus".
 */
export type ReleaseStatus = "draft" | "ready" | "sent";

/**
 * Contractul Multivers. Generat din packages/contracts/multivers_contracts; nu edita de mână.
 */
export interface Multivers {
  ApiError?: ApiError;
  Approval?: Approval;
  ApprovalDecision?: ApprovalDecision;
  ApprovalDecisionIn?: ApprovalDecisionIn;
  ApprovalItem?: ApprovalItem;
  ApprovalSubmit?: ApprovalSubmit;
  ChecklistItem?: ChecklistItem;
  Clip?: Clip;
  ClipCopy?: ClipCopy;
  ClipLicense?: ClipLicense;
  ClipUpdate?: ClipUpdate;
  DemandBar?: DemandBar;
  GoldmineItem?: GoldmineItem;
  Hook?: Hook;
  Job?: Job;
  JobEvent?: JobEvent;
  JobKind?: JobKind;
  JobStatus?: JobStatus;
  Lang?: Lang;
  MashupFit?: MashupFit;
  MashupMode?: MashupMode;
  MashupRequest?: MashupRequest;
  ProcessStatus?: ProcessStatus;
  RadarAction?: RadarAction;
  RadarActionIn?: RadarActionIn;
  RadarStatus?: RadarStatus;
  RadarVideo?: RadarVideo;
  Release?: Release;
  ReleaseItemInput?: ReleaseItemInput;
  ReleaseItem?: ReleaseItem;
  ReleaseStatus?: ReleaseStatus;
  ReleaseUpdate?: ReleaseUpdate;
  TemplateStyle?: TemplateStyle;
  Track?: Track;
  TrackCreate?: TrackCreate;
  TrackListItem?: TrackListItem;
  TrackUpdate?: TrackUpdate;
  Variant?: Variant;
  VariantBrief?: VariantBrief;
  VariantParamsInput?: VariantParamsInput;
  VariantParams?: VariantParams;
  VariantType?: VariantType;
  VariantUpdate?: VariantUpdate;
  VariantsRequest?: VariantsRequest;
  VideoSource?: VideoSource;
}
/**
 * Corpul oricărei erori. Mesajul e în română și spune și cum se repară.
 *
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "ApiError".
 */
export interface ApiError {
  error: string;
  message: string;
}
/**
 * Ce vede artistul pe telefon la /aprobare/{token}.
 *
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "Approval".
 */
export interface Approval {
  token: string;
  track_id: string;
  track_title: string;
  /**
   * „Manager label”
   */
  requested_by: string;
  items: ApprovalItem[];
  requested_at: string;
  expires_at: string;
  submitted_at: string | null;
  /**
   * ML-DSA-65, base64, peste răspuns.
   */
  signature: string | null;
  signer_key_id: string | null;
}
/**
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "ApprovalItem".
 */
export interface ApprovalItem {
  variant_id: string;
  variant_type: VariantType;
  decision: ApprovalDecision;
  decided_at: string | null;
}
/**
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "ApprovalDecisionIn".
 */
export interface ApprovalDecisionIn {
  variant_id: string;
  decision: ApprovalDecision;
}
/**
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "ApprovalSubmit".
 */
export interface ApprovalSubmit {
  /**
   * @minItems 1
   */
  decisions: [ApprovalDecisionIn, ...ApprovalDecisionIn[]];
}
/**
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "ChecklistItem".
 */
export interface ChecklistItem {
  key: string;
  label: string;
  done: boolean;
  /**
   * „3 / 4”, „după aprobare”
   */
  detail: string | null;
}
/**
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "Clip".
 */
export interface Clip {
  id: string;
  track_id: string;
  variant_id: string;
  template_style: TemplateStyle;
  hooks: Hook[];
  caption_cta: string;
  source: VideoSource;
  /**
   * Numele fișierului original, pentru afișare.
   */
  source_file: string | null;
  license: ClipLicense | null;
  /**
   * De unde începe fragmentul din variantă.
   */
  start_sec: number;
  duration_sec: number;
  status: ProcessStatus;
  approval: ApprovalDecision;
  /**
   * tracks/{track_id}/clips/{id}.mp4
   */
  video_key: string | null;
  /**
   * tracks/{track_id}/clips/{id}.jpg
   */
  thumb_key: string | null;
}
/**
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "Hook".
 */
export interface Hook {
  lang: Lang;
  text: string;
}
/**
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "ClipLicense".
 */
export interface ClipLicense {
  /**
   * „artist”, „pixabay” (filmarea de rezervă) sau „pexels” (datele vechi)
   */
  provider: string;
  author: string | null;
  url: string | null;
}
/**
 * Ce întoarce Claude pentru un clip (JSON pe schemă).
 *
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "ClipCopy".
 */
export interface ClipCopy {
  /**
   * @minItems 1
   */
  hooks: [Hook, ...Hook[]];
  caption_cta: string;
  template_style: TemplateStyle;
}
/**
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "ClipUpdate".
 */
export interface ClipUpdate {
  hooks?: Hook[] | null;
  caption_cta?: string | null;
  template_style?: TemplateStyle | null;
  source?: VideoSource | null;
}
/**
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "DemandBar".
 */
export interface DemandBar {
  variant_type: VariantType;
  views: number;
}
/**
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "GoldmineItem".
 */
export interface GoldmineItem {
  track_id: string;
  title: string;
  /**
   * „album Neon · 2025”
   */
  subtitle: string;
  /**
   * În perioada cerută.
   */
  unofficial_views: number;
  /**
   * Față de perioada anterioară.
   */
  trend_pct: number;
  top_variant: VariantType;
  official_variants: number;
  videos_count: number;
  channels_count: number;
  demand: DemandBar[];
  content_id_claimed: boolean;
  /**
   * Câte reîncărcări ale originalului a confirmat radarul după sunet.
   */
  reuploads_count: number;
  /**
   * Vizualizările acelor reîncărcări. Nu intră în unofficial_views.
   */
  reuploads_views: number;
  /**
   * Câte videouri găsite n-au fost ascultate încă. Nu intră în nicio cifră.
   */
  candidates_count: number;
}
/**
 * Progresul îl scrie worker-ul în Redis: hash job:{id} (status, step, progress, error), canal jobs:{id}.
 *
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "Job".
 */
export interface Job {
  id: string;
  kind: JobKind;
  status: JobStatus;
  /**
   * Textul pasului, în română: „Separare piste”.
   */
  step: string | null;
  progress: number;
  error: string | null;
  track_id: string | null;
  /**
   * Varianta, clipul sau pachetul la care lucrează.
   */
  target_id: string | null;
  created_at: string;
  updated_at: string;
}
/**
 * Un mesaj SSE de la /jobs/{id}/events.
 *
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "JobEvent".
 */
export interface JobEvent {
  job_id: string;
  status: JobStatus;
  step: string | null;
  progress: number;
  error: string | null;
}
/**
 * Compatibilitatea a două piese, pentru ecranul Mashup.
 *
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "MashupFit".
 */
export interface MashupFit {
  track_a_id: string;
  track_b_id: string;
  score_pct: number;
  target_bpm: number;
  b_tempo_change_pct: number;
  key_a: string;
  key_b: string;
  keys_compatible: boolean;
}
/**
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "MashupRequest".
 */
export interface MashupRequest {
  track_a_id: string;
  track_b_id: string;
  mode?: MashupMode;
  transition_bars?: number;
  start_sec?: number;
}
/**
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "RadarActionIn".
 */
export interface RadarActionIn {
  action: RadarAction;
}
/**
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "RadarVideo".
 */
export interface RadarVideo {
  id: string;
  track_id: string;
  youtube_id: string;
  url: string;
  title: string;
  channel: string;
  channel_subscribers: number | null;
  variant_type: VariantType;
  /**
   * Cât de sigur e că video-ul e o variantă a piesei, după titlu, durată, descriere și, când e confirmat, după sunet (amprenta audio).
   */
  match_pct: number;
  views: number;
  found_at: string;
  status: RadarStatus;
  /**
   * Durata videoului.
   */
  duration_sec: number | null;
  /**
   * Când a fost urcat videoul.
   */
  published_at: string | null;
  /**
   * Cât seamănă sunetul videoului cu masterul, pe o bucată de 30 s (amprenta audio). Gol: videoul n-a fost ascultat încă. De la 40 în sus e confirmat după sunet.
   */
  audio_pct: number | null;
  /**
   * Tempo-ul găsit față de original: 1.25 = cu 25 % mai repede, 0.8 = cu 20 % mai încet.
   */
  audio_speed: number | null;
  /**
   * Înălțimea găsită față de original, ca raport de frecvență: 1.06 ≈ un semiton mai sus.
   */
  audio_pitch: number | null;
  /**
   * Cine a confirmat sunetul: „fingerprint” (amprenta Chromaprint) sau „listener” (al doilea ascultător, un model care aude audio).
   */
  audio_judge: string | null;
  /**
   * Bucata de 30 s ascultată de radar se poate reda: GET /radar/{id}/clip.
   */
  has_clip: boolean;
}
/**
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "Release".
 */
export interface Release {
  id: string;
  track_id: string;
  items: ReleaseItem[];
  release_date: string | null;
  /**
   * „00:00”, ora României
   */
  release_time: string | null;
  distributor: string | null;
  checklist: ChecklistItem[];
  status: ReleaseStatus;
  /**
   * ML-DSA-65, base64.
   */
  manifest_signature: string | null;
  /**
   * tracks/{track_id}/release/{id}.zip
   */
  package_key: string | null;
}
/**
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "ReleaseItem".
 */
export interface ReleaseItem {
  variant_id: string;
  variant_type: VariantType;
  title_at_distributor: string;
  isrc: string;
  content_id: boolean;
  canvas_clip_id: string | null;
  approval: ApprovalDecision;
}
/**
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "ReleaseItemInput".
 */
export interface ReleaseItemInput {
  variant_id: string;
  variant_type: VariantType;
  title_at_distributor: string;
  isrc: string;
  content_id?: boolean;
  canvas_clip_id?: string | null;
  approval: ApprovalDecision;
}
/**
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "ReleaseUpdate".
 */
export interface ReleaseUpdate {
  items?: ReleaseItemInput[] | null;
  release_date?: string | null;
  release_time?: string | null;
  distributor?: string | null;
}
/**
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "Track".
 */
export interface Track {
  id: string;
  title: string;
  artist: string;
  isrc: string | null;
  released_on: string | null;
  /**
   * Detectat la analiză.
   */
  bpm: number | null;
  /**
   * Tonalitatea, în română: „Fa minor”.
   */
  key: string | null;
  duration_sec: number | null;
  /**
   * tracks/{id}/master.wav sau .flac
   */
  master_key: string;
  /**
   * Clipurile artistului: tracks/{id}/footage/{nume}
   */
  footage_keys: string[];
  created_at: string;
  updated_at: string;
}
/**
 * Câmpurile trimise la încărcare, alături de fișierul master (multipart).
 *
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "TrackCreate".
 */
export interface TrackCreate {
  title: string;
  artist: string;
  isrc?: string | null;
  released_on?: string | null;
}
/**
 * Un rând din catalogul de piese.
 *
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "TrackListItem".
 */
export interface TrackListItem {
  track: Track;
  variants: VariantBrief[];
  clips_count: number;
  /**
   * Variante neoficiale găsite de radar și nerevendicate.
   */
  unofficial_count: number;
}
/**
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "VariantBrief".
 */
export interface VariantBrief {
  type: VariantType;
  status: ProcessStatus;
  approval: ApprovalDecision;
}
/**
 * Corectura datelor unei piese, după încărcare. Câmpurile lipsă rămân cum sunt; `isrc: null` îl șterge.
 *
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "TrackUpdate".
 */
export interface TrackUpdate {
  title?: string | null;
  artist?: string | null;
  isrc?: string | null;
  released_on?: string | null;
}
/**
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "Variant".
 */
export interface Variant {
  id: string;
  track_id: string;
  type: VariantType;
  params: VariantParams;
  status: ProcessStatus;
  approval: ApprovalDecision;
  isrc: string | null;
  /**
   * „Noapte pe A2 (Slowed + Reverb)”
   */
  title_at_distributor: string | null;
  /**
   * tracks/{track_id}/variants/{type}.wav
   */
  audio_key: string | null;
  bpm: number | null;
  lufs: number | null;
  duration_sec: number | null;
  created_at: string;
}
/**
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "VariantParams".
 */
export interface VariantParams {
  tempo_pct: number;
  reverb_mix_pct: number;
  /**
   * Semitonuri.
   */
  pitch_st: number;
  bass_db: number;
}
/**
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "VariantParamsInput".
 */
export interface VariantParamsInput {
  tempo_pct?: number;
  reverb_mix_pct?: number;
  /**
   * Semitonuri.
   */
  pitch_st?: number;
  bass_db?: number;
}
/**
 * Reglajele de pe ecranul Variante; schimbarea lor pornește o nouă randare.
 *
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "VariantUpdate".
 */
export interface VariantUpdate {
  params: VariantParamsInput;
}
/**
 * Pornește generarea. Parametrii lipsă iau valorile din DEFAULT_PARAMS.
 *
 * This interface was referenced by `Multivers`'s JSON-Schema
 * via the `definition` "VariantsRequest".
 */
export interface VariantsRequest {
  /**
   * @minItems 1
   */
  types: [VariantType, ...VariantType[]];
  params?: {
    [k: string]: VariantParamsInput;
  };
  generate_clips?: boolean;
  hook_langs?: Lang[];
}

export const VariantTypeValues = ["original", "sped_up", "slowed_reverb", "bass_boost", "acapella", "karaoke", "mashup"] as const;
export const ProcessStatusValues = ["queued", "processing", "ready", "failed"] as const;
export const ApprovalDecisionValues = ["pending", "approved", "rejected"] as const;
export const JobStatusValues = ["queued", "running", "done", "failed"] as const;
export const JobKindValues = ["analyze", "separate", "variant", "clip", "mashup", "radar_scan", "release_export"] as const;
export const QueueValues = ["gpu", "audio", "video", "radar"] as const;
export const LangValues = ["ro", "en", "es"] as const;
export const TemplateStyleValues = ["hook_mare", "versuri_pe_ecran", "inainte_dupa", "reactie"] as const;
export const VideoSourceValues = ["artist", "pexels"] as const;
export const RadarStatusValues = ["new", "claimed", "partner", "takedown", "ignored"] as const;
export const RadarActionValues = ["claim", "partner", "takedown", "ignore"] as const;
export const ReleaseStatusValues = ["draft", "ready", "sent"] as const;
export const MashupModeValues = ["vocals_a_instrumental_b", "alternate_choruses"] as const;
