/**
 * Audio de rezervă pentru demo: o piesă compusă din cod, cu voce și instrumental separate,
 * din care ies variante pe care chiar le auzi (tempo, reverb, bas, doar vocea).
 * Se folosește numai când API-ul nu are fișierul audio. Playerul o marchează ca „audio demo”.
 */
import { fileUrl, USES_MOCKS } from "./api";
import { hash } from "./covers";
import type { Track, Variant, VariantParams, VariantType } from "./types";
import { DEFAULT_PARAMS } from "./variants";
import { encodeWav } from "./wav";
import { PITCH } from "./harmony";

const RATE = 22_050;
/** Primul refren, ca fracțiune din piesă. */
const CHORUS_START = 0.235;
const CHORUS_END = 0.443;
const SCALE = { minor: [0, 2, 3, 5, 7, 8, 10], major: [0, 2, 4, 5, 7, 9, 11] };
/** Progresia pe 4 măsuri, ca trepte în gamă: i–iv–VI–v în minor, I–V–vi–IV în major. */
const CHORDS = { minor: [0, 3, 5, 4], major: [0, 4, 5, 3] };

export interface Song {
  bpm: number;
  key: string;
  durationSec: number;
  seed: number;
  /** Semitonuri peste tonalitatea piesei. */
  transpose: number;
}

export interface Stems {
  voice: Float32Array;
  backing: Float32Array;
  sampleRate: number;
}

/** Cât de prezent e fiecare strat la o fracțiune din piesă: intro, strofă, refren, strofă, refren, final. */
export function arrangement(at: number): { drums: number; bass: number; pad: number; voice: number } {
  if (at < 0.03) return { drums: 0, bass: 0, pad: 0.6, voice: 0 };
  if (at < 0.085) return { drums: 0.5, bass: 0.6, pad: 0.6, voice: 0.5 };
  if (at < CHORUS_START) return { drums: 0.45, bass: 0.5, pad: 0.6, voice: 0.6 };
  if (at < CHORUS_END) return { drums: 1, bass: 1, pad: 0.9, voice: 1 };
  if (at < 0.57) return { drums: 0.5, bass: 0.6, pad: 0.6, voice: 0.65 };
  if (at < 0.81) return { drums: 1, bass: 1, pad: 1, voice: 1 };
  if (at < 0.95) return { drums: 0.2, bass: 0.25, pad: 0.7, voice: 0.25 };
  return { drums: 0, bass: 0, pad: 0.6 * Math.max(0, (1 - at) / 0.05), voice: 0 };
}

/** Numere pseudoaleatoare repetabile (mulberry32): aceeași piesă sună mereu la fel. */
function seeded(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4_294_967_296;
  };
}

const hz = (midi: number) => 440 * 2 ** ((midi - 69) / 12);

/** Compune o buclă de 8 măsuri pe straturi, apoi o întinde pe toată piesa după aranjament. */
export function compose(song: Song): Stems {
  const [note = "Fa", modeName] = song.key.split(" ");
  const mode = modeName === "major" ? "major" : "minor";
  const root = 41 + (((PITCH[note] ?? 5) - 5 + 12) % 12) + song.transpose;
  const degree = (d: number) => SCALE[mode][((d % 7) + 7) % 7]! + 12 * Math.floor(d / 7);
  const rand = seeded(song.seed);

  const beat = 60 / song.bpm;
  const loopBeats = 32;
  const n = Math.floor(loopBeats * beat * RATE);
  const drums = new Float32Array(n);
  const bass = new Float32Array(n);
  const pad = new Float32Array(n);
  const voice = new Float32Array(n);

  const render = (target: Float32Array, startBeat: number, beats: number, fn: (t: number, dur: number) => number) => {
    const from = Math.floor(startBeat * beat * RATE);
    const dur = beats * beat;
    const length = Math.floor(dur * RATE);
    for (let i = 0; i < length; i++) target[(from + i) % n]! += fn(i / RATE, dur);
  };
  const TAU = Math.PI * 2;

  for (let b = 0; b < loopBeats; b++) {
    render(drums, b, 0.6, (t) => Math.sin(TAU * (48 * t + 5.5 * (1 - Math.exp(-t * 32)))) * Math.exp(-t * 11) * 0.95);
    if (b % 2 === 1) render(drums, b, 0.45, (t) => ((rand() * 2 - 1) * 0.5 + Math.sin(TAU * 190 * t) * 0.3) * Math.exp(-t * 21) * 0.6);
    for (const half of [0, 0.5]) {
      let prev = 0;
      render(drums, b + half, 0.2, (t) => {
        const noise = rand() * 2 - 1;
        const high = noise - prev;
        prev = noise;
        return high * Math.exp(-t * 60) * (half ? 0.17 : 0.09);
      });
    }
  }
  for (let bar = 0; bar < 8; bar++) {
    const chord = CHORDS[mode][bar % 4]!;
    for (const [at, len] of [[0, 0.75], [1, 0.5], [1.5, 0.5], [2.5, 0.75], [3.5, 0.5]] as const) {
      const f = hz(root - 12 + degree(chord));
      render(bass, bar * 4 + at, len, (t, d) => {
        const env = Math.min(1, t * 200) * Math.min(1, (d - t) * 40);
        return (Math.sin(TAU * f * t) + 0.35 * Math.sin(TAU * 2 * f * t) + 0.15 * Math.sin(TAU * 3 * f * t)) * env * 0.42;
      });
    }
    for (const [i, third] of [0, 2, 4, 7].entries()) {
      const f = hz(root + 12 + degree(chord + third));
      const detune = 1.003 + i * 0.0007;
      render(pad, bar * 4, 4, (t, d) => {
        const env = Math.min(1, t * 6) * Math.min(1, (d - t) * 6);
        return (Math.sin(TAU * f * t) + Math.sin(TAU * f * detune * t) + 0.3 * Math.sin(TAU * 2 * f * t)) * env * 0.055;
      });
    }
  }
  // Melodia vocii: sinteză cu formanți („a”, „o”, „e”), vibrato și consoane scurte la început de notă.
  const vowels = [[800, 1150], [500, 900], [480, 1750]] as const;
  const melody = [4, 4, 5, 4, 2, 0, 2, 4, 7, 6, 4, 2, 4, 2, 1, 0];
  const rhythm = [0.5, 0.5, 1, 0.5, 0.5, 1, 0.75, 1.75, 0.5, 0.5, 1, 0.5, 0.5, 1, 0.75, 2.25];
  for (const phrase of [0, 16]) {
    let at = phrase + 0.5;
    melody.forEach((d, i) => {
      const variation = phrase && i > 9 ? (i % 2 ? 1 : -1) : 0;
      const f = hz(root + 24 + degree(d + variation));
      const [f1, f2] = vowels[(i + phrase / 16) % 3]!;
      const len = rhythm[i]!;
      const partials = Array.from({ length: 12 }, (_, k) => {
        const ph = f * (k + 1);
        return ph > RATE / 2.2 ? 0 : (Math.exp(-(((ph - f1) / 260) ** 2)) + 0.6 * Math.exp(-(((ph - f2) / 320) ** 2)) + 0.1) / (k + 1) ** 0.35;
      });
      render(voice, at, len * 0.96, (t, dur) => {
        const env = Math.min(1, t * 28) * Math.min(1, (dur - t) * 14);
        const vib = Math.min(1, t * 3) * 0.013 * Math.sin(TAU * 5.4 * t);
        const breath = (rand() * 2 - 1) * 0.16 * Math.exp(-t * 45);
        let s = 0;
        for (let k = 0; k < 12; k++) if (partials[k]) s += partials[k]! * Math.sin(TAU * f * (k + 1) * t + vib * (k + 1) * 6);
        return (s * 0.2 + breath) * env;
      });
      at += len;
    });
  }

  const total = Math.floor(song.durationSec * RATE);
  const outVoice = new Float32Array(total);
  const outBacking = new Float32Array(total);
  const gain = { drums: 0, bass: 0, pad: 0, voice: 0 };
  for (let i = 0; i < total; i++) {
    if (i % 64 === 0) {
      const want = arrangement(i / total);
      for (const k of ["drums", "bass", "pad", "voice"] as const) gain[k] += (want[k] - gain[k]) * 0.02;
    }
    const j = i % n;
    outVoice[i] = voice[j]! * gain.voice * 0.85;
    outBacking[i] = drums[j]! * gain.drums * 0.6 + bass[j]! * gain.bass * 0.8 + pad[j]! * gain.pad;
  }
  return { voice: outVoice, backing: outBacking, sampleRate: RATE };
}

/** Ce straturi intră în fiecare variantă. */
export function mixFor(type: VariantType, stems: Stems): Float32Array {
  if (type === "acapella") return stems.voice;
  if (type === "karaoke") return stems.backing;
  return stems.voice.map((v, i) => Math.tanh((v + stems.backing[i]!) * 0.95));
}

/** Reverb, bass boost și schimbare de viteză, cu Web Audio. */
async function applyEffects(source: AudioBuffer, params: VariantParams, rate: number): Promise<AudioBuffer> {
  const wet = params.reverb_mix_pct / 100;
  const channels = wet > 0 ? 2 : source.numberOfChannels;
  const length = Math.ceil((source.duration / rate) * source.sampleRate);
  const ctx = new OfflineAudioContext(channels, length, source.sampleRate);
  const player = ctx.createBufferSource();
  player.buffer = source;
  player.playbackRate.value = rate;
  let node: AudioNode = player;
  if (params.bass_db > 0) {
    const shelf = ctx.createBiquadFilter();
    shelf.type = "lowshelf";
    shelf.frequency.value = 120;
    shelf.gain.value = params.bass_db;
    node = node.connect(shelf);
  }
  const out = ctx.createGain();
  out.gain.value = 10 ** (-params.bass_db / 2 / 20);
  if (wet > 0) {
    const impulse = ctx.createBuffer(2, Math.floor(2.8 * source.sampleRate), source.sampleRate);
    for (let c = 0; c < 2; c++) {
      const rand = seeded(7 + c);
      const data = impulse.getChannelData(c);
      for (let i = 0; i < data.length; i++) data[i] = (rand() * 2 - 1) * (1 - i / data.length) ** 2.6;
    }
    const reverb = ctx.createConvolver();
    reverb.buffer = impulse;
    const send = ctx.createGain();
    send.gain.value = wet * 1.3;
    node.connect(reverb).connect(send).connect(out);
    const dry = ctx.createGain();
    dry.gain.value = 1 - wet * 0.6;
    node.connect(dry).connect(out);
  } else {
    node.connect(out);
  }
  out.connect(ctx.destination);
  player.start();
  return ctx.startRendering();
}

function toBuffer(data: Float32Array, sampleRate: number): AudioBuffer {
  const buffer = new AudioBuffer({ length: data.length, numberOfChannels: 1, sampleRate });
  buffer.getChannelData(0).set(data);
  return buffer;
}

function toUrl(buffer: AudioBuffer): string {
  const channels = Array.from({ length: buffer.numberOfChannels }, (_, c) => buffer.getChannelData(c));
  return URL.createObjectURL(encodeWav(channels, buffer.sampleRate));
}

/** Masterele încărcate în sesiunea asta: din ele facem previzualizări reale până vine audio-ul de la worker. */
const uploaded = new Map<string, File>();

export function rememberUpload(trackId: string, file: File): void {
  uploaded.set(trackId, file);
}

/** Din masterul încărcat putem face local doar viteza, reverbul și basul. Separarea vocii cere worker-ul. */
const LOCAL_FROM_UPLOAD: VariantType[] = ["original", "sped_up", "slowed_reverb", "bass_boost"];

export type AudioKind = "worker" | "upload" | "demo";
export interface AudioSource {
  url: string;
  kind: AudioKind;
}

const cache = new Map<string, Promise<AudioSource>>();
const MAX_CACHED = 10;

function remember(key: string, make: () => Promise<AudioSource>): Promise<AudioSource> {
  const hit = cache.get(key);
  if (hit) {
    cache.delete(key);
    cache.set(key, hit);
    return hit;
  }
  const fresh = make();
  const forget = () => void (cache.get(key) === fresh && cache.delete(key));
  cache.set(key, fresh);
  // Cu API-ul real, demo-ul ține locul unui fișier care încă nu există: data viitoare îl cerem din nou.
  fresh.then((s) => void (!USES_MOCKS && s.kind !== "worker" && forget()), forget);
  if (cache.size > MAX_CACHED) {
    const [oldest, promise] = cache.entries().next().value!;
    cache.delete(oldest);
    void promise.then((s) => URL.revokeObjectURL(s.url)).catch(() => undefined);
  }
  return fresh;
}

async function download(url: string): Promise<AudioSource | null> {
  // Adresa rămâne aceeași după ce muți un reglaj; din cache ar veni varianta veche.
  const res = await fetch(url, { cache: "no-store" }).catch(() => null);
  return res?.ok ? { url: URL.createObjectURL(await res.blob()), kind: "worker" } : null;
}

/** Cât timp piesa nu e analizată, demo-ul pornește de la valorile piesei de probă. */
const songOf = (track: Track, transpose: number): Song => ({
  bpm: track.bpm ?? 128, key: track.key ?? "Fa minor", durationSec: track.duration_sec ?? 192, seed: hash(track.id), transpose,
});

/** Audio-ul unei variante. Fără variantă, e originalul: masterul piesei. */
export function variantAudio(track: Track, variant: Variant | null): Promise<AudioSource> {
  const type = variant?.type ?? "original";
  const params = variant?.params ?? DEFAULT_PARAMS.original;
  const key = [track.id, variant?.id ?? "master", variant?.status, ...Object.values(params)].join("|");
  return remember(key, async () => {
    if (!USES_MOCKS) {
      const real = await download(variant ? fileUrl.variant(variant.id) : fileUrl.master(track.id));
      if (real) return real;
    }
    const rate = 1 + params.tempo_pct / 100;
    const file = uploaded.get(track.id);
    if (file && LOCAL_FROM_UPLOAD.includes(type)) {
      if (type === "original") return { url: URL.createObjectURL(file), kind: "upload" };
      const decoded = await new OfflineAudioContext(1, 1, 44_100).decodeAudioData(await file.arrayBuffer());
      return { url: toUrl(await applyEffects(decoded, params, rate)), kind: "upload" };
    }
    // Lasă interfața să deseneze starea de încărcare înainte de calculul sincron.
    await new Promise((r) => setTimeout(r, 30));
    // Viteza ridică și înălțimea; compunem mai jos exact cu diferența, ca să iasă înălțimea cerută.
    const song = songOf(track, params.pitch_st - 12 * Math.log2(rate));
    // După schimbarea vitezei, piesa trebuie să dureze cât spune contractul.
    const stems = compose({ ...song, durationSec: (variant?.duration_sec ?? song.durationSec / rate) * rate });
    const dry = toBuffer(mixFor(type, stems), RATE);
    const untouched = rate === 1 && params.reverb_mix_pct === 0 && params.bass_db === 0;
    return { url: toUrl(untouched ? dry : await applyEffects(dry, params, rate)), kind: "demo" };
  });
}

/**
 * Varianta pentru telefonul artistului: adresa fișierului, nu fișierul întreg. Un WAV are zeci de MB; așa pornește din primele bucăți
 * și nu umple memoria. Dacă fișierul lipsește, rămâne calea obișnuită.
 */
export async function variantStream(track: Track, variant: Variant): Promise<AudioSource> {
  if (!USES_MOCKS) {
    const probe = await fetch(fileUrl.variant(variant.id), { cache: "no-store", headers: { Range: "bytes=0-0" } }).catch(() => null);
    if (probe?.ok) return { url: fileUrl.variant(variant.id, Date.now().toString(36)), kind: "worker" };
  }
  return variantAudio(track, variant);
}

/** Tranziția din mashup: întâi piesa A, apoi vocea A peste instrumentalul B, adus la tempo-ul lui A. */
export function mashupPreview(a: Track, b: Track, opts: { startSec: number; transitionSec: number }): Promise<AudioSource> {
  return remember(["mashup", a.id, b.id, opts.startSec, opts.transitionSec].join("|"), async () => {
    await new Promise((r) => setTimeout(r, 30));
    const one = compose(songOf(a, 0));
    const two = compose({ ...songOf(a, 0), key: b.key ?? "Fa minor", seed: hash(b.id) });
    const lead = 6;
    const from = Math.max(0, opts.startSec - lead);
    const total = Math.floor((lead + opts.transitionSec + 10) * RATE);
    const offset = Math.floor(from * RATE);
    const out = new Float32Array(total);
    for (let i = 0; i < total; i++) {
      const t = from + i / RATE;
      const x = Math.max(0, Math.min(1, (t - opts.startSec) / opts.transitionSec));
      const j = (offset + i) % one.voice.length;
      out[i] = Math.tanh(one.voice[j]! + one.backing[j]! * Math.cos((x * Math.PI) / 2) + two.backing[j]! * Math.sin((x * Math.PI) / 2));
    }
    return { url: toUrl(toBuffer(out, RATE)), kind: "demo" };
  });
}

/** Masterul piesei demo, ca fișier WAV, ca să poți arăta încărcarea fără un fișier pe laptop. */
export async function demoMaster(): Promise<File> {
  await new Promise((r) => setTimeout(r, 30));
  const stems = compose({ bpm: 128, key: "Fa minor", durationSec: 192, seed: hash("trk_noapte"), transpose: 0 });
  const ctx = new OfflineAudioContext(1, 192 * 44_100, 44_100);
  const player = ctx.createBufferSource();
  player.buffer = toBuffer(mixFor("original", stems), RATE);
  player.connect(ctx.destination);
  player.start();
  const rendered = await ctx.startRendering();
  return new File([encodeWav([rendered.getChannelData(0)], 44_100)], "noapte-pe-a2_master.wav", { type: "audio/wav" });
}
