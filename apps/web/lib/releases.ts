import { api } from "./api";
import type { Release, TrackListItem } from "./types";

export interface TrackRelease {
  track: TrackListItem["track"];
  release: Release;
}

/** Contractul nu are o listă de pachete, deci o compunem din pachetul fiecărei piese care are variante gata. */
export async function loadReleases(): Promise<TrackRelease[]> {
  const tracks = (await api.tracks()).filter((t) => t.variants.some((v) => v.status === "ready"));
  const rows = await Promise.all(tracks.map(async ({ track }) => ({ track, release: await api.release(track.id) })));
  return rows.filter((r) => r.release.items.length > 0).sort((a, b) => (a.release.release_date ?? "9999").localeCompare(b.release.release_date ?? "9999"));
}
