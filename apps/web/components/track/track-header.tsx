"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { Cover } from "@/components/ui/cover";
import { Readout } from "@/components/ui/readout";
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
            <p className="mv-crumb"><Link href="/piese">Piese</Link> / {track.title}</p>
            <h1>{track.title}</h1>
            <div className="mv-teles">
              {track.isrc && <Readout label="ISRC">{track.isrc}</Readout>}
              {track.bpm ? <Readout led="on">{Math.round(track.bpm)} BPM</Readout> : <Readout led="amber">se analizează</Readout>}
              {track.key && <Readout led="on">{track.key}</Readout>}
              {track.duration_sec && <Readout>{formatTime(track.duration_sec)}</Readout>}
            </div>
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
