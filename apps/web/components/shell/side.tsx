"use client";

import { Disc, House, Plus, Radar, Send, Settings2, ShieldCheck, Shuffle, TrendingUp, type LucideIcon } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useLayoutEffect, useRef, useState, type CSSProperties, type MouseEvent, type PointerEvent } from "react";
import { Cover } from "@/components/ui/cover";
import { Icon } from "@/components/ui/icon";
import { USES_MOCKS } from "@/lib/api";
import { useQuery } from "@/lib/hooks";
import { loadProtection, statusOf } from "@/lib/protection";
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
  { href: "/protectie", label: "Protecție", icon: ShieldCheck },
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
  const nav = useRef<HTMLElement>(null);
  const [mark, setMark] = useState<CSSProperties | null>(null);
  const [hover, setHover] = useState<CSSProperties | null>(null);
  const protection = useQuery("protectie", loadProtection, 30_000);
  const clones = protection.data?.clones?.filter((c) => c.verdict === "clona" && statusOf(c) === "nou").length;
  const rect = (el: HTMLElement): CSSProperties => ({ transform: `translate(${el.offsetLeft}px, ${el.offsetTop}px)`, width: el.offsetWidth, height: el.offsetHeight });
  const flash = (e: PointerEvent<HTMLElement>) => {
    const el = (e.target as HTMLElement).closest<HTMLElement>(".bt-nav");
    if (!el) return;
    const r = el.getBoundingClientRect();
    el.style.setProperty("--cx", `${e.clientX - r.left}px`);
    el.classList.remove("is-flash");
    void el.offsetWidth;
    el.classList.add("is-flash");
  };
  const track = (e: MouseEvent) => {
    const el = (e.target as HTMLElement).closest<HTMLElement>(".bt-nav");
    if (!el) return setHover(null);
    const r = el.getBoundingClientRect();
    el.style.setProperty("--mx", `${e.clientX - r.left}px`);
    setHover(rect(el));
  };
  useLayoutEffect(() => {
    const place = () => {
      const el = nav.current?.querySelector<HTMLElement>('.bt-nav[aria-current="page"]');
      setMark(el ? rect(el) : null);
    };
    place();
    const watch = new ResizeObserver(place);
    if (nav.current) watch.observe(nav.current);
    nav.current?.querySelectorAll(".bt-nav").forEach((el) => watch.observe(el));
    return () => watch.disconnect();
  }, [pathname]);
  const unofficial = tracks?.reduce((sum, t) => sum + t.unofficial_count, 0);
  const recent = [...(tracks ?? [])].sort((a, b) => b.track.updated_at.localeCompare(a.track.updated_at)).slice(0, RECENT);

  const link = ({ href, label, icon }: Entry, i: number) => (
    <Link key={href} href={href} className="bt-nav" data-nav={href.slice(1) || "acasa"} style={{ "--row": i } as CSSProperties} aria-current={isCurrent(pathname, href) ? "page" : undefined}>
      <Icon as={icon} />
      <span>{label}</span>
      {href === "/radar" && Boolean(unofficial) && <span className="bt-count" aria-label={`${unofficial} de verificat`}>{unofficial}</span>}
      {href === "/protectie" && Boolean(clones) && <span className="bt-count" key={clones} aria-label={`${clones} clone AI noi`}>{clones}</span>}
    </Link>
  );

  return (
    <nav ref={nav} className={`bt-side${mark ? " has-mark" : ""}`} aria-label="Meniu principal" onMouseMove={track} onMouseLeave={() => setHover(null)} onPointerDown={flash}>
      <span className={`bt-side__hover${hover ? " is-on" : ""}`} style={hover ?? undefined} aria-hidden />
      {mark && <span className="bt-side__mark" style={mark} aria-hidden><i key={pathname} /></span>}
      <p className="bt-side__label">General</p>
      {GENERAL.map(link)}
      <p className="bt-side__label">Mai mult</p>
      {MORE.map((e, i) => link(e, i + GENERAL.length))}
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
        {USES_MOCKS && <p className="bt-side__note">Rulează pe datele de test</p>}
        {/* Catalogul are butonul lui, iar pe pagina de încărcare ești deja. */}
        {pathname !== "/piese" && pathname !== "/piese/noua" && <Link href="/piese/noua" className={`bt-cta${pathname === "/" ? " is-main" : ""}`}><Icon as={Plus} />Încarcă piesă</Link>}
      </div>
    </nav>
  );
}
