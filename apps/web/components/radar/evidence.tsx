import type { RadarVideo, Track } from "@/lib/types";
/** Loc ținut până vine panoul din iustin/radar-dovada. */
export function Evidence({ video }: { video: RadarVideo; track: Track | undefined }) {
  return <h2 className="mv-h2">{video.title}</h2>;
}
