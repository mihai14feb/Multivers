"use client";

import { Plus } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, type ReactNode } from "react";
import { Icon } from "@/components/ui/icon";
import { api } from "@/lib/api";
import { initials, plural } from "@/lib/format";
import { useQuery } from "@/lib/hooks";
import { trackStage } from "@/lib/variants";
import { PointerLight } from "./pointer-light";
import { Side } from "./side";
import { TrackSearch } from "./track-search";

/** Cadrul aplicației: fundalul cu textură, bara de sus, meniul și zona în care stă ecranul. */
export function StudioShell({ children }: { children: ReactNode }) {
  const { data: tracks } = useQuery("tracks", api.tracks, 15_000);
  const pathname = usePathname();
  const main = useRef<HTMLElement>(null);
  // Se derulează zona din cadru, nu pagina, deci la schimbarea ecranului o ducem noi sus.
  useEffect(() => {
    if (main.current) main.current.scrollTop = 0;
  }, [pathname]);

  const artist = tracks?.[0]?.track.artist;
  const rendering = tracks?.filter((t) => trackStage(t.variants) === "rendering" || t.variants.some((v) => v.status === "processing")) ?? [];

  return (
    <>
      <Backdrop />
      <PointerLight />
      <div className="bt-stage">
        <div className="bt-frame">
          <header className="bt-top">
            <Link href="/" className="bt-brand" aria-label="Multivers, acasă">
              <span className="bt-logo" aria-hidden="true"><i /><i /><i /><i /></span>
              <span><b>Multivers</b><small>{artist ? `${artist} · ${plural(tracks!.length, "piesă", "piese")}` : "Variante oficiale"}</small></span>
            </Link>
            <TrackSearch tracks={tracks} />
            <div className="bt-actions">
              {rendering[0] && <Link className="bt-live bt-st bt-st--live" href={`/piese/${rendering[0].track.id}/variante`}><i />Se randează: {plural(rendering.length, "piesă", "piese")}</Link>}
              <Link href="/piese/noua" className="bt-roundbtn bt-only-phone" aria-label="Încarcă piesă"><Icon as={Plus} /></Link>
              {artist && <span className="bt-avatar" title={artist} aria-hidden="true">{initials(artist)}</span>}
            </div>
          </header>
          <div className="bt-body">
            <Side tracks={tracks} />
            <main className="bt-main" ref={main}><div className="bt-page">{children}</div></main>
          </div>
        </div>
      </div>
    </>
  );
}

/** Lumină care se mișcă încet, puncte și granulație. Doar CSS. */
export function Backdrop() {
  return <div className="bt-backdrop" aria-hidden="true"><i /><i /><i /></div>;
}
