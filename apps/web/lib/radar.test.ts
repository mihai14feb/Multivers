import { describe, expect, it } from "vitest";
import { counted, demandOf, filterVideos, forEachVideo, pitchWords, proofOf, proofText, speedWords, summaryOf, topChannels, uniqueVideos, type RadarFilter } from "./radar";
import type { RadarVideo } from "./types";

const video = (id: string, patch: Partial<RadarVideo> = {}): RadarVideo => ({
  id, track_id: "t", youtube_id: id, url: `https://www.youtube.com/watch?v=${id}`, title: `Piesa ${id}`, channel: `canal ${id}`, channel_subscribers: null,
  variant_type: "sped_up", match_pct: 80, views: 100, found_at: "2026-12-12T10:00:00Z", status: "new",
  duration_sec: null, published_at: null, audio_pct: null, audio_speed: null, audio_pitch: null, audio_judge: null, has_clip: false, ...patch,
});
const all: RadarFilter = { text: "", state: "all", type: "all", proof: "all", sort: "views" };
const ids = (list: RadarVideo[]) => list.map((v) => v.id).join("");

describe("dovada", () => {
  it("40 confirmă, sub 10 nu mai seamănă, gol înseamnă neascultat", () => {
    expect([null, undefined, 0, 9.9, 10, 39.9, 40, 100].map((audio_pct) => proofOf({ audio_pct } as RadarVideo)))
      .toEqual(["unheard", "unheard", "different", "different", "weak", "weak", "confirmed", "confirmed"]);
    expect(proofOf({ audio_pct: 5, audio_judge: "listener" })).toBe("confirmed"); // omul sau modelul care l-a ascultat are ultimul cuvânt
  });
  it("spune viteza și înălțimea în cuvinte, doar când sunt măsurate", () => {
    expect([1.25, 0.8, 1.004, null].map(speedWords)).toEqual(["cu 25 % mai repede", "cu 20 % mai încet", "la viteza originalului", null]);
    expect([1.26, 0.9439, 1.0, undefined].map(pitchWords)).toEqual(["cu 4 semitonuri mai sus", "cu un semiton mai jos", "pe tonul originalului", null]);
    expect(proofText(video("a", { audio_pct: 90, audio_speed: 1.25 }))).toBe("Confirmat după sunet · cu 25 % mai repede");
    expect(proofText(video("a", { audio_pct: 90 }))).toBe("Confirmat după sunet");
    expect(proofText(video("a", { audio_pct: 20, audio_speed: 1.25 }))).toBe("Seamănă puțin");
    expect(proofText(video("a"))).toBe("Candidat, neascultat încă");
  });
});

describe("cifrele", () => {
  const list = [
    video("a", { audio_pct: 90, views: 10, channel: "x" }), video("b", { audio_pct: 50, views: 30, channel: "x", variant_type: "karaoke" }),
    video("c", { audio_pct: 60, views: 25, channel: "y", status: "claimed" }), video("d", { audio_pct: 95, views: 900, variant_type: "original" }),
    video("e", { views: 5000 }), video("f", { audio_pct: 30, views: 7000 }), video("g", { audio_pct: 99, views: 8000, status: "ignored" }),
  ];
  it("numără doar variantele confirmate; originalul și candidații stau separat, ignoratele nicăieri", () => {
    expect(summaryOf(list)).toEqual({
      variants: { videos: 3, views: 65, channels: 2 }, reuploads: { videos: 1, views: 900, channels: 1 },
      candidates: { videos: 1, views: 5000, channels: 1 }, unproven: { videos: 1, views: 7000, channels: 1 },
    });
  });
  it("împarte cererea pe tipuri și pe canale", () => {
    expect(demandOf(list)).toEqual([{ type: "sped_up", videos: 2, views: 35, channels: 2 }, { type: "karaoke", videos: 1, views: 30, channels: 1 }]);
    expect(topChannels(list, 1)).toEqual([{ channel: "x", subscribers: null, videos: 2, views: 40 }]);
    expect(demandOf([])).toEqual([]);
  });
  it("counted ia toate variantele doar la piesele din care radarul n-a ascultat nimic", () => {
    const other = [video("x", { track_id: "u" }), video("y", { track_id: "u", variant_type: "original" })];
    expect(ids(counted([...list, ...other]))).toBe("abcgx");
  });
  it("același video, găsit la două piese, se numără o dată: unde e confirmat", () => {
    const twice = [video("a", { match_pct: 99 }), video("b", { youtube_id: "a", track_id: "u", match_pct: 60, audio_pct: 70 }), video("c")];
    expect(ids(uniqueVideos(twice))).toBe("bc");
  });
});

describe("filterVideos", () => {
  const list = [
    video("a", { views: 1, match_pct: 90, title: "Vară fără tine", published_at: "2022-01-01T00:00:00Z" }),
    video("b", { views: 3, match_pct: 70, audio_pct: 80, variant_type: "karaoke", published_at: "2024-01-01T00:00:00Z" }),
    video("c", { views: 2, match_pct: 80, audio_pct: 20, status: "claimed", channel: "Zen - Kun" }),
  ];
  it("sortează după vizualizări, potrivire și data urcării", () => {
    expect((["views", "match", "date"] as const).map((sort) => ids(filterVideos(list, { ...all, sort })))).toEqual(["bca", "acb", "cba"]);
    expect(ids(list)).toBe("abc"); // lista primită rămâne cum era
  });
  it("filtrează după stare, tip, dovadă și text fără diacritice", () => {
    expect(ids(filterVideos(list, { ...all, state: "new" }))).toBe("ba");
    expect(ids(filterVideos(list, { ...all, state: "handled" }))).toBe("c");
    expect(ids(filterVideos(list, { ...all, type: "karaoke" }))).toBe("b");
    expect((["confirmed", "candidate", "unproven"] as const).map((proof) => ids(filterVideos(list, { ...all, proof })))).toEqual(["b", "a", "c"]);
    expect(ids(filterVideos(list, { ...all, text: "fara VARA" }))).toBe("a");
    expect(ids(filterVideos(list, { ...all, text: "kun" }))).toBe("c");
  });
});

it("forEachVideo trece prin toate, chiar dacă una pică, fără să depășească limita", async () => {
  let now = 0;
  let most = 0;
  const got: string[] = [];
  const result = await forEachVideo("abcdefgh".split("").map((id) => video(id)), async (v) => {
    most = Math.max(most, ++now);
    await new Promise((r) => setTimeout(r, 2));
    now -= 1;
    if (v.id === "c") throw new Error("picat");
    return v.id;
  }, (id) => got.push(id), 3);
  expect(result).toEqual({ done: 7, failed: 1 });
  expect(got.sort().join("")).toBe("abdefgh");
  expect(most).toBe(3);
});
