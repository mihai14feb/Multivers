"use client";

import { Disc, House, Plus, Radar, Send, Settings2, Shuffle, TrendingUp, type LucideIcon } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Cover } from "@/components/ui/cover";
import { Icon } from "@/components/ui/icon";
import { USES_MOCKS } from "@/lib/api";
import { SNAPSHOT } from "@/lib/mocks";
import type { TrackListItem } from "@/lib/types";

interface Entry {
  href: string;
  label: string;
  icon: LucideIcon;
}

const GENERAL: Entry[] = [
  { href: "/", label: "Acasă", icon: House },
  { href: "/piese", label: "Piese", icon: Disc },
  { href: "/mina-de-aur", label: "Mina de aur", icon: TrendingUp },
  { href: "/radar", label: "Radar", icon: Radar },
  { href: "/lansari", label: "Lansări", icon: Send },
];
const MORE: Entry[] = [
  { href: "/mashup", label: "Mashup", icon: Shuffle },
  { href: "/setari", label: "Setări", icon: Settings2 },
];
const RECENT = 3;

function isCurrent(pathname: string, href: string): boolean {
  if (href === "/") return pathname === "/";
  if (pathname === "/piese/noua") return false;
  // Pachetul unei piese ține de „Lansări”, deși adresa lui e sub /piese.
  if (/^\/piese\/[^/]+\/lansare/.test(pathname)) return href === "/lansari";
  return pathname === href || pathname.startsWith(`${href}/`);
}

export function Side({ tracks }: { tracks: TrackListItem[] | undefined }) {
  const pathname = usePathname();
  const unofficial = tracks?.reduce((sum, t) => sum + t.unofficial_count, 0);
  const recent = [...(tracks ?? [])].sort((a, b) => b.track.updated_at.localeCompare(a.track.updated_at)).slice(0, RECENT);

  const link = ({ href, label, icon }: Entry) => (
    <Link key={href} href={href} className="bt-nav" aria-current={isCurrent(pathname, href) ? "page" : undefined}>
      <Icon as={icon} />
      <span>{label}</span>
      {href === "/radar" && Boolean(unofficial) && <span className="bt-count" aria-label={`${unofficial} de verificat`}>{unofficial}</span>}
    </Link>
  );

  return (
    <nav className="bt-side" aria-label="Meniu principal">
      <p className="bt-side__label">General</p>
      {GENERAL.map(link)}
      <p className="bt-side__label">Mai mult</p>
      {MORE.map(link)}
      {recent.length > 0 && (
        <div className="bt-side__recent">
          <p className="bt-side__label">Piese recente</p>
          {recent.map(({ track }) => (
            <Link key={track.id} href={`/piese/${track.id}/variante`} className="bt-nav"><Cover track={track} /><span>{track.title}</span></Link>
          ))}
          <Link href="/piese" className="bt-nav bt-nav--more"><span>Arată toate ({tracks!.length})</span></Link>
        </div>
      )}
      <div className="bt-side__foot">
        {USES_MOCKS && <p className="bt-side__note">{SNAPSHOT ? "Prototip pe datele reale din 13 decembrie; audio demo" : "Rulează pe datele de test"}</p>}
        {/* Catalogul are butonul lui, iar pe pagina de încărcare ești deja. */}
        {pathname !== "/piese" && pathname !== "/piese/noua" && <Link href="/piese/noua" className={`bt-cta${pathname === "/" ? " is-main" : ""}`}><Icon as={Plus} />Încarcă piesă</Link>}
      </div>
    </nav>
  );
}
