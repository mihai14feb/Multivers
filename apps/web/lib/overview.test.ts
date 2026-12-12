import { describe, expect, it } from "vitest";
import { daysFrom, heatStep, latestPlayable, overviewOf, variantToHear } from "./overview";
import type { RadarVideo, TrackListItem, Variant } from "./types";

const item = (id: string, updated_at: string, variants: TrackListItem["variants"], more: Partial<TrackListItem> = {}) =>
  ({ track: { id, updated_at }, variants, clips_count: 0, unofficial_count: 0, ...more }) as TrackListItem;
const ready = { type: "sped_up", status: "ready", approval: "approved" } as const;

describe("overviewOf", () => {
  it("numără variantele fără original și vizualizările nerevendicate", () => {
    const tracks = [
      item("a", "1", [{ type: "original", status: "ready", approval: "approved" }, ready, { ...ready, approval: "pending" }], { clips_count: 2, unofficial_count: 3 }),
      item("b", "2", [{ ...ready, status: "processing", approval: "pending" }], { unofficial_count: 1 }),
    ];
    // aceeași piesă: un video revendicat nu le ascunde pe celelalte
    const radar = [{ track_id: "a", views: 100, status: "new", variant_type: "sped_up" }, { track_id: "a", views: 9000, status: "new", variant_type: "original" }, { track_id: "a", views: 50, status: "claimed", variant_type: "sped_up" }, { track_id: "a", views: 7, status: "ignored", variant_type: "slowed_reverb" }] as RadarVideo[];
    expect(overviewOf(tracks, radar)).toEqual({ official: 3, approved: 1, pending: 1, clips: 2, unofficial: 4, lostViews: 100 });
    // odată ce radarul a ascultat ceva din piesă, intră doar confirmatele după sunet (de la 40 %) sau de al doilea ascultător
    const heard = [{ track_id: "a", views: 100, status: "new", variant_type: "sped_up", audio_pct: 83 }, { track_id: "a", views: 400, status: "new", variant_type: "slowed_reverb", audio_pct: 22 },
      { track_id: "a", views: 30, status: "new", variant_type: "bass_boost", audio_pct: 5, audio_judge: "listener" }, { track_id: "a", views: 5000, status: "new", variant_type: "sped_up", audio_pct: null }] as RadarVideo[];
    expect(overviewOf(tracks, heard).lostViews).toBe(130);
    expect(overviewOf(tracks, undefined).lostViews).toBeUndefined();
  });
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
