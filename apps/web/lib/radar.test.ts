import { describe, expect, it } from "vitest";
import { unique, withoutDuplicates } from "./radar";
import type { GoldmineItem, RadarVideo } from "./types";

const video = (id: string, track_id: string, youtube_id: string, title: string, views: number): RadarVideo => ({
  id, track_id, youtube_id, url: "", title, channel: `@${id}`, channel_subscribers: null, variant_type: "sped_up", match_pct: 90, views, found_at: "2026-12-12T00:00:00Z", status: "new",
});
const titles: Record<string, string> = { a: "Noapte pe A2", b: "Strada Lipscani" };
const titleOf = (id: string) => titles[id];

describe("radar fără dubluri", () => {
  const videos = [video("1", "a", "yt1", "strada lipscani sped up", 100), video("2", "b", "yt1", "strada lipscani sped up", 100), video("3", "a", "yt2", "Noapte pe A2 sped up", 50)];

  it("păstrează videoul la piesa al cărei titlu apare", () => {
    expect(unique(videos, titleOf).map((v) => v.id).sort()).toEqual(["2", "3"]);
  });

  it("scade dublurile din Mina de aur", () => {
    const item: GoldmineItem = { track_id: "a", title: "Noapte pe A2", subtitle: "", unofficial_views: 150, trend_pct: 0, top_variant: "sped_up", official_variants: 0, videos_count: 2, channels_count: 2, demand: [{ variant_type: "sped_up", views: 150 }], content_id_claimed: false };
    const [out] = withoutDuplicates([item], videos, titleOf);
    expect(out).toMatchObject({ unofficial_views: 50, videos_count: 1, channels_count: 1, demand: [{ variant_type: "sped_up", views: 50 }] });
  });
});
