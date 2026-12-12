"use client";

import { ArrowUpRight, CalendarDays, Disc, Eye, Flame, LoaderCircle, Pause, Play, Send, UserRoundCheck } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useRef, type CSSProperties } from "react";
import { ButtonLink } from "@/components/ui/button";
import { Card, Stat } from "@/components/ui/card";
import { Cover } from "@/components/ui/cover";
import { Hero } from "@/components/ui/hero";
import { Icon } from "@/components/ui/icon";
import { Equalizer, ProgressBar } from "@/components/ui/readout";
import { Sculpture } from "@/components/ui/sculpture";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/state";
import { useToast } from "@/components/ui/toast";
import { useAccount } from "@/lib/account";
import { api } from "@/lib/api";
import { variantStream } from "@/lib/demo-audio";
import { formatCompact, formatDate, formatTime, plural } from "@/lib/format";
import { useQuery } from "@/lib/hooks";
import { beatLevel } from "@/lib/motion";
import { counted } from "@/lib/radar";
import { daysFrom, heatStep, latestPlayable, overviewOf, variantToHear, type Overview } from "@/lib/overview";
import { unique } from "@/lib/radar";
import { loadReleases, type TrackRelease } from "@/lib/releases";
import type { GoldmineItem, RadarVideo, TrackListItem } from "@/lib/types";
import { usePreview } from "@/lib/use-preview";
import { GENERATED_TYPES, STAGE_TEXT, stageOf, VARIANT_LABEL } from "@/lib/variants";

export function HomeScreen() {
  const { data: tracks, error, reload } = useQuery("tracks", api.tracks, 6000);
  const goldmine = useQuery("goldmine", api.goldmine);
  // aceeași cheie ca pe ecranul Radar, la „Toate piesele”
  const radar = useQuery("radar:null", () => api.radar(), 15_000);
  const releases = useQuery("releases", loadReleases, 30_000);
  const artist = useAccount(tracks?.[0]?.track.artist)?.name ?? tracks?.[0]?.track.artist;

  const clean = radar.data && tracks ? unique(radar.data, (id) => tracks.find((t) => t.track.id === id)?.track.title) : radar.data;
  const facts = tracks && { ...overviewOf(tracks, clean), ...(clean && { unofficial: clean.filter((v) => v.status === "new").length }) };
  const head = (
    <header className="mv-head">
      <div>
        <h1>{artist ? `Salut, ${artist}! ` : "Salut! "}<span>Ce lansăm azi?</span></h1>
        {facts && facts.official > 0 && <p className="mv-lead">{facts.approved} din {plural(facts.official, "variantă oficială", "variante oficiale")} {facts.approved === 1 ? "e aprobată" : "sunt aprobate"} de artist{facts.pending > 0 && <>, <Link href="/piese?arata=pending">{facts.pending} așteaptă răspuns</Link></>}.</p>}
      </div>
    </header>
  );
  if (!tracks || !facts) return <>{head}{error ? <ErrorState message={error} onRetry={() => void reload()} /> : <Skeleton rows={2} height={260} />}</>;
  if (tracks.length === 0) {
    return <>{head}<EmptyState icon={Disc} title="Catalogul e gol" action={<ButtonLink href="/piese/noua">Încarcă piesă</ButtonLink>}>Încarcă primul master și îți propunem variantele oficiale.</EmptyState></>;
  }

  const latest = latestPlayable(tracks);
  return (
    <>
      {head}
      <div className="bt-grid bt-grid--home">
        {latest ? <NowReady key={latest.track.id} item={latest} /> : (
          <Hero trackId={tracks[0]!.track.id} span={8} className="bt-hero--home" label="Nimic de ascultat încă">
            <h2 className="bt-hero__title">Prima ta variantă începe aici</h2>
            <p className="bt-hero__tag">Alege o piesă și generează variantele ei oficiale.</p>
            <Sculpture trackId={tracks[0]!.track.id} />
            <div className="bt-dock"><div><b>{tracks[0]!.track.title}</b><small>Fără variante gata</small></div><ButtonLink size="sm" href={`/piese/${tracks[0]!.track.id}/variante`}>Alege variante</ButtonLink></div>
          </Hero>
        )}
        <Agenda tracks={tracks} releases={releases.data} />
        <Lost facts={facts} radar={clean} />
        <Demand items={goldmine.data} />
      </div>
    </>
  );
}

/** Cât se ascultă fără noi. Duce la videourile de rezolvat. */
function Lost({ facts, radar }: { facts: Overview; radar: RadarVideo[] | undefined }) {
  return (
    <Stat
      icon={Eye} title="Neoficiale" value={facts.lostViews} format={formatCompact} span={4} amber href="/radar" bars={radar && counted(radar).filter((v) => v.status === "new").map((v) => v.views).sort((a, b) => b - a).slice(0, 8)}
      text={`vizualizări pe variante confirmate după sunet, nerevendicate. ${facts.unofficial ? `Radarul are ${plural(facts.unofficial, "video", "videouri")} de verificat.` : "Nimic nou în radar."}`}
    />
  );
}

/** Cardul erou: ultima piesă cu ceva gata. Sculptura pulsează pe tempo-ul variantei cât sună. */
function NowReady({ item: { track } }: { item: TrackListItem }) {
  const toast = useToast();
  const variants = useQuery(`variants:${track.id}`, () => api.variants(track.id), 15_000);
  const preview = usePreview((message) => toast({ tone: "error", title: "Varianta nu se aude", text: message }));
  const variant = variants.data && variantToHear(variants.data);
  const bpm = variant?.bpm ?? track.bpm ?? 120;

  const since = useRef<number | null>(null);
  useEffect(() => {
    since.current = preview.playing ? performance.now() : null;
  }, [preview.playing]);
  const level = useCallback(() => (since.current === null ? 0 : beatLevel((performance.now() - since.current) / 1000, bpm)), [bpm]);

  return (
    <Hero trackId={track.id} span={8} className="bt-hero--home" label={`Ultima piesă gata: ${track.title}`}>
      {/* --longest: cel mai lung cuvânt, ca fontul să scadă până intră întreg pe rând („Rampampam” nu se mai rupe) */}
      <h2 className="bt-hero__title" style={{ "--longest": longestWord(track.title) } as CSSProperties}>{track.title}</h2>
      <p className="bt-hero__tag">{[`${Math.round(bpm)} BPM`, track.key, "gata de ascultat"].filter(Boolean).join(" · ")}</p>
      <Sculpture trackId={track.id} params={variant?.params} level={level} />
      <div className="bt-dock">
        <button
          type="button" className={`bt-play${preview.playing ? " is-on" : ""}`} aria-label={preview.playing ? "Oprește varianta" : "Redă varianta"} disabled={!variant} aria-busy={preview.loading}
          onClick={() => variant && preview.toggle(variant.id, () => variantStream(track, variant))}
        >
          {preview.loading ? <Icon as={LoaderCircle} spin /> : <Icon as={preview.playing ? Pause : Play} fill />}
        </button>
        <div>
          <b>{variant ? VARIANT_LABEL[variant.type] : "…"}</b>
          <small>{variant && [variant.duration_sec && formatTime(variant.duration_sec), STAGE_TEXT[stageOf(variant)]].filter(Boolean).join(" · ")}</small>
        </div>
        <Equalizer paused={!preview.playing} />
        <Link className="bt-pill" href={`/piese/${track.id}/variante`}>Deschide piesa</Link>
        {preview.key && <ProgressBar value={preview.progress * 100} label="Cât ai ascultat" />}
      </div>
    </Hero>
  );
}

const MONTH = new Intl.DateTimeFormat("ro-RO", { month: "long", year: "numeric" });

/** Ce urmează: întâi răspunsurile pe care le așteptăm, apoi lansările. */
function Agenda({ tracks, releases }: { tracks: TrackListItem[]; releases: TrackRelease[] | undefined }) {
  const now = new Date();
  const days = daysFrom(now, 7);
  const today = days[0]!.iso;
  const month = MONTH.format(now);
  const dates = new Set(releases?.map((r) => r.release.release_date));
  const waiting = tracks.map((t) => ({ track: t.track, n: t.variants.filter((v) => stageOf(v) === "pending").length })).filter((t) => t.n > 0);
  const next = (releases ?? []).filter(({ release }) => release.status !== "sent" && (!release.release_date || release.release_date >= today));
  const events = [
    ...waiting.map(({ track, n }) => ({ id: `a${track.id}`, track, text: `${plural(n, "variantă", "variante")} la artist`, href: `/piese/${track.id}/variante`, icon: UserRoundCheck })),
    ...next.map(({ track, release }) => ({ id: `l${track.id}`, track, text: release.release_date ? `Lansare ${formatDate(release.release_date)}` : "Lansare fără dată", href: `/piese/${track.id}/lansare`, icon: Send })),
  ].slice(0, 3);

  return (
    <Card icon={CalendarDays} title={month[0]!.toUpperCase() + month.slice(1)} label="Ce urmează" span={4}>
      <div className="bt-days">
        {days.map((d) => <span key={d.iso}>{d.weekday}</span>)}
        {days.map((d) => <b key={d.iso} className={`${d.iso === today ? "is-today" : ""}${dates.has(d.iso) ? " has-dot" : ""}`}>{d.day}</b>)}
      </div>
      {events.length === 0 ? <p className="bt-sub">Nu așteptăm niciun răspuns și nu e nicio lansare programată.</p> : events.map((e) => (
        <Link key={e.id} className="bt-event" href={e.href}><Cover track={e.track} /><span style={{ minWidth: 0 }}><b>{e.track.title}</b><small>{e.text}</small></span><Icon as={e.icon} /></Link>
      ))}
      <Link className="bt-pill bt-card__foot bt-pill--wide" href="/lansari">Vezi lansările</Link>
    </Card>
  );
}

const ROWS = 5;

/** Ce variante caută fanii, pe piesă. Datele sunt cele din Mina de aur. */
function Demand({ items }: { items: GoldmineItem[] | undefined }) {
  const rows = [...(items ?? [])].sort((a, b) => b.unofficial_views - a.unofficial_views).slice(0, ROWS);
  const views = (g: GoldmineItem, type: string) => g.demand.find((d) => d.variant_type === type)?.views ?? 0;
  const top = Math.max(0, ...rows.flatMap((g) => g.demand.map((d) => d.views)));
  return (
    <Card icon={Flame} title="Ce caută fanii" span={8} className="bt-demand" aside={<Link className="bt-pill" href="/mina-de-aur">Deschide Mina de aur<Icon as={ArrowUpRight} /></Link>}>
      {items && rows.length === 0 ? <p className="bt-sub">Scanează piesele în Radar și aici apare cererea pentru fiecare.</p> : (
        <table className="bt-heat">
          <caption className="mv-hidden">Vizualizări ale variantelor neoficiale, pe piesă și pe tip de variantă</caption>
          <thead><tr><th scope="col"><span className="mv-hidden">Piesă</span></th>{GENERATED_TYPES.map((t) => <th key={t} scope="col">{t === "slowed_reverb" ? "Slowed" : VARIANT_LABEL[t]}</th>)}</tr></thead>
          <tbody>
            {rows.map((g, r) => (
              <tr key={g.track_id}>
                <th scope="row"><Link href={`/piese/${g.track_id}/variante`}>{g.title}</Link></th>
                {GENERATED_TYPES.map((t, c) => {
                  const n = views(g, t);
                  return <td key={t} data-heat={heatStep(n, top)} style={{ "--i": r * 5 + c } as CSSProperties} title={`${g.title}, ${VARIANT_LABEL[t]}: ${n ? `${formatCompact(n)} de vizualizări` : "nicio cerere găsită"}`}>{n ? formatCompact(n) : "–"}</td>;
                })}
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </Card>
  );
}

/** Lungimea celui mai lung cuvânt din titlu, în litere (cel puțin 1). */
export function longestWord(title: string): number {
  return Math.max(1, ...title.split(/\s+/).map((w) => [...w].length));
}
