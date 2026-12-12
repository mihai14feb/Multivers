import { describe, expect, it } from "vitest";
import { growthOf } from "./growth";
import type { RadarVideo } from "./types";

const video = (id: string, published_at: string | null, views: number, audio_pct: number | null = 80, variant_type: RadarVideo["variant_type"] = "sped_up"): RadarVideo => ({
  id, track_id: "t", youtube_id: id, url: "", title: id, channel: id, channel_subscribers: null, variant_type, match_pct: 90, views, found_at: "2026-12-12T00:00:00Z", status: "new",
  duration_sec: null, published_at, audio_pct, audio_speed: null, audio_pitch: null, audio_judge: audio_pct == null ? null : "fingerprint", has_clip: false,
});

describe("growthOf", () => {
  const now = new Date("2026-12-12T00:00:00Z");

  it("adună vizualizările de azi după trimestrul în care a apărut fiecare variantă confirmată", () => {
    const g = growthOf([video("a", "2026-02-01T00:00:00Z", 100), video("b", "2026-08-01T00:00:00Z", 50), video("c", "2026-08-02T00:00:00Z", 999, 20)], now);
    expect(g.points).toEqual([
      { quarter: "2026 T1", views: 100, videos: 1 },
      { quarter: "2026 T2", views: 100, videos: 1 },
      { quarter: "2026 T3", views: 150, videos: 2 },
      { quarter: "2026 T4", views: 150, videos: 2 },
    ]);
    expect(g.recent).toEqual({ videos: 2, views: 150 });
  });

  it("nu inventează date: fără dată de publicare, videoul e doar numărat separat", () => {
    const g = growthOf([video("a", null, 100), video("b", "2025-12-31T00:00:00Z", 5, 80, "original")], now);
    expect(g.points).toEqual([]);
    expect(g.undated).toBe(1);
  });
});
