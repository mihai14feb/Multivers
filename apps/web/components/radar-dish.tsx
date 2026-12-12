import type { CSSProperties } from "react";
import { hash } from "@/lib/covers";
import { AUDIO_CONFIRMED_PCT, isConfirmed, soundPct } from "@/lib/radar";
import type { RadarVideo } from "@/lib/types";

interface RadarDishProps {
  videos: RadarVideo[];
  selected: string | undefined;
  scanning: boolean;
  onSelect: (id: string) => void;
}

/** Peste atâtea puncte, ecranul nu se mai citește. Au loc întâi confirmatele, apoi candidații cu cele mai multe vizualizări. */
const MAX_DOTS = 90;

/** Ecranul de radar, pentru ochi și mouse; cu tastatura, aceleași videouri se aleg din listă. Fiecare punct e un video, violet dacă e confirmat după sunet. Cu cât se potrivește mai bine cu piesa, cu atât stă mai aproape de centru; cu cât are mai multe vizualizări, cu atât e mai mare. */
/** Cele ascultate stau după sunet. Candidații, pe inelul de afară: potrivirea după titlu nu-i duce în centru. */
const closeness = (v: RadarVideo) => soundPct(v) ?? (isConfirmed(v) ? AUDIO_CONFIRMED_PCT : Math.max(0, Math.min(100, v.match_pct)) * 0.38);

export function RadarDish({ videos, selected, scanning, onSelect }: RadarDishProps) {
  const rank = (v: RadarVideo) => (v.status === "ignored" ? 2 : isConfirmed(v) ? 0 : 1);
  const dots = [...videos].sort((a, b) => rank(a) - rank(b) || b.views - a.views).slice(0, MAX_DOTS).reverse(); // confirmatele se desenează ultimele, deasupra
  const top = Math.max(1, ...dots.map((v) => v.views));
  return (
    <div className={`bt-dish${scanning ? " is-scanning" : ""}`}>
      <span className="bt-dish__sweep" aria-hidden="true" />
      {dots.map((v) => {
        const angle = ((hash(v.id) % 360) / 180) * Math.PI;
        // Puterea sub 1 desface punctele din centru, unde stau cele mai multe.
        const far = 9 + (1 - closeness(v) / 100) ** 0.6 * 36;
        return (
          <button
            key={v.id} type="button" tabIndex={-1} className={`bt-dish__dot${isConfirmed(v) ? " is-proof" : ""}${v.status === "new" ? " is-new" : ""}`} aria-pressed={v.id === selected} title={v.title} aria-label={`Arată videoul „${v.title}”`}
            style={{ left: `${50 + Math.cos(angle) * far}%`, top: `${50 + Math.sin(angle) * far}%`, "--turn": (((hash(v.id) % 360) + 90) % 360) / 360, "--dot": `${Math.round(6 + 8 * Math.sqrt(v.views / top))}px` } as CSSProperties} onClick={() => onSelect(v.id)}
          />
        );
      })}
    </div>
  );
}
