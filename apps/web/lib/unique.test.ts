import { describe, expect, it } from "vitest";
import { unique } from "./radar";
import type { RadarVideo } from "./types";

const video = (id: string, track_id: string, youtube_id: string, title: string, views: number): RadarVideo => ({
  id, track_id, youtube_id, url: "", title, channel: `@${id}`, channel_subscribers: null, variant_type: "sped_up", match_pct: 90, views, found_at: "2026-12-12T00:00:00Z", status: "new", duration_sec: null, published_at: null, audio_pct: null, audio_speed: null, audio_pitch: null, audio_judge: null, has_clip: false,
});
const titles: Record<string, string> = { a: "Noapte pe A2", b: "Strada Lipscani" };
const titleOf = (id: string) => titles[id];

describe("radar fără dubluri", () => {
  const videos = [video("1", "a", "yt1", "strada lipscani sped up", 100), video("2", "b", "yt1", "strada lipscani sped up", 100), video("3", "a", "yt2", "Noapte pe A2 sped up", 50)];

  it("păstrează videoul la piesa al cărei titlu apare", () => {
    expect(unique(videos, titleOf).map((v) => v.id).sort()).toEqual(["2", "3"]);
  });

});
