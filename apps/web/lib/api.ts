import type {
  Approval, ApprovalSubmit, Clip, ClipUpdate, GoldmineItem, Job, JobEvent, MashupFit, MashupRequest, RadarAction, RadarVideo, Release,
  ReleaseUpdate, Track, TrackCreate, TrackListItem, TrackUpdate, Variant, VariantParams, VariantsRequest,
} from "./types";

/** Cu `NEXT_PUBLIC_API_URL` setat, cererile merg prin `/api` la FastAPI; fără el, la serverul de test. */
export const USES_MOCKS = !process.env.NEXT_PUBLIC_API_URL;
const BASE = USES_MOCKS ? "/mock-api" : "/api";
const enc = encodeURIComponent;

/** Răspunsul de la `/health`. Nu e în contract; vine din `apps/api/app/main.py`. */
export interface Health {
  ok: boolean;
  redis: boolean;
  claude: boolean;
  semnaturi_ml_dsa: boolean;
}

class RequestError extends Error {
  readonly status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(BASE + path, { cache: "no-store", ...init });
    // Next poate refolosi o conexiune pe care API-ul tocmai a închis-o și răspunde el cu 500, fără JSON.
    // Citirile le repetăm o dată. Cele care schimbă ceva, nu: poate au ajuns deja.
    if (res.status === 500 && !init?.method && !res.headers.get("content-type")?.includes("json")) res = await fetch(BASE + path, { cache: "no-store" });
  } catch {
    throw new Error("Nu ajungem la server. Verifică rețeaua și încearcă din nou.");
  }
  if (!res.ok) {
    const problem = (await res.json().catch(() => null)) as { message?: unknown } | null;
    throw new RequestError(res.status, typeof problem?.message === "string" ? problem.message : `Serverul a răspuns cu eroarea ${res.status}. Încearcă din nou.`);
  }
  return (await res.json()) as T;
}

function send<T>(method: "POST" | "PATCH", path: string, body?: unknown): Promise<T> {
  return request<T>(path, body === undefined ? { method } : { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
}

export const api = {
  health: () => request<Health>("/health"),
  tracks: () => request<TrackListItem[]>("/tracks"),
  track: (id: string) => request<Track>(`/tracks/${enc(id)}`),
  uploadTrack: (master: File, details: TrackCreate) => {
    const form = new FormData();
    form.set("master", master);
    form.set("title", details.title);
    form.set("artist", details.artist);
    if (details.isrc) form.set("isrc", details.isrc);
    if (details.released_on) form.set("released_on", details.released_on);
    return request<Track>("/tracks", { method: "POST", body: form });
  },
  uploadFootage: (trackId: string, files: File[]) => {
    const form = new FormData();
    files.forEach((f) => form.append("files", f));
    return request<Track>(`/tracks/${enc(trackId)}/footage`, { method: "POST", body: form });
  },
  updateTrack: (id: string, patch: TrackUpdate) => send<Track>("PATCH", `/tracks/${enc(id)}`, patch),
  jobs: (trackId: string) => request<Job[]>(`/tracks/${enc(trackId)}/jobs`),
  variants: (trackId: string) => request<Variant[]>(`/tracks/${enc(trackId)}/variants`),
  startVariants: (trackId: string, req: VariantsRequest) => send<Job[]>("POST", `/tracks/${enc(trackId)}/variants`, req),
  updateVariant: (id: string, params: VariantParams) => send<Job>("PATCH", `/variants/${enc(id)}`, { params }),
  clips: (trackId: string) => request<Clip[]>(`/tracks/${enc(trackId)}/clips`),
  updateClip: (id: string, patch: ClipUpdate) => send<Clip>("PATCH", `/clips/${enc(id)}`, patch),
  newHooks: (id: string) => send<Clip>("POST", `/clips/${enc(id)}/hooks`),
  requestApproval: (trackId: string) => send<Approval>("POST", `/tracks/${enc(trackId)}/approval`),
  /** Cea mai nouă cerere de aprobare a piesei; null dacă nu s-a cerut încă. */
  currentApproval: (trackId: string) =>
    request<Approval>(`/tracks/${enc(trackId)}/approval`).catch((e: unknown) => {
      if (e instanceof RequestError && e.status === 404) return null;
      throw e;
    }),
  approval: (token: string) => request<Approval>(`/approvals/${enc(token)}`),
  submitApproval: (token: string, body: ApprovalSubmit) => send<Approval>("POST", `/approvals/${enc(token)}`, body),
  radar: (trackId?: string) => request<RadarVideo[]>(trackId ? `/radar?track_id=${enc(trackId)}` : "/radar"),
  radarAction: (id: string, action: RadarAction) => send<RadarVideo>("POST", `/radar/${enc(id)}/action`, { action }),
  scanRadar: (trackId: string) => send<Job>("POST", `/tracks/${enc(trackId)}/radar/scan`),
  goldmine: () => request<GoldmineItem[]>("/goldmine"),
  mashupFits: (trackId: string) => request<MashupFit[]>(`/mashups/fits?track_a_id=${enc(trackId)}`),
  createMashup: (req: MashupRequest) => send<Job>("POST", "/mashups", req),
  release: (trackId: string) => request<Release>(`/tracks/${enc(trackId)}/release`),
  updateRelease: (trackId: string, patch: ReleaseUpdate) => send<Release>("PATCH", `/tracks/${enc(trackId)}/release`, patch),
  exportRelease: (trackId: string) => send<Job>("POST", `/tracks/${enc(trackId)}/release/export`),
};

/** Adresele fișierelor servite de API, gata de pus în `<audio>` și `<video>`. */
/** API-ul lasă fișierele 60 s în cache, sub aceeași adresă. După o randare nouă, `version` aduce fișierul nou, nu pe cel vechi. */
const versioned = (url: string, version?: string) => (version ? `${url}?v=${enc(version)}` : url);

export const fileUrl = {
  master: (trackId: string) => `${BASE}/tracks/${enc(trackId)}/master`,
  variant: (id: string, version?: string) => versioned(`${BASE}/variants/${enc(id)}/audio`, version),
  clip: (id: string, version?: string) => versioned(`${BASE}/clips/${enc(id)}/video`, version),
  clipThumb: (id: string, version?: string) => versioned(`${BASE}/clips/${enc(id)}/thumb`, version),
  /** Bucata de 30 s din video pe care a ascultat-o radarul. Există doar când `has_clip` e true. */
  radarClip: (id: string) => `${BASE}/radar/${enc(id)}/clip`,
  release: (trackId: string, version?: string) => versioned(`${BASE}/tracks/${enc(trackId)}/release/download`, version),
};

/** Progresul unui job, prin SSE. Întoarce funcția de oprire. */
export function watchJob(id: string, onEvent: (event: JobEvent) => void): () => void {
  const source = new EventSource(`${BASE}/jobs/${enc(id)}/events`);
  source.addEventListener("job", (e) => {
    const event = JSON.parse((e as MessageEvent<string>).data) as JobEvent;
    onEvent(event); // dacă fluxul cade, EventSource se reconectează singur, iar lista de job-uri se reîmprospătează oricum
    if (event.status === "done" || event.status === "failed") source.close();
  });
  return () => source.close();
}
