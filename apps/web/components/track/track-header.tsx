"use client";

import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { Cover } from "@/components/ui/cover";
import { Tabs } from "@/components/ui/tabs";
import { formatTime } from "@/lib/format";
import { useTrack } from "./track-context";

/** Antetul piesei și filele ei. `actions` sunt butoanele ecranului curent. */
export function TrackHeader({ actions }: { actions?: ReactNode }) {
  const { track, variants, clips, radarCount } = useTrack();
  const pathname = usePathname();
  const base = `/piese/${track.id}`;
  return (
    <>
      <header className="mv-head">
        <div className="mv-titlerow">
          <Cover track={track} size="lg" />
          <div style={{ minWidth: 0 }}>
            <h1>{track.title}</h1>
            <p className="bt-facts">{[track.bpm ? `${Math.round(track.bpm)} BPM` : "se analizează", track.key, track.duration_sec && formatTime(track.duration_sec), track.isrc].filter(Boolean).join(" · ")}</p>
          </div>
        </div>
        {actions && <div className="mv-row">{actions}</div>}
      </header>
      <Tabs
        label="Secțiunile piesei"
        items={[
          { href: `${base}/variante`, label: "Variante", count: variants.length, active: pathname.endsWith("/variante") },
          { href: `${base}/clipuri`, label: "Clipuri", count: clips.length, active: pathname.endsWith("/clipuri") },
          { href: `/radar?piesa=${track.id}`, label: "Radar", count: radarCount },
          { href: `${base}/lansare`, label: "Lansare", active: pathname.endsWith("/lansare") },
        ]}
      />
    </>
  );
}
