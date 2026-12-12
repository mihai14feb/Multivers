"use client";

import { BadgeCheck, Check, EyeOff, ExternalLink, Handshake, ListVideo, Minus, Radar, RefreshCw, ShieldX, WandSparkles } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { RadarDish } from "@/components/radar-dish";
import { PageHead } from "@/components/shell/page-head";
import { Button, ButtonLink } from "@/components/ui/button";
import { CardHead, place } from "@/components/ui/card";
import { Count } from "@/components/ui/count";
import { Cover } from "@/components/ui/cover";
import { SelectField } from "@/components/ui/field";
import { Hero } from "@/components/ui/hero";
import { Icon } from "@/components/ui/icon";
import { JobProgress } from "@/components/ui/job-progress";
import { ProgressBar, Readout } from "@/components/ui/readout";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/state";
import { ChipGroup } from "@/components/ui/tabs";
import { useToast } from "@/components/ui/toast";
import { api } from "@/lib/api";
import { formatAgo, formatCompact, formatNumber, formatPercent, plural } from "@/lib/format";
import { useQuery, useTrackJobs } from "@/lib/hooks";
import type { RadarAction, RadarStatus, RadarVideo, Track, VariantType } from "@/lib/types";
import { GENERATED_TYPES, VARIANT_LABEL } from "@/lib/variants";

const STATUS: Record<RadarStatus, string> = {
  new: "De verificat", claimed: "Revendicat", partner: "Partener", takedown: "Cerut spre ștergere", ignored: "Ignorat",
};
type Filter = "new" | "handled" | "all";
const FILTERS: { value: Filter; label: string }[] = [{ value: "new", label: "De verificat" }, { value: "handled", label: "Rezolvate" }, { value: "all", label: "Toate" }];

export function RadarScreen({ trackId }: { trackId: string | null }) {
  const router = useRouter();
  const tracks = useQuery("tracks", api.tracks);
  const { data, error, reload, set } = useQuery(`radar:${trackId}`, () => api.radar(trackId ?? undefined), 15_000);
  const { active, reload: reloadJobs } = useTrackJobs(trackId, () => void reload());
  const [filter, setFilter] = useState<Filter>("new");
  const [choice, setChoice] = useState<string | null>(null);
  const [flash, setFlash] = useState<string | null>(null);
  const pick = (id: string) => {
    setChoice(id);
    setFlash(null);
    requestAnimationFrame(() => setFlash(id));
  };
  const [kind, setKind] = useState<VariantType | null>(null);
  const [seen, setSeen] = useState(0);
  const [busy, setBusy] = useState(false);
  const [sweep, setSweep] = useState(0);
  const [arrived, setArrived] = useState<string[]>([]);
  const known = useRef<Set<string> | null>(null);
  const toast = useToast();

  const trackOf = (id: string) => tracks.data?.find((t) => t.track.id === id)?.track;
  const videos = unique(data ?? [], trackOf);
  const base = videos.filter((v) => filter === "all" || (filter === "new") === (v.status === "new")).sort((a, b) => b.views - a.views);
  const types = Object.entries(base.reduce<Record<string, number>>((m, v) => ({ ...m, [v.variant_type]: (m[v.variant_type] ?? 0) + 1 }), {})).sort((a, b) => b[1] - a[1]) as [VariantType, number][];
  const all = base.filter((v) => !kind || v.variant_type === kind);
  const live = seen < all.length;
  const rows = all.slice(0, seen);
  const total = rows.filter((v) => v.variant_type !== "original").reduce((s, v) => s + v.views, 0);
  useEffect(() => {
    setSeen(0);
    setArrived([]);
    known.current = null;
  }, [trackId]);
  useEffect(() => {
    if (!live) return;
    const t = setTimeout(() => setSeen((n) => (n + 1 >= all.length ? Infinity : n + 1)), seen ? 180 : 350);
    return () => clearTimeout(t);
  }, [live, seen, all.length]);
  useEffect(() => {
    if (!data) return;
    if (!known.current) {
      known.current = new Set(videos.map((v) => v.youtube_id));
      return;
    }
    const found = videos.filter((v) => !known.current!.has(v.youtube_id)).sort((a, b) => b.views - a.views);
    const first = found[0];
    if (!first) return;
    found.forEach((v) => known.current!.add(v.youtube_id));
    setArrived(found.map((v) => v.id));
    setFilter("new");
    setKind(null);
    setChoice(first.id);
    toast({ title: found.length === 1 ? "Video nou găsit" : `${found.length} videouri noi găsite`, text: `${first.channel} · ${first.title}` });
  }, [data, toast]);
  const selected = rows.find((v) => v.id === choice) ?? rows[0];
  const open = videos.filter((v) => v.status === "new");
  const scans = active.filter((j) => j.kind === "radar_scan");
  // Prima scanare a unei piese noi: încă nu e „0 videouri”, e o căutare în curs.
  const scanning = scans.length > 0 || sweep > 0;
  const searching = scanning && data?.length === 0;

  const act = async (video: RadarVideo, action: RadarAction) => {
    setBusy(true);
    try {
      const next = await api.radarAction(video.id, action);
      set((data ?? []).map((v) => (v.id === next.id ? next : v)));
      setChoice(null);
      toast({ title: STATUS[next.status], text: `${video.channel} · ${video.title}` });
    } catch (e) {
      toast({ tone: "error", title: "Acțiunea nu s-a salvat", text: (e as Error).message });
    } finally {
      setBusy(false);
    }
  };
  const scan = async () => {
    const ids = trackId ? [trackId] : (tracks.data ?? []).map((t) => t.track.id);
    if (!ids.length) return;
    try {
      const started = await Promise.all(ids.map((id) => api.scanRadar(id)));
      if (trackId) await reloadJobs();
      setSweep(ids.length);
      const pending = new Set(started.map((j) => j.id));
      const poll = async (tries: number) => {
        const jobs = (await Promise.all(ids.map((id) => api.jobs(id).catch(() => [])))).flat().filter((j) => pending.has(j.id));
        const left = jobs.filter((j) => j.status === "queued" || j.status === "running").length;
        if (left && tries) return void setTimeout(() => void poll(tries - 1), 1500);
        await reload();
        setSweep(0);
        const failed = jobs.filter((j) => j.status === "failed").length;
        if (failed) toast({ tone: "error", title: "Scanarea nu s-a terminat", text: `${plural(failed, "piesă", "piese")} cu eroare` });
      };
      setTimeout(() => void poll(120), 1500);
    } catch (e) {
      toast({ tone: "error", title: "Scanarea nu a pornit", text: (e as Error).message });
    }
  };

  return (
    <>
      <PageHead
        title="Radar" lead="Variante neoficiale găsite pe YouTube, după titlu, durată, descriere și, când se poate, sunet. Tu hotărăști ce facem cu fiecare."
        actions={
          <>
            <SelectField label="Piesa" hideLabel value={trackId ?? ""} onChange={(e) => router.replace(e.target.value ? `/radar?piesa=${e.target.value}` : "/radar")}>
              <option value="">Toate piesele</option>
              {tracks.data?.map(({ track }) => <option key={track.id} value={track.id}>{track.title}</option>)}
            </SelectField>
            <Button icon={RefreshCw} disabled={scanning || !tracks.data} busy={scanning} onClick={() => void scan()}>{trackId ? "Scanează YouTube" : "Scanează tot catalogul"}</Button>
          </>
        }
      />
      <JobProgress title="Căutăm variante neoficiale" jobs={scans} nameOf={() => trackOf(trackId ?? "")?.title ?? "Piesa aleasă"} />
      {error && !data ? <ErrorState message={error} onRetry={() => void reload()} /> : !data ? <Skeleton rows={5} /> : (
        <div className="bt-grid">
          <div className="bt-col" style={place(8)}>
            <Hero trackId={trackId ?? undefined} className="bt-hero--radar" label="Pe scurt">
              <div>
                <p className="bt-hero__tag">{trackId ? (trackOf(trackId)?.title ?? "Piesa aleasă") : "Tot catalogul"}</p>
                <h2 className="bt-hero__title">{searching ? "Căutăm pe YouTube" : open.length === 0 ? "Nimic de verificat" : <><Count value={open.length} format={(n) => plural(n, "video", "videouri")} /> de verificat</>}</h2>
                {(live || scanning) && <p className="mv-radar__live"><i />{scanning ? `Scanăm YouTube${sweep > 1 ? ` · ${plural(sweep, "piesă", "piese")}` : ""}` : `Se încarcă · ${rows.length} din ${all.length}`}</p>}
                {searching || base.length === 0 ? <p className="bt-sub">{searching ? "Videourile găsite apar aici singure." : data.length === 0 ? "Niciun video neoficial găsit până acum." : "Ai hotărât pentru toate videourile găsite."}</p> : (
                  <>
                    <p className="mv-radar__total"><b>{formatCompact(total)}</b><span>vizualizări neoficiale</span></p>
                    <div className="mv-radar__types" role="group" aria-label="Filtrează după variantă">
                      {types.map(([t, n]) => (
                        <button key={t} type="button" className="mv-radar__type" aria-pressed={kind === t} onClick={() => { setKind(kind === t ? null : t); setSeen(0); }}>{VARIANT_LABEL[t]}<b>{n}</b></button>
                      ))}
                    </div>
                  </>
                )}
              </div>
              <RadarDish videos={rows} fresh={live ? rows.at(-1)?.id : arrived[0]} selected={selected?.id} scanning={scanning || live} onSelect={pick} />
            </Hero>
            <section className="bt-card mv-radar" aria-label="Videouri găsite">
              <CardHead icon={ListVideo} title="Videouri găsite" aside={<ChipGroup label="Filtrează videourile" options={FILTERS} value={filter} onChange={(f) => { setFilter(f); setKind(null); setSeen(0); }} />} />
              {all.length === 0 ? (
                <EmptyState icon={Radar} title={searching ? "Căutarea e în curs" : data.length > 0 && filter === "new" ? "Totul e rezolvat" : "Niciun video aici"}>
                  {searching ? "Lista se completează singură când se termină." : data.length === 0 ? "Scanează o piesă ca să căutăm variante neoficiale." : filter === "new" ? "Videourile pentru care ai hotărât sunt sub „Rezolvate”." : "Niciun video nu se potrivește cu filtrul ales."}
                </EmptyState>
              ) : (
                <div className="mv-tablewrap">
                  <table className="mv-table">
                    <thead><tr><th scope="col">Video</th><th scope="col">Variantă</th><th scope="col">Potrivire</th><th scope="col" className="mv-num">Vizualizări</th><th scope="col">Stare</th></tr></thead>
                    <tbody>
                      {rows.map((v) => (
                        <tr key={v.id} className={`is-clickable${v.id === selected?.id ? " is-selected" : ""}${v.id === flash ? " is-flash" : ""}${v.match_pct >= 90 ? " is-strong" : ""}${(live && v.id === rows.at(-1)?.id) || arrived.includes(v.id) ? " is-fresh" : ""}`} onClick={() => pick(v.id)}>
                          <td>
                            <button type="button" className="mv-cell-title mv-cellbtn" aria-pressed={v.id === selected?.id}><b>{v.title}</b><span>{v.channel} · {formatAgo(v.found_at)}</span></button>
                          </td>
                          <td className="mv-nowrap">{VARIANT_LABEL[v.variant_type]}</td>
                          <td><Match value={v.match_pct} /></td>
                          <td className="mv-num">{formatNumber(v.views)}</td>
                          <td><span className={`bt-st${v.status === "new" ? " bt-st--wait" : ""}`}><i />{arrived.includes(v.id) ? "Nou" : STATUS[v.status]}</span></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          </div>
          <div className="bt-col" style={place(4)}>
            {selected ? <VideoDetail key={selected.id} video={selected} track={trackOf(selected.track_id)} busy={busy} onAct={(a) => void act(selected, a)} /> : (
              <section className="bt-card"><p className="bt-sub">Când alegi un video, aici vezi detaliile lui și hotărăști ce facem cu el.</p></section>
            )}
          </div>
        </div>
      )}
    </>
  );
}

function Match({ value }: { value: number }) {
  return <span className="mv-score"><ProgressBar value={value} label="Potrivire" /><span className="mv-mono">{formatPercent(value)}</span></span>;
}

function VideoDetail({ video, track, busy, onAct }: { video: RadarVideo; track: Track | undefined; busy: boolean; onAct: (action: RadarAction) => void }) {
  const done = video.status !== "new";
  const launchable = (GENERATED_TYPES as readonly string[]).includes(video.variant_type);
  return (
    <section className="bt-card mv-detail mv-radar__detail" aria-label="Videoul selectat">
      <div className="mv-media">
        {track && <Cover track={track} size="lg" />}
        <Readout small>YouTube · {formatCompact(video.views)} vizualizări</Readout>
      </div>
      <div>
        <h2 className="mv-h2">{video.title}</h2>
        <p className="mv-sub">
          {video.channel}{video.channel_subscribers !== null && ` · ${formatCompact(video.channel_subscribers)} abonați`}
        </p>
      </div>
      <dl className="mv-specs">
        <dt>Piesa</dt><dd>{track?.title ?? "–"}</dd>
        <dt>Variantă</dt><dd>{VARIANT_LABEL[video.variant_type]}</dd>
        <dt>Potrivire</dt><dd><Match value={video.match_pct} /></dd>
        <dt>Găsit</dt><dd>{formatAgo(video.found_at)}</dd>
      </dl>
      <ul className="mv-why" aria-label="De ce se potrivește">
        {why(video, track).map(([ok, text]) => <li key={text} className={ok ? "is-ok" : ""}><Icon as={ok ? Check : Minus} />{text}</li>)}
      </ul>
      {done ? <p className="mv-sub">Ai hotărât: {STATUS[video.status].toLowerCase()}. Poți schimba oricând decizia.</p> : <p className="mv-sub">Revendicarea trimite încasările videoului către label, iar videoul rămâne online.</p>}
      <div className="mv-stack" style={{ gap: "var(--space-2)" }}>
        <Button variant={done ? "secondary" : "primary"} block icon={BadgeCheck} disabled={busy || video.status === "claimed"} onClick={() => onAct("claim")}>Revendică videoul</Button>
        {launchable && <Launch video={video} />}
        <div className="mv-card__actions">
          <Button icon={Handshake} disabled={busy || video.status === "partner"} onClick={() => onAct("partner")}>Invită canalul</Button>
          <Button icon={ShieldX} disabled={busy || video.status === "takedown"} onClick={() => onAct("takedown")}>Cere ștergerea</Button>
          <Button variant="ghost" icon={EyeOff} disabled={busy || video.status === "ignored"} onClick={() => onAct("ignore")}>Ignoră videoul</Button>
          {/^https:\/\//.test(video.url) && <a className="mv-btn mv-btn--ghost" href={video.url} target="_blank" rel="noreferrer"><Icon as={ExternalLink} />Vezi pe YouTube</a>}
        </div>
      </div>
    </section>
  );
}

const KEYS: Record<VariantType, string[]> = {
  original: [], sped_up: ["sped up", "speed up", "nightcore", "fast"], slowed_reverb: ["slowed", "reverb"], bass_boost: ["bass"],
  acapella: ["acapella", "a capella", "vocals"], karaoke: ["karaoke", "instrumental"], mashup: ["mashup", " x "],
};
const norm = (t: string) => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

function why(video: RadarVideo, track: Track | undefined): [boolean, string][] {
  const title = norm(video.title);
  const words = track ? norm(track.title).split(/\W+/).filter((w) => w.length > 1) : [];
  const hit = words.filter((w) => title.includes(w)).length;
  const key = KEYS[video.variant_type].find((k) => title.includes(k));
  return [
    [words.length > 0 && hit === words.length, words.length === 0 ? "Titlul piesei nu e încărcat" : hit === words.length ? "Titlul piesei apare întreg" : `Titlul piesei apare parțial (${hit} din ${words.length} cuvinte)`],
    [Boolean(key), key ? `Varianta e scrisă în titlu: „${key.trim()}”` : "Varianta nu e scrisă în titlu"],
  ];
}

function Launch({ video }: { video: RadarVideo }) {
  const router = useRouter();
  const toast = useToast();
  const [busy, setBusy] = useState(false);
  const variants = useQuery(`variants:${video.track_id}`, () => api.variants(video.track_id));
  const href = `/piese/${video.track_id}/variante`;
  if (variants.data?.some((v) => v.type === video.variant_type)) return <ButtonLink block icon={WandSparkles} href={href}>Deschide varianta oficială</ButtonLink>;
  const go = async () => {
    setBusy(true);
    try {
      await api.startVariants(video.track_id, { types: [video.variant_type], generate_clips: true, hook_langs: ["ro", "en"] });
      router.push(href);
    } catch (e) {
      toast({ tone: "error", title: "Varianta nu a pornit", text: (e as Error).message });
      setBusy(false);
    }
  };
  return <Button block icon={WandSparkles} busy={busy} disabled={!variants.data} onClick={() => void go()}>Lansează varianta oficială</Button>;
}

function unique(videos: RadarVideo[], trackOf: (id: string) => Track | undefined): RadarVideo[] {
  const fits = (v: RadarVideo) => {
    const t = trackOf(v.track_id);
    return t ? norm(v.title).includes(norm(t.title)) : false;
  };
  const best = new Map<string, RadarVideo>();
  for (const v of videos) {
    const had = best.get(v.youtube_id);
    if (!had || (fits(v) && !fits(had)) || (fits(v) === fits(had) && v.match_pct > had.match_pct)) best.set(v.youtube_id, v);
  }
  return [...best.values()];
}
