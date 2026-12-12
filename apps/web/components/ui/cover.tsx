import { coverFor } from "@/lib/covers";
import { initials } from "@/lib/format";
import type { Track } from "@/lib/types";
import { Equalizer } from "./readout";

interface CoverProps {
  track: Pick<Track, "title" | "id">;
  size?: "xs" | "sm" | "md" | "lg";
  playing?: boolean;
}

/** Coperta stilizată a piesei, cu inițialele titlului. „Noapte pe A2” e prescurtată „A2”, ca în design. */
export function Cover({ track, size = "sm", playing }: CoverProps) {
  const modifier = size === "md" || size === "lg" ? ` mv-art--${size}` : size === "xs" ? " mv-art--xs" : "";
  const code = /\b[A-ZĂÂÎȘȚ]\d+\b/.exec(track.title)?.[0];
  return (
    <span className={`mv-art mv-art--${coverFor(track.id)}${modifier}`} aria-hidden="true">
      {playing && <Equalizer />}
      <b>{code ?? initials(track.title)}</b>
    </span>
  );
}
