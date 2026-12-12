"use client";

import { Plus } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, type ReactNode } from "react";
import { Icon } from "@/components/ui/icon";
import { api } from "@/lib/api";
import { useAccount } from "@/lib/account";
import { plural } from "@/lib/format";
import { useQuery } from "@/lib/hooks";
import { trackStage } from "@/lib/variants";
import { AccountMenu, Avatar, Chevron } from "./account-menu";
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
  const account = useAccount(artist);
  const rendering = tracks?.filter((t) => trackStage(t.variants) === "rendering" || t.variants.some((v) => v.status === "processing")) ?? [];

  return (
    <>
      <Backdrop />
      <PointerLight />
      <div className="bt-stage">
        <div className="bt-frame">
          <header className="bt-top">
            <div className="bt-brand">
              <Link href="/" className="bt-brand__home" aria-label="Multivers, acasă"><span className="bt-logo" aria-hidden="true"><i /><i /><i /><i /></span></Link>
              <span>
                <Link href="/" className="bt-brand__home"><b>Multivers</b></Link>
                <AccountMenu account={account} align="start" className="bt-brand__who" label="Deschide meniul contului">
                  <small>{account ? `${account.name}${tracks ? ` · ${plural(tracks.length, "piesă", "piese")}` : ""}` : "Intră în cont"}</small><Chevron />
                </AccountMenu>
              </span>
            </div>
            <TrackSearch tracks={tracks} />
            <div className="bt-actions">
              {rendering[0] && <Link className="bt-live bt-st bt-st--live" href={`/piese/${rendering[0].track.id}/variante`}><i />Se randează: {plural(rendering.length, "piesă", "piese")}</Link>}
              <Link href="/piese/noua" className="bt-roundbtn bt-only-phone" aria-label="Încarcă piesă"><Icon as={Plus} /></Link>
              <AccountMenu account={account} align="end" className="bt-avatar-btn" label={account ? `Contul ${account.name}` : "Intră în cont"}>
                {account ? <Avatar account={account} /> : <span className="bt-avatar" aria-hidden="true"><Chevron /></span>}
              </AccountMenu>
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
