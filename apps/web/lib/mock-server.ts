/**
 * Serverul de test: aceleași endpoint-uri și reguli ca `apps/api`, în memorie, cu datele din `packages/contracts/mocks`.
 * Rulează în Next, la `/mock-api`, deci aprobarea merge și de pe un telefon din rețea.
 * Se folosește doar când `NEXT_PUBLIC_API_URL` lipsește. Worker-ele sunt simulate: job-urile avansează cu timpul.
 */
import { mashupFit } from "./harmony";
import { loadMocks } from "./mocks";
import { COPY, DEFAULT_COPY } from "./mock-copy";
import type {
  Approval, ApprovalSubmit, Clip, ClipUpdate, GoldmineItem, Hook, Job, JobKind, Lang, MashupFit, MashupRequest, RadarAction, RadarStatus,
  RadarVideo, Release, ReleaseUpdate, Track, TrackListItem, TrackUpdate, Variant, VariantParams, VariantsRequest, VariantType, VariantUpdate,
} from "./types";
import { DEFAULT_PARAMS, OFFICIAL_TYPES, unseenClips, VARIANT_LABEL } from "./variants";

export class ApiProblem extends Error {
  readonly status: number;
  readonly error: string;
  constructor(status: number, error: string, message: string) {
    super(message);
    this.status = status;
    this.error = error;
  }
}

const notFound = (what: string, id: string) =>
  new ApiProblem(404, "not_found", `Nu am găsit ${what} „${id}”. Verifică linkul sau reîncarcă lista.`);

interface Run {
  job: Job;
  startAt: number;
  endAt: number;
  steps: string[];
  onDone: () => void;
}

export interface Db {
  tracks: Track[];
  variants: Variant[];
  clips: Clip[];
  radar: RadarVideo[];
  goldmine: GoldmineItem[];
  fits: MashupFit[];
  approvals: Map<string, Approval>;
  releases: Map<string, Release>;
  runs: Run[];
  hookTurn: Map<string, number>;
  counter: number;
}

const TITLES: Partial<Record<VariantType, string>> = {
  sped_up: "Sped Up", slowed_reverb: "Slowed + Reverb", bass_boost: "Bass Boosted", acapella: "Acapella", karaoke: "Karaoke", mashup: "Mashup",
};

/** Câte secunde durează fiecare fel de job, pe datele de test. */
const SECONDS: Record<JobKind, number> = { analyze: 2, separate: 5, variant: 5, clip: 5, mashup: 8, radar_scan: 6, release_export: 4 };
const STEPS: Record<JobKind, string[]> = {
  analyze: ["Analiză: tempo și tonalitate"],
  separate: ["Separare piste"],
  variant: ["Schimb tempo-ul", "Mastering la −14 LUFS"],
  clip: ["Aleg cele mai bune 15 secunde", "Randez clipul 9:16"],
  mashup: ["Aliniez piesele", "Mastering la −14 LUFS"],
  radar_scan: ["Caut variante neoficiale"],
  release_export: ["Pregătesc pachetul", "Arhiva ZIP"],
};

const iso = (ms: number) => new Date(ms).toISOString();

function newId(db: Db, prefix: string, now: number): string {
  return `${prefix}_${(now % 1e9).toString(36)}${(db.counter++).toString(36).padStart(2, "0")}`;
}

/* ---------- pornire ---------- */

/** Datele de test sunt înghețate la momentul ăsta. La pornire le aducem la „acum”, ca „azi” și „acum 12 minute” să fie adevărate. */
const MOCKS_NOW = Date.parse("2026-12-12T14:20:00Z");

export function createDb(now: number = Date.now()): Db {
  const m = loadMocks();
  const move = (t: string) => iso(Date.parse(t) + now - MOCKS_NOW);
  const tracks = m.tracks.map(({ track }) => ({ ...track, created_at: move(track.created_at), updated_at: move(track.updated_at) }));
  const detailed = new Set(m.variants.map((v) => v.track_id));
  // Ca în seed.py: celelalte piese primesc variante din rezumatul de catalog.
  const others = m.tracks
    .filter(({ track }) => !detailed.has(track.id))
    .flatMap(({ track, variants }) =>
      variants.map((b): Variant => ({
        ...blankVariant(track, b.type, `var_${track.id.replace("trk_", "")}_${b.type}`, now),
        status: b.status,
        approval: b.approval,
        created_at: move(track.created_at),
      })),
    );
  const db: Db = {
    tracks,
    variants: [...m.variants.map((v) => ({ ...v, created_at: move(v.created_at) })), ...others],
    clips: m.clips,
    radar: m.radar.map((r) => ({ ...r, found_at: move(r.found_at) })),
    goldmine: m.goldmine,
    fits: m.mashupFits,
    approvals: new Map([
      [m.approval.token, {
        ...m.approval,
        requested_at: move(m.approval.requested_at),
        expires_at: move(m.approval.expires_at),
        items: m.approval.items.map((i) => ({ ...i, decided_at: i.decided_at && move(i.decided_at) })),
      }],
    ]),
    releases: new Map([[m.release.track_id, m.release]]),
    runs: [],
    hookTurn: new Map(),
    counter: 1,
  };
  const karaokeSteps = [...new Set(m.jobEvents.map((e) => e.step).filter((s): s is string => Boolean(s) && s !== "Gata"))];
  resumeInProgress(db, m.jobKaraoke, karaokeSteps, now);
  return db;
}

/** Ce e în lucru în datele de test (karaoke la 64 %, Bucureștiul meu) se termină singur, în câteva minute. */
function resumeInProgress(db: Db, karaoke: Job, karaokeSteps: string[], now: number): void {
  for (const v of db.variants.filter((x) => x.status === "processing" || x.status === "queued")) {
    const isKaraoke = v.id === karaoke.target_id;
    const total = isKaraoke ? 180_000 : 600_000;
    const done = isKaraoke ? karaoke.progress / 100 : 0.3;
    const startAt = v.status === "queued" ? now + 240_000 : now - done * total;
    const base = isKaraoke ? karaoke : newJob(db, "variant", v.track_id, v.id, now);
    db.runs.push({
      job: { ...base, created_at: iso(Math.min(now, startAt)), updated_at: iso(now) },
      startAt, endAt: startAt + total, steps: isKaraoke ? karaokeSteps : STEPS.variant, onDone: () => finishVariant(db, v.id),
    });
  }
  for (const c of db.clips.filter((x) => x.status === "processing")) {
    const job = newJob(db, "clip", c.track_id, c.id, now);
    db.runs.push({ job, startAt: now - 110_000, endAt: now + 60_000, steps: STEPS.clip, onDone: () => finishClip(db, c.id) });
  }
}

type GlobalWithDb = typeof globalThis & { __multiversDb?: Db };

/** Stă pe globalThis: în dev modulele se reîncarcă, datele rămân. */
export function getDb(): Db {
  const g = globalThis as GlobalWithDb;
  return (g.__multiversDb ??= createDb());
}

/* ---------- job-uri ---------- */

function newJob(db: Db, kind: JobKind, trackId: string, targetId: string, now: number): Job {
  return {
    id: newId(db, "job", now), kind, status: "queued", step: "În coadă", progress: 0, error: null,
    track_id: trackId, target_id: targetId, created_at: iso(now), updated_at: iso(now),
  };
}

function enqueue(db: Db, kind: JobKind, trackId: string, targetId: string, now: number, opts: { after?: Job[]; onDone?: () => void } = {}): Job {
  const job = newJob(db, kind, trackId, targetId, now);
  const ends = (opts.after ?? []).map((a) => db.runs.find((r) => r.job === a)?.endAt ?? now);
  const startAt = Math.max(now + 400, ...ends);
  db.runs.push({ job, startAt, endAt: startAt + SECONDS[kind] * 1000, steps: STEPS[kind], onDone: opts.onDone ?? (() => undefined) });
  return job;
}

/** Aduce toate job-urile la zi. Progresul iese din timpul scurs; rezultatul se aplică o singură dată, la final. */
export function advance(db: Db, now: number): void {
  for (const run of db.runs) {
    const { job } = run;
    if (job.status === "done" || now < run.startAt) continue;
    const share = Math.min(1, (now - run.startAt) / (run.endAt - run.startAt));
    job.progress = Math.round(share * 100);
    job.updated_at = iso(now);
    if (share >= 1) {
      Object.assign(job, { status: "done", step: "Gata" });
      // O randare mai nouă a aceleiași ținte câștigă.
      const replaced = db.runs.some((r) => r !== run && r.job.target_id === job.target_id && r.job.kind === job.kind && r.endAt > run.endAt);
      if (!replaced) run.onDone();
      continue;
    }
    job.status = "running";
    job.step = run.steps[Math.min(run.steps.length - 1, Math.floor(share * run.steps.length))]!;
    const target = db.variants.find((v) => v.id === job.target_id) ?? db.clips.find((c) => c.id === job.target_id);
    if (target?.status === "queued") target.status = "processing";
  }
}

export function trackJobs(db: Db, trackId: string): Job[] {
  getTrack(db, trackId);
  return db.runs.map((r) => r.job).filter((j) => j.track_id === trackId).reverse();
}

export function getJob(db: Db, id: string): Job {
  const run = db.runs.find((r) => r.job.id === id);
  if (!run) throw notFound("job-ul", id);
  return run.job;
}

/* ---------- piese ---------- */

export function getTrack(db: Db, id: string): Track {
  const track = db.tracks.find((t) => t.id === id);
  if (!track) throw notFound("piesa", id);
  return track;
}

export function listTracks(db: Db): TrackListItem[] {
  return [...db.tracks].sort((a, b) => b.updated_at.localeCompare(a.updated_at)).map((track) => ({
    track,
    variants: variantsOf(db, track.id).map(({ type, status, approval }) => ({ type, status, approval })),
    clips_count: db.clips.filter((c) => c.track_id === track.id).length,
    unofficial_count: db.radar.filter((r) => r.track_id === track.id && r.status === "new").length,
  }));
}

export interface UploadInput {
  title: string;
  artist: string;
  isrc: string | null;
  released_on: string | null;
  fileName: string;
  /** Din antetul fișierului. Tempo-ul și tonalitatea le dă worker-ul audio; aici sunt mereu cele ale piesei demo. */
  duration_sec: number | null;
}

const ISRC = /^([A-Z]{2})-?([A-Z0-9]{3})-?(\d{2})-?(\d{5})$/;

export function createTrack(db: Db, input: UploadInput, now: number): Track {
  if (!input.title.trim() || !input.artist.trim()) throw new ApiProblem(422, "invalid", "Piesa are nevoie de titlu și de artist.");
  if (input.isrc && !ISRC.test(input.isrc)) throw new ApiProblem(422, "invalid", "ISRC-ul nu are forma corectă. Exemplu: RO-A12-26-00417.");
  const ext = /\.(wav|flac)$/i.exec(input.fileName)?.[0].toLowerCase();
  if (!ext) throw new ApiProblem(415, "bad_file", "Masterul trebuie să fie WAV sau FLAC. Exportă-l așa și încearcă din nou.");
  const id = newId(db, "trk", now);
  const track: Track = {
    id, title: input.title.trim(), artist: input.artist.trim(), isrc: input.isrc, released_on: input.released_on,
    bpm: null, key: null, duration_sec: null, master_key: `tracks/${id}/master${ext}`, footage_keys: [], created_at: iso(now), updated_at: iso(now),
  };
  db.tracks.push(track);
  enqueue(db, "analyze", id, id, now, {
    onDone: () => Object.assign(track, { bpm: 128, key: "Fa minor", duration_sec: input.duration_sec ?? 192 }),
  });
  enqueue(db, "separate", id, id, now);
  enqueue(db, "radar_scan", id, id, now);
  return track;
}

export function addFootage(db: Db, trackId: string, names: string[], now: number): Track {
  const track = getTrack(db, trackId);
  for (const name of names) {
    if (!/\.(mp4|mov)$/i.test(name)) throw new ApiProblem(415, "bad_file", "Clipul trebuie să fie MP4 sau MOV. Exportă-l așa și încearcă din nou.");
    const key = `tracks/${trackId}/footage/${name.replaceAll("/", "_")}`;
    if (!track.footage_keys.includes(key)) track.footage_keys.push(key);
  }
  track.updated_at = iso(now);
  return track;
}

/* ---------- variante și clipuri ---------- */

function variantIsrc(track: Track, type: VariantType): string | null {
  const m = ISRC.exec(track.isrc ?? "");
  if (!m || type === "original") return null;
  return `${m[1]}-${m[2]}-${m[3]}-${String(Number(m[4]) + 1 + OFFICIAL_TYPES.indexOf(type)).padStart(5, "0")}`;
}

function measured(track: Track, params: VariantParams): Pick<Variant, "bpm" | "duration_sec"> {
  const speed = 1 + params.tempo_pct / 100;
  return { bpm: track.bpm && Math.round(track.bpm * speed), duration_sec: track.duration_sec && Math.round(track.duration_sec / speed) };
}

function blankVariant(track: Track, type: VariantType, id: string, now: number, params: VariantParams = DEFAULT_PARAMS[type]): Variant {
  return {
    id, track_id: track.id, type, params: { ...params }, status: "queued", approval: "pending", isrc: variantIsrc(track, type),
    title_at_distributor: `${track.title} (${TITLES[type] ?? VARIANT_LABEL[type]})`, audio_key: `tracks/${track.id}/variants/${type}.wav`,
    ...measured(track, params), lufs: -14, created_at: iso(now),
  };
}

export function variantsOf(db: Db, trackId: string): Variant[] {
  getTrack(db, trackId);
  const order: VariantType[] = [...OFFICIAL_TYPES];
  return db.variants.filter((v) => v.track_id === trackId).sort((a, b) => order.indexOf(a.type) - order.indexOf(b.type));
}

export function clipsOf(db: Db, trackId: string): Clip[] {
  getTrack(db, trackId);
  return db.clips.filter((c) => c.track_id === trackId);
}

export function getVariant(db: Db, id: string): Variant {
  const v = db.variants.find((x) => x.id === id);
  if (!v) throw notFound("varianta", id);
  return v;
}

export function getClip(db: Db, id: string): Clip {
  const c = db.clips.find((x) => x.id === id);
  if (!c) throw notFound("clipul", id);
  return c;
}

function finishVariant(db: Db, id: string): void {
  const v = getVariant(db, id);
  const track = getTrack(db, v.track_id);
  Object.assign(v, {
    ...measured(track, v.params), status: "ready", lufs: -14, isrc: v.isrc ?? variantIsrc(track, v.type),
    audio_key: v.audio_key ?? `tracks/${track.id}/variants/${v.type}.wav`,
  });
}

function finishClip(db: Db, id: string): void {
  const c = getClip(db, id);
  const variant = getVariant(db, c.variant_id);
  Object.assign(c, {
    status: "ready", start_sec: c.start_sec || Math.round((variant.duration_sec ?? 192) * 0.25),
    video_key: `tracks/${c.track_id}/clips/${c.id}.mp4`, thumb_key: `tracks/${c.track_id}/clips/${c.id}.jpg`,
  });
}

function hooksFor(type: VariantType, langs: Lang[], turn: number): Hook[] {
  const { hooks } = COPY[type] ?? DEFAULT_COPY;
  return langs.map((lang) => ({ lang, text: hooks[turn % hooks.length]![lang] }));
}

function separationOf(db: Db, track: Track, now: number): Job {
  return db.runs.map((r) => r.job).find((j) => j.track_id === track.id && j.kind === "separate") ?? enqueue(db, "separate", track.id, track.id, now);
}

export function startVariants(db: Db, trackId: string, req: VariantsRequest, now: number): Job[] {
  const track = getTrack(db, trackId);
  const types = [...new Set(req.types ?? [])].filter((t) => t !== "original" && t !== "mashup");
  if (types.length === 0) throw new ApiProblem(422, "invalid", "Alege cel puțin o variantă.");
  const langs: Lang[] = req.hook_langs?.length ? req.hook_langs : ["ro", "en"];
  const jobs: Job[] = [];
  let previous = separationOf(db, track, now);
  types.forEach((type, i) => {
    const old = db.variants.find((v) => v.track_id === trackId && v.type === type);
    const variant = blankVariant(track, type, old?.id ?? newId(db, "var", now), now, { ...DEFAULT_PARAMS[type], ...req.params?.[type] });
    if (old) Object.assign(old, variant);
    else db.variants.push(variant);
    previous = enqueue(db, "variant", trackId, variant.id, now, { after: [previous], onDone: () => finishVariant(db, variant.id) });
    jobs.push(previous);
    // Ca în API: clipurile existente își păstrează textele și doar se randează din nou.
    const own = db.clips.filter((c) => c.variant_id === variant.id);
    own.forEach((c) => jobs.push(rerenderClip(db, c, now, [previous])));
    if (own.length > 0 || req.generate_clips === false) return;
    const copy = COPY[type] ?? DEFAULT_COPY;
    const id = newId(db, "clp", now);
    const footage = track.footage_keys[i % Math.max(1, track.footage_keys.length)];
    const provider = footage ? "artist" : "pexels";
    db.clips.push({
      id, track_id: trackId, variant_id: variant.id, template_style: copy.template, hooks: hooksFor(type, langs, 0), caption_cta: copy.caption,
      source: provider, source_file: footage?.split("/").at(-1) ?? null, license: { provider, author: null, url: null },
      start_sec: 0, duration_sec: 15, status: "queued", approval: "pending", video_key: null, thumb_key: null,
    });
    jobs.push(enqueue(db, "clip", trackId, id, now, { after: [previous], onDone: () => finishClip(db, id) }));
  });
  track.updated_at = iso(now);
  return jobs;
}

function rerenderClip(db: Db, clip: Clip, now: number, after: Job[] = []): Job {
  Object.assign(clip, { status: "queued", approval: "pending" });
  return enqueue(db, "clip", clip.track_id, clip.id, now, { after, onDone: () => finishClip(db, clip.id) });
}

/** Limitele din contract (VariantParams). */
const LIMITS: Record<keyof VariantParams, [number, number]> = { tempo_pct: [-30, 30], pitch_st: [-6, 6], reverb_mix_pct: [0, 100], bass_db: [0, 12] };

export function updateVariant(db: Db, id: string, body: VariantUpdate, now: number): Job {
  const variant = getVariant(db, id);
  for (const key of Object.keys(LIMITS) as (keyof VariantParams)[]) {
    const value = body.params?.[key] ?? 0;
    if (!(value >= LIMITS[key][0] && value <= LIMITS[key][1])) throw new ApiProblem(422, "invalid", `Câmpul „${key}” e în afara limitelor. Corectează-l și trimite din nou.`);
  }
  Object.assign(variant, { params: { ...DEFAULT_PARAMS.original, ...body.params }, status: "queued", approval: "pending" });
  const job = enqueue(db, "variant", variant.track_id, id, now, { onDone: () => finishVariant(db, id) });
  db.clips.filter((c) => c.variant_id === id).forEach((c) => rerenderClip(db, c, now, [job]));
  return job;
}

export function updateClip(db: Db, id: string, body: ClipUpdate, now: number): Clip {
  const clip = getClip(db, id);
  if (body.hooks?.some((h) => !h.text.trim() || h.text.length > 60)) throw new ApiProblem(422, "invalid", "Hook-ul are între 1 și 60 de caractere.");
  if ((body.caption_cta?.length ?? 0) > 120) throw new ApiProblem(422, "invalid", "Descrierea are cel mult 120 de caractere.");
  for (const key of ["hooks", "caption_cta", "template_style", "source"] as const) {
    if (body[key] != null) Object.assign(clip, { [key]: body[key] });
  }
  rerenderClip(db, clip, now);
  return clip;
}

export function newHooks(db: Db, id: string, now: number): Clip {
  const clip = getClip(db, id);
  const turn = (db.hookTurn.get(id) ?? 0) + 1;
  db.hookTurn.set(id, turn);
  clip.hooks = hooksFor(getVariant(db, clip.variant_id).type, clip.hooks.length ? clip.hooks.map((h) => h.lang) : ["ro"], turn);
  rerenderClip(db, clip, now);
  return clip;
}

/** Schimbă datele piesei și reface ISRC-ul și titlul de distribuitor ale variantelor. */
export function updateTrack(db: Db, id: string, body: TrackUpdate, now: number): Track {
  const track = getTrack(db, id);
  if (("title" in body && !body.title?.trim()) || ("artist" in body && !body.artist?.trim())) {
    throw new ApiProblem(422, "invalid", "Titlul și artistul nu pot rămâne goale.");
  }
  if (body.isrc && !ISRC.test(body.isrc)) {
    throw new ApiProblem(422, "invalid", "Câmpul „isrc” nu e valid. Corectează-l și trimite din nou.");
  }
  for (const key of ["title", "artist", "isrc", "released_on"] as const) {
    if (body[key] !== undefined) Object.assign(track, { [key]: body[key] });
  }
  track.updated_at = iso(now);
  for (const v of db.variants.filter((x) => x.track_id === id && x.type !== "original" && x.type !== "mashup")) {
    Object.assign(v, { isrc: variantIsrc(track, v.type), title_at_distributor: `${track.title} (${TITLES[v.type]})` });
  }
  return track;
}

/* ---------- aprobare ---------- */

export function requestApproval(db: Db, trackId: string, now: number): Approval {
  const track = getTrack(db, trackId);
  const variants = variantsOf(db, trackId).filter((v) => v.type !== "original" && v.status !== "failed");
  if (variants.length === 0) throw new ApiProblem(409, "no_variants", "Piesa nu are încă variante de aprobat. Generează variantele întâi.");
  const approval: Approval = {
    token: `apv_${crypto.randomUUID().replaceAll("-", "")}`, track_id: trackId, track_title: track.title, requested_by: "Manager label",
    items: variants.map((v) => ({ variant_id: v.id, variant_type: v.type, decision: v.approval, decided_at: null })),
    requested_at: iso(now), expires_at: iso(now + 7 * 86_400_000), submitted_at: null, signature: null, signer_key_id: null,
  };
  db.approvals.set(approval.token, approval);
  return approval;
}

export function currentApproval(db: Db, trackId: string): Approval {
  getTrack(db, trackId);
  const all = [...db.approvals.values()].reverse().filter((a) => a.track_id === trackId).sort((a, b) => b.requested_at.localeCompare(a.requested_at));
  if (!all[0]) throw new ApiProblem(404, "not_found", "Piesa nu are încă o cerere de aprobare. Apasă „Cere aprobarea”.");
  return all[0];
}

export function getApproval(db: Db, token: string): Approval {
  const approval = db.approvals.get(token);
  if (!approval) throw new ApiProblem(404, "not_found", "Linkul de aprobare nu există. Cere unul nou de la label.");
  return approval;
}

/** Ține loc de semnătură pe datele de test. Cea reală vine din packages/pqcrypto, prin API. */
function demoSignature(seed: string): string {
  let h = 2166136261;
  let out = "";
  for (let i = 0; i < 66; i++) {
    h = Math.imul(h ^ seed.charCodeAt(i % seed.length) ^ i, 16777619) >>> 0;
    out += String.fromCharCode(h & 0xff);
  }
  return btoa(out);
}

export function submitApproval(db: Db, token: string, body: ApprovalSubmit, now: number): Approval {
  const approval = getApproval(db, token);
  if (Date.parse(approval.expires_at) < now) throw new ApiProblem(410, "expired", "Linkul de aprobare a expirat. Cere unul nou de la label.");
  if (approval.submitted_at) throw new ApiProblem(409, "already_submitted", "Răspunsul a fost deja trimis și semnat. Pentru schimbări, cere un link nou.");
  if (!body.decisions?.length) throw new ApiProblem(422, "invalid", "Alege un răspuns pentru cel puțin o variantă.");
  const unknown = body.decisions.find((d) => !approval.items.some((i) => i.variant_id === d.variant_id));
  if (unknown) throw new ApiProblem(422, "unknown_variant", `Varianta „${unknown.variant_id}” nu face parte din această aprobare.`);
  for (const d of body.decisions) {
    Object.assign(approval.items.find((i) => i.variant_id === d.variant_id)!, { decision: d.decision, decided_at: iso(now) });
  }
  Object.assign(approval, {
    submitted_at: iso(now), signature: demoSignature(token + now + JSON.stringify(approval.items)), signer_key_id: "cheie-demo",
  });
  for (const item of approval.items) {
    // Fără răspuns acum: varianta rămâne cum era.
    if (!body.decisions.some((d) => d.variant_id === item.variant_id)) continue;
    db.variants.filter((v) => v.id === item.variant_id).forEach((v) => (v.approval = item.decision));
    db.clips.filter((c) => c.variant_id === item.variant_id).forEach((c) => (c.approval = item.decision));
  }
  return approval;
}

/* ---------- lansare ---------- */

export function getRelease(db: Db, trackId: string): Release {
  const stored = db.releases.get(trackId);
  const clips = clipsOf(db, trackId).filter((c) => c.status === "ready");
  const ready = variantsOf(db, trackId).filter((v) => v.type !== "original" && v.status === "ready" && v.isrc);
  // Artistul a spus nu: varianta nu pleacă la distribuitor.
  const rejected = ready.filter((v) => v.approval === "rejected").length;
  const items = ready.filter((v) => v.approval !== "rejected").map((v): Release["items"][number] => {
    const prev = stored?.items.find((i) => i.variant_id === v.id);
    return {
      variant_id: v.id, variant_type: v.type, title_at_distributor: v.title_at_distributor ?? VARIANT_LABEL[v.type], isrc: v.isrc!,
      content_id: prev?.content_id ?? v.type !== "acapella",
      canvas_clip_id: prev ? prev.canvas_clip_id : (clips.find((c) => c.variant_id === v.id)?.id ?? null), approval: v.approval,
    };
  });
  const n = items.length;
  const approved = items.filter((i) => i.approval === "approved").length;
  const unseen = unseenInPackage(db, trackId, items).length;
  const canvas = items.filter((i) => i.canvas_clip_id).length;
  const contentId = items.filter((i) => i.content_id).length;
  const signature = stored?.manifest_signature ?? null;
  const checklist: Release["checklist"] = [
    { key: "isrc", label: "ISRC pentru fiecare variantă", done: n > 0, detail: `${n} / ${n}` },
    { key: "canvas", label: "Spotify Canvas din clipuri", done: canvas > 0, detail: `${canvas} ${canvas === 1 ? "clip" : "clipuri"}` },
    { key: "content_id", label: "Content ID pornit", done: contentId > 0, detail: `${contentId} / ${n}` },
    { key: "approval", label: "Aprobarea artistului", done: n > 0 && approved === n && unseen === 0, detail: `${approved} / ${n}${rejected ? ` · ${rejected} ${rejected === 1 ? "respinsă" : "respinse"}, în afara pachetului` : ""}${unseen ? ` · ${unseen} ${unseen === 1 ? "clip nevăzut" : "clipuri nevăzute"} de artist` : ""}` },
    { key: "manifest", label: "Manifest semnat (ML-DSA)", done: Boolean(signature), detail: signature ? "semnat" : "după aprobare" },
  ];
  return {
    id: stored?.id ?? `rel_${trackId.replace("trk_", "")}`, track_id: trackId, items, release_date: stored?.release_date ?? null,
    release_time: stored?.release_time ?? null, distributor: stored?.distributor ?? null, checklist,
    status: stored?.status === "sent" ? "sent" : checklist.every((c) => c.done || c.key === "manifest") ? "ready" : "draft",
    manifest_signature: signature, package_key: stored?.package_key ?? null,
  };
}

export function updateRelease(db: Db, trackId: string, body: ReleaseUpdate): Release {
  const release = getRelease(db, trackId);
  // Rămân doar alegerile omului; restul se calculează la citire, altfel un clip gata mai târziu n-ar mai deveni Canvas.
  release.items = !body.items ? (db.releases.get(trackId)?.items ?? []) : body.items.map((i) => ({ ...i, content_id: i.content_id ?? true, canvas_clip_id: i.canvas_clip_id ?? null }));
  for (const key of ["release_date", "release_time", "distributor"] as const) {
    const value = body[key];
    if (value !== undefined) release[key] = value;
  }
  db.releases.set(trackId, release);
  return getRelease(db, trackId);
}

const unseenInPackage = (db: Db, trackId: string, items: Release["items"]) =>
  unseenClips(items.map((i) => ({ id: i.variant_id, approval: i.approval })), clipsOf(db, trackId));

export function exportRelease(db: Db, trackId: string, now: number): Job {
  const release = getRelease(db, trackId);
  if (release.items.length === 0 && !getTrack(db, trackId).isrc && variantsOf(db, trackId).some((v) => v.status === "ready")) {
    throw new ApiProblem(409, "missing_isrc", "Piesa nu are ISRC, deci variantele nu pot primi coduri. Adaugă ISRC-ul pe pagina de lansare.");
  }
  if (release.items.length === 0 && variantsOf(db, trackId).some((v) => v.status === "ready" && v.approval === "rejected")) {
    throw new ApiProblem(409, "all_rejected", "Artistul a respins toate variantele, deci pachetul ar fi gol. Regenerează variantele și cere din nou aprobarea.");
  }
  if (release.items.length === 0) throw new ApiProblem(409, "empty_release", "Nu există variante gata pentru lansare. Așteaptă să se termine randarea.");
  const waiting = release.items.filter((i) => i.approval !== "approved").length;
  if (waiting > 0) throw new ApiProblem(409, "not_approved", `${waiting} ${waiting === 1 ? "variantă așteaptă" : "variante așteaptă"} răspunsul artistului. Retrimite linkul de aprobare.`);
  const unseen = unseenInPackage(db, trackId, release.items).length;
  if (unseen > 0) {
    throw new ApiProblem(409, "not_approved", `${unseen} ${unseen === 1 ? "clip făcut sau editat după aprobare n-a fost văzut" : "clipuri făcute sau editate după aprobare n-au fost văzute"} de artist. Retrimite linkul de aprobare.`);
  }
  const signed: Release = { ...release, manifest_signature: demoSignature(release.id + now) };
  db.releases.set(trackId, signed);
  return enqueue(db, "release_export", trackId, release.id, now, {
    onDone: () => void (signed.package_key = `tracks/${trackId}/release/${release.id}.zip`),
  });
}

/* ---------- radar, mina de aur, mashup ---------- */

export function listRadar(db: Db, trackId: string | null, status: string | null): RadarVideo[] {
  return db.radar
    .filter((r) => (!trackId || r.track_id === trackId) && (!status || r.status === status))
    .sort((a, b) => b.found_at.localeCompare(a.found_at));
}

const ACTION_STATUS: Record<RadarAction, RadarStatus> = { claim: "claimed", partner: "partner", takedown: "takedown", ignore: "ignored" };

export function radarAction(db: Db, id: string, action: RadarAction): RadarVideo {
  const video = db.radar.find((r) => r.id === id);
  if (!video) throw notFound("videoul", id);
  if (!Object.hasOwn(ACTION_STATUS, action)) throw new ApiProblem(422, "invalid", "Acțiunea nu există.");
  video.status = ACTION_STATUS[action];
  return video;
}

const FINDS: { type: VariantType; title: (t: string) => string; channel: string }[] = [
  { type: "sped_up", title: (t) => `${t.toLowerCase()} (sped up) 🔥`, channel: "@speedup.romania" },
  { type: "slowed_reverb", title: (t) => `${t} – slowed + reverb (3am vibe)`, channel: "@noapte.lofi" },
  { type: "bass_boost", title: (t) => `${t.toUpperCase()} BASS BOOSTED`, channel: "@bassline.ro" },
  { type: "karaoke", title: (t) => `${t} karaoke (versuri)`, channel: "@karaoke.acasa" },
];

export function scanRadar(db: Db, trackId: string, now: number): Job {
  const track = getTrack(db, trackId);
  return enqueue(db, "radar_scan", trackId, trackId, now, {
    onDone: () => {
      const seen = db.radar.filter((r) => r.track_id === trackId).length;
      const find = FINDS[(seen + track.title.length) % FINDS.length]!;
      const n = db.radar.length + 1;
      const yt = `scan${String(n).padStart(7, "0")}`;
      db.radar.push({
        id: `rdr_scan_${n}`, track_id: trackId, youtube_id: yt, url: `https://www.youtube.com/watch?v=${yt}`, title: find.title(track.title), channel: find.channel,
        channel_subscribers: 8_000 + ((n * 7919) % 90_000), variant_type: find.type, match_pct: 78 + ((n * 37) % 21), views: 12_000 + ((n * 104_729) % 480_000), found_at: iso(Date.now()), status: "new", duration_sec: null, published_at: null, audio_pct: null, audio_speed: null, audio_pitch: null, audio_judge: null, has_clip: false,
      });
    },
  });
}

export function goldmine(db: Db): GoldmineItem[] {
  return [...db.goldmine].sort((a, b) => b.unofficial_views - a.unofficial_views);
}

export function mashupFits(db: Db, trackId: string): MashupFit[] {
  const a = getTrack(db, trackId);
  return db.tracks
    .filter((b) => b.id !== a.id)
    .map((b) => db.fits.find((f) => f.track_a_id === a.id && f.track_b_id === b.id) ?? mashupFit(a, b))
    .sort((x, y) => y.score_pct - x.score_pct);
}

export function createMashup(db: Db, req: MashupRequest, now: number): Job {
  if (req.track_a_id === req.track_b_id) throw new ApiProblem(422, "same_track", "Alege două piese diferite pentru mashup.");
  const a = getTrack(db, req.track_a_id);
  const b = getTrack(db, req.track_b_id);
  const id = newId(db, "var", now);
  db.variants.push({
    ...blankVariant(a, "mashup", id, now),
    title_at_distributor: `${a.title} x ${b.title} (Mashup)`,
    audio_key: `tracks/${a.id}/variants/mashup_${id}.wav`,
  });
  return enqueue(db, "mashup", a.id, id, now, { onDone: () => finishVariant(db, id) });
}
