"use client";

import { ArrowUpRight, AudioLines, CalendarDays, Clapperboard, Disc, Eye, Flame, LoaderCircle, Pause, Play, Send, UserRoundCheck } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useRef, type CSSProperties } from "react";
import { ButtonLink } from "@/components/ui/button";
import { Card, Stat } from "@/components/ui/card";
import { Count } from "@/components/ui/count";
import { Cover } from "@/components/ui/cover";
import { Hero } from "@/components/ui/hero";
import { Icon } from "@/components/ui/icon";
import { Equalizer, ProgressBar } from "@/components/ui/readout";
import { Sculpture } from "@/components/ui/sculpture";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/state";
import { useToast } from "@/components/ui/toast";
import { api } from "@/lib/api";
import { variantStream } from "@/lib/demo-audio";
import { formatCompact, formatDate, formatTime, plural } from "@/lib/format";
import { useQuery } from "@/lib/hooks";
import { beatLevel } from "@/lib/motion";
import { daysFrom, heatStep, latestPlayable, overviewOf, variantToHear, type Overview } from "@/lib/overview";
import { loadReleases, type TrackRelease } from "@/lib/releases";
import type { GoldmineItem, TrackListItem } from "@/lib/types";
import { usePreview } from "@/lib/use-preview";
import { GENERATED_TYPES, STAGE_TEXT, stageOf, VARIANT_LABEL } from "@/lib/variants";

export function HomeScreen() {
  const { data: tracks, error, reload } = useQuery("tracks", api.tracks, 6000);
  const goldmine = useQuery("goldmine", api.goldmine);
  const releases = useQuery("releases", loadReleases, 30_000);
  const artist = tracks?.[0]?.track.artist;

  const head = (
    <header className="mv-head">
      <div><h1>{artist ? `Salut, ${artist}! ` : "Salut! "}<span>Ce lansăm azi?</span></h1></div>
    </header>
  );
  if (!tracks) return <>{head}{error ? <ErrorState message={error} onRetry={() => void reload()} /> : <Skeleton rows={2} height={260} />}</>;
  if (tracks.length === 0) {
    return <>{head}<EmptyState icon={Disc} title="Catalogul e gol" action={<ButtonLink href="/piese/noua">Încarcă piesă</ButtonLink>}>Încarcă primul master și îți propunem variantele oficiale.</EmptyState></>;
  }

  const facts = overviewOf(tracks, goldmine.data);
  const latest = latestPlayable(tracks);
  return (
    <>
      {head}
      <div className="bt-grid bt-grid--home">
        <Balance facts={facts} />
        {latest ? <NowReady key={latest.track.id} item={latest} /> : (
          <Hero trackId={tracks[0]!.track.id} span={6} rows={2} className="bt-hero--home" label="Nimic de ascultat încă">
            <h2 className="bt-hero__title">Prima ta variantă începe aici</h2>
            <p className="bt-hero__tag">Alege o piesă și generează variantele ei oficiale.</p>
            <Sculpture trackId={tracks[0]!.track.id} />
            <div className="bt-dock"><div><b>{tracks[0]!.track.title}</b><small>Fără variante gata</small></div><ButtonLink size="sm" href={`/piese/${tracks[0]!.track.id}/variante`}>Alege variante</ButtonLink></div>
          </Hero>
        )}
        <Agenda tracks={tracks} releases={releases.data} />
        <CatalogStats tracks={tracks} facts={facts} goldmine={goldmine.data} />
        <Demand items={goldmine.data} />
      </div>
    </>
  );
}

/** Cele patru cifre. Le arată și catalogul, deasupra tabelului. */
export function CatalogStats({ tracks, facts, goldmine, row }: { tracks: TrackListItem[]; facts: Overview; goldmine: GoldmineItem[] | undefined; row?: boolean }) {
  return (
    <section className={`bt-stats${row ? " bt-stats--row" : ""}`} aria-label="Pe scurt">
      <Stat icon={Disc} title="Piese" value={tracks.length} text="în catalog" href="/piese" bars={tracks.map((t) => t.variants.length)} />
      <Stat icon={UserRoundCheck} title="La artist" value={facts.pending} text={facts.pending === 1 ? "variantă așteaptă" : "variante așteaptă"} href="/piese?arata=pending" />
      <Stat icon={Clapperboard} title="Clipuri" value={facts.clips} text="în format 9:16" href="/piese" bars={tracks.map((t) => t.clips_count)} />
      <Stat icon={Eye} title="Neoficiale" value={facts.lostViews} format={formatCompact} text="vizualizări nerevendicate" href="/mina-de-aur" amber bars={goldmine?.map((g) => g.unofficial_views)} />
    </section>
  );
}

/** Câte variante oficiale avem față de câte neoficiale circulă. */
function Balance({ facts }: { facts: Overview }) {
  const total = Math.max(1, facts.official + facts.unofficial);
  return (
    <Card icon={AudioLines} title="Variante" span={3} rows={2} aside={<Link className="bt-pill" href="/piese">Vezi piesele</Link>}>
      <div>
        <p className="bt-big"><Count value={facts.approved} /> <small>/ {facts.official}</small></p>
        <p className="bt-sub">aprobate de artist, din toate cele oficiale</p>
      </div>
      <div className="bt-hatch" style={{ "--a": `${(facts.official / total) * 100}fr`, "--b": `${Math.max(22, (facts.unofficial / total) * 100)}fr` } as CSSProperties}>
        <div className="bt-hatch__a"><b>{facts.official}</b></div>
        <div className="bt-hatch__b"><b>{facts.unofficial}</b></div>
      </div>
      <p className="bt-keys"><span><i />oficiale</span><span><i className="is-amber" />neoficiale, găsite de radar</span></p>
    </Card>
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
    <Hero trackId={track.id} span={6} rows={2} className="bt-hero--home" label={`Ultima piesă gata: ${track.title}`}>
      <h2 className="bt-hero__title">{track.title}</h2>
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
  const days = daysFrom(now, 6);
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
    <Card icon={CalendarDays} title={month[0]!.toUpperCase() + month.slice(1)} label="Ce urmează" span={3} rows={2}>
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
    <Card icon={Flame} title="Ce caută fanii" span={7} className="bt-demand" aside={<Link className="bt-pill" href="/mina-de-aur">Deschide Mina de aur<Icon as={ArrowUpRight} /></Link>}>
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
