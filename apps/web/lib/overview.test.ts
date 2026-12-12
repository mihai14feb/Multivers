import { describe, expect, it } from "vitest";
import { formatCompact } from "./format";
import { catalogSummary, compactPlural, daysFrom, demandByTrack, heatStep, latestPlayable, missingTypes, openReuploads, overviewOf, variantToHear, viewsWord } from "./overview";
import type { RadarVideo, TrackListItem, Variant } from "./types";

const item = (id: string, updated_at: string, variants: TrackListItem["variants"], more: Partial<TrackListItem> = {}) =>
  ({ track: { id, updated_at }, variants, clips_count: 0, unofficial_count: 0, ...more }) as TrackListItem;
const ready = { type: "sped_up", status: "ready", approval: "approved" } as const;

const video = (track_id: string, views: number, audio_pct: number | null, more: Partial<RadarVideo> = {}) =>
  ({ youtube_id: `${track_id}-${views}`, track_id, views, audio_pct, match_pct: 80, status: "new", variant_type: "sped_up", channel: `canal ${views}`, ...more }) as RadarVideo;

describe("overviewOf", () => {
  const tracks = [
    item("a", "1", [{ type: "original", status: "ready", approval: "approved" }, ready, { ...ready, approval: "pending" }], { clips_count: 2 }),
    item("b", "2", [{ ...ready, status: "processing", approval: "pending" }]),
  ];
  it("numără variantele fără original și doar vizualizările confirmate după sunet, nerevendicate", () => {
    const radar = [
      video("a", 100, 83), video("a", 10, 40), video("a", 30, 5, { audio_judge: "listener" }),
      video("a", 9000, 90, { variant_type: "original" }), video("a", 50, 90, { status: "claimed" }), video("a", 7, 90, { status: "ignored" }), // nu intră
      video("a", 400, 39.9), video("a", 5000, null), video("b", 800, null), // candidați; la „b” radarul n-a ascultat nimic
    ];
    expect(overviewOf(tracks, radar)).toEqual({ official: 3, approved: 1, pending: 1, clips: 2, confirmed: 3, lostViews: 140, reuploads: 1, reuploadViews: 9000, unheard: 2 });
  });
  it("numără separat reîncărcările originalului confirmate și deduplică pe tot catalogul", () => {
    const radar = [
      video("a", 500, 92, { variant_type: "original", youtube_id: "copy1" }),
      video("b", 500, 92, { variant_type: "original", youtube_id: "copy1" }),
      video("b", 200, 88, { variant_type: "original", status: "claimed", youtube_id: "copy2" }),
      video("c", 300, 75, { variant_type: "sped_up", youtube_id: "var1" }),
      video("c", 900, null, { variant_type: "slowed_reverb", youtube_id: "cand1" }),
    ];
    expect(openReuploads(radar)).toHaveLength(2);
    expect(overviewOf(tracks, radar)).toMatchObject({ confirmed: 1, lostViews: 300, reuploads: 1, reuploadViews: 500, unheard: 1 });
    expect(catalogSummary(radar)).toMatchObject({
      variants: { videos: 1, views: 300, channels: 1 },
      reuploads: { videos: 2, views: 700 },
      unheard: 1,
    });
  });
  it("același video, găsit la două piese, se numără o dată", () => {
    const twice = [video("a", 100, 83, { youtube_id: "x" }), video("b", 100, null, { youtube_id: "x" })];
    expect(overviewOf(tracks, twice)).toMatchObject({ confirmed: 1, lostViews: 100, unheard: 0 });
  });
  it("cât se încarcă radarul, cifrele lipsesc, nu sunt zero", () => {
    expect(overviewOf(tracks, undefined)).toMatchObject({ confirmed: undefined, lostViews: undefined, reuploads: undefined, reuploadViews: undefined, unheard: undefined });
    expect(overviewOf(tracks, [])).toMatchObject({ confirmed: 0, lostViews: 0, reuploads: 0, reuploadViews: 0, unheard: 0 });
  });
  it("datele mai vechi, fără dovadă, sunt candidați", () => {
    const { audio_pct: _, ...old } = video("a", 100, null);
    expect(overviewOf(tracks, [old as RadarVideo])).toMatchObject({ confirmed: 0, lostViews: 0, unheard: 1 });
  });
});

describe("demandByTrack", () => {
  const tracks = [item("gol", "1", []), item("candidați", "1", []), item("mic", "1", [ready]), item("mare", "1", [])];
  const radar = [
    video("candidați", 9_000_000, null), video("candidați", 9_000_000, 20), video("mic", 50, 80), video("mic", 5, 80, { variant_type: "mashup" }),
    video("mare", 100, 80, { variant_type: "bass_boost" }), video("mare", 300, 80, { variant_type: "slowed_reverb" }), video("mare", 70_000, 95, { variant_type: "original" }), video("mare", 1, 80, { status: "ignored" }),
  ];
  const items = demandByTrack(tracks, radar);
  it("pune piesele cerute întâi, iar candidații nu le urcă în listă", () => {
    expect(items.map((t) => t.track.id)).toEqual(["mare", "mic", "candidați"]);
    expect(items.map((t) => t.summary.variants.views)).toEqual([400, 55, 0]);
  });
  it("desparte reîncărcările și candidații și lasă afară ignoratele", () => {
    expect(items[0]).toMatchObject({ videos: { length: 3 }, summary: { variants: { videos: 2 }, reuploads: { videos: 1 }, candidates: { videos: 0 }, unheard: 0 } });
    expect(items[2]).toMatchObject({ demand: [], summary: { candidates: { videos: 2 }, unheard: 1 } });
  });
  it("propune doar ce se cere, se poate genera și nu există", () => {
    expect(items.map(missingTypes)).toEqual([["slowed_reverb", "bass_boost"], [], []]);
  });
});

it("cuvântul de lângă cifră, după pluralul românesc", () => {
  expect([1, 12, 366, 2140, 2_140_882].map((n) => compactPlural(n, "abonat", "abonați"))).toEqual(["1 abonat", "12 abonați", "366 de abonați", `${formatCompact(2140)} de abonați`, `${formatCompact(2_140_882)} de abonați`]);
  expect([0, 1, 12, 366, 2_140_882].map(viewsWord)).toEqual(["vizualizări", "vizualizare", "vizualizări", "de vizualizări", "de vizualizări"]);
});

describe("cardul erou", () => {
  it("alege ultima piesă care are ceva de ascultat", () => {
    const tracks = [item("a", "2026-12-01", [ready]), item("b", "2026-12-03", [{ ...ready, status: "queued" }]), item("c", "2026-12-02", [ready])];
    expect(latestPlayable(tracks)?.track.id).toBe("c");
    expect(latestPlayable([])).toBeUndefined();
  });
  it("preferă varianta care așteaptă artistul", () => {
    const v = (id: string, approval: string, created_at: string) => ({ id, type: "sped_up", status: "ready", approval, created_at }) as Variant;
    expect(variantToHear([v("nou", "approved", "3"), v("astept", "pending", "1")])?.id).toBe("astept");
    expect(variantToHear([v("vechi", "approved", "1"), v("nou", "approved", "3")])?.id).toBe("nou");
  });
});

it("treptele hărții", () => {
  expect([0, 1, 26, 75, 100].map((v) => heatStep(v, 100))).toEqual([0, 1, 2, 3, 4]);
});

it("zilele trec peste sfârșitul lunii", () => {
  expect(daysFrom(new Date(2026, 11, 30), 3).map((d) => d.iso)).toEqual(["2026-12-30", "2026-12-31", "2027-01-01"]);
  expect(daysFrom(new Date(2026, 11, 12), 1)[0]).toMatchObject({ day: 12, weekday: "Sâm" });
});
