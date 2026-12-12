"use client";

import { Plus, Radar } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, type ReactNode } from "react";
import { Icon } from "@/components/ui/icon";
import { Equalizer } from "@/components/ui/readout";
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
  const unofficial = tracks?.reduce((sum, t) => sum + t.unofficial_count, 0) ?? 0;
  const rendering = tracks?.filter((t) => trackStage(t.variants) === "rendering" || t.variants.some((v) => v.status === "processing")).length ?? 0;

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
              {rendering > 0 && <span className="bt-live"><Equalizer />Se randează: {plural(rendering, "piesă", "piese")}</span>}
              <Link href="/radar" className="bt-roundbtn" aria-label={unofficial ? `Deschide radarul: ${plural(unofficial, "video de verificat", "videouri de verificat")}` : "Deschide radarul"}>
                <Icon as={Radar} />{unofficial > 0 && <span className="bt-badge">{unofficial}</span>}
              </Link>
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
