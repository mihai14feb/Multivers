import type { CSSProperties } from "react";
import { hash } from "@/lib/covers";
import type { RadarVideo } from "@/lib/types";

interface RadarDishProps {
  videos: RadarVideo[];
  selected: string | undefined;
  fresh?: string;
  scanning: boolean;
  onSelect: (id: string) => void;
}

/** Ecranul de radar: fiecare punct e un video. Cu cât se potrivește mai bine cu piesa, cu atât stă mai aproape de centru. */
export function RadarDish({ videos, selected, fresh, scanning, onSelect }: RadarDishProps) {
  const top = Math.max(1, ...videos.map((v) => v.views));
  return (
    <div className={`bt-dish${scanning ? " is-scanning" : ""}`}>
      <span className="bt-dish__sweep" aria-hidden="true" />
      {videos.map((v) => {
        const angle = ((hash(v.id) % 360) / 180) * Math.PI;
        // Puterea sub 1 desface punctele din centru, unde stau cele mai multe.
        const far = 9 + (1 - Math.max(0, Math.min(100, v.match_pct)) / 100) ** 0.6 * 36;
        return (
          <button
            key={v.id} type="button" className={`bt-dish__dot${v.status === "new" ? " is-new" : ""}${v.id === fresh ? " is-fresh" : ""}`} aria-pressed={v.id === selected} title={v.title} aria-label={`Arată videoul „${v.title}”`}
            style={{ left: `${50 + Math.cos(angle) * far}%`, top: `${50 + Math.sin(angle) * far}%`, "--turn": (((hash(v.id) % 360) + 90) % 360) / 360, "--s": `${Math.round(7 + 11 * Math.sqrt(v.views / top))}px` } as CSSProperties} onClick={() => onSelect(v.id)}
          />
        );
      })}
    </div>
  );
}
