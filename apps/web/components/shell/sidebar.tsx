"use client";

import { Disc, Radar, Send, Settings2, Shuffle, TrendingUp } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Icon } from "@/components/ui/icon";
import { api, USES_MOCKS } from "@/lib/api";
import { initials, plural } from "@/lib/format";
import { useQuery } from "@/lib/hooks";

const NAV = [
  { href: "/piese", label: "Piese", icon: Disc },
  { href: "/mina-de-aur", label: "Mina de aur", icon: TrendingUp },
  { href: "/radar", label: "Radar", icon: Radar },
  { href: "/lansari", label: "Lansări", icon: Send },
  { href: "/mashup", label: "Mashup", icon: Shuffle },
  { href: "/setari", label: "Setări", icon: Settings2 },
];

function isCurrent(pathname: string, href: string): boolean {
  // Pachetul unei piese ține de „Lansări”, deși adresa lui e sub /piese.
  if (/^\/piese\/[^/]+\/lansare/.test(pathname)) return href === "/lansari";
  return pathname === href || pathname.startsWith(`${href}/`);
}

export function Sidebar() {
  const pathname = usePathname();
  const { data: tracks } = useQuery("tracks", api.tracks, 15_000);
  const unofficial = tracks?.reduce((sum, t) => sum + t.unofficial_count, 0);
  const artist = tracks?.[0]?.track.artist;

  return (
    <nav className="mv-side" aria-label="Meniu principal">
      <div className="mv-brand"><i /><i /><i /><span>Multivers</span></div>
      {NAV.map(({ href, label, icon }) => (
        <Link key={href} href={href} className="mv-nav" aria-current={isCurrent(pathname, href) ? "page" : undefined}>
          <Icon as={icon} />
          {label}
          {href === "/radar" && Boolean(unofficial) && <span className="mv-tab__count" aria-label={`${unofficial} de verificat`}>{unofficial}</span>}
        </Link>
      ))}
      {artist && (
        <div className="mv-side__foot">
          <span className="mv-avatar" aria-hidden="true">{initials(artist)}</span>
          <span>{artist}<small>Label · {plural(tracks.length, "piesă", "piese")}</small></span>
        </div>
      )}
      {USES_MOCKS && <p className="mv-side__note">Rulează pe datele de test</p>}
    </nav>
  );
}
