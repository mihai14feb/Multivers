"use client";

import { BadgeCheck, EyeOff, ExternalLink, Handshake, ListVideo, Radar, RefreshCw, SearchX, ShieldX } from "lucide-react";
import { useRouter } from "next/navigation";
import { useCallback, useDeferredValue, useEffect, useMemo, useRef, useState } from "react";
import { RadarDish } from "@/components/radar-dish";
import { ClaimAll } from "@/components/radar/claim-all";
import { Evidence } from "@/components/radar/evidence";
import { STATUS, VideoFilters, VideoList } from "@/components/radar/video-list";
import { PageHead } from "@/components/shell/page-head";
import { Button } from "@/components/ui/button";
import { CardHead, place } from "@/components/ui/card";
import { Count } from "@/components/ui/count";
import { SelectField } from "@/components/ui/field";
import { Hero } from "@/components/ui/hero";
import { Icon } from "@/components/ui/icon";
import { JobProgress } from "@/components/ui/job-progress";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/state";
import { useToast } from "@/components/ui/toast";
import { api } from "@/lib/api";
import { formatCompact, plural } from "@/lib/format";
import { useQuery, useTrackJobs } from "@/lib/hooks";
import { compactPlural } from "@/lib/overview";
import { filterVideos, isCandidate, isConfirmed, summaryOf, uniqueVideos, type RadarFilter, type RadarSummary } from "@/lib/radar";
import type { RadarAction, RadarVideo } from "@/lib/types";

/** Cât timp dovada nu e aleasă de om (null), lista începe cu videourile confirmate, dacă sunt. */
type PickedFilter = Omit<RadarFilter, "proof"> & { proof: RadarFilter["proof"] | null };
const START: PickedFilter = { text: "", state: "new", type: "all", proof: null, sort: "views" };

export function RadarScreen({ trackId }: { trackId: string | null }) {
  const router = useRouter();
  const tracks = useQuery("tracks", api.tracks);
  const { data: found, error, reload, set } = useQuery(`radar:${trackId}`, () => api.radar(trackId ?? undefined), 10_000);
  const data = useMemo(() => found && uniqueVideos(found), [found]);
  const { jobs, active, reload: reloadJobs } = useTrackJobs(trackId, () => void reload());
  const [picked, setPicked] = useState<PickedFilter>(START);
  const [choice, setChoice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const detail = useRef<HTMLDivElement>(null);
  const panel = useRef<HTMLElement>(null);
  const toast = useToast();

  const trackOf = (id: string) => tracks.data?.find((t) => t.track.id === id)?.track;
  const anyProof = data?.some((v) => v.status === "new" && isConfirmed(v)) ? "confirmed" : "all";
  const proof = picked.proof ?? anyProof;
  const filter = useMemo<RadarFilter>(() => ({ ...picked, proof }), [picked, proof]);
  // Scrisul în căutare rămâne fluent și la sute de rânduri: lista vine imediat după.
  const text = useDeferredValue(filter.text);
  const shown = useMemo(() => ({ ...filter, text }), [filter, text]);
  const rows = useMemo(() => filterVideos(data ?? [], shown), [data, shown]);
  const summary = useMemo(() => summaryOf(data ?? []), [data]);
  const selected = data?.find((v) => v.id === choice) ?? rows[0];
  // Ce s-a ales singur rămâne ales: o reîmprospătare nu schimbă videoul sub mâna omului și nu-i oprește sunetul.
  const first = rows[0]?.id;
  useEffect(() => {
    if (first) setChoice((c) => c ?? first);
  }, [first, choice]);
  const claimable = rows.filter((v) => v.status === "new" && isConfirmed(v));
  const scans = active.filter((j) => j.kind === "radar_scan");
  // Prima scanare a unei piese noi: încă nu e „0 videouri”, e o căutare în curs.
  const lastScan = jobs.filter((j) => j.kind === "radar_scan").sort((a, b) => b.created_at.localeCompare(a.created_at))[0];
  const searching = scans.length > 0 && data?.length === 0;

  const change = (patch: Partial<RadarFilter>) => {
    setPicked({ ...filter, ...patch });
    setChoice(null);
  };
  /** Ai început să lucrezi: de aici, lista nu mai trece singură de la „Confirmate” la „Toate”. */
  const settle = useCallback(() => setPicked((p) => (p.proof ? p : { ...p, proof: anyProof })), [anyProof]);
  const select = useCallback((id: string) => {
    setChoice(id);
    settle();
    // Pe ecran îngust, dovada stă deasupra listei: fără asta, o atingere n-ar schimba nimic vizibil.
    const box = detail.current?.getBoundingClientRect();
    if (box && box.bottom < 80) detail.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [settle]);

  const act = async (video: RadarVideo, action: RadarAction) => {
    setBusy(true);
    settle();
    const at = rows.indexOf(video);
    try {
      const next = await api.radarAction(video.id, action);
      set((found ?? []).map((v) => (v.id === next.id ? next : v)));
      const after = rows[at + 1] ?? rows[at - 1] ?? video;
      setChoice((c) => (c === video.id ? after.id : c)); // treci la următorul din listă, dacă omul n-a ales deja altul
      toast({ title: STATUS[next.status], text: `${video.channel} · ${video.title}` });
    } catch (e) {
      toast({ tone: "error", title: "Acțiunea nu s-a salvat", text: (e as Error).message });
    } finally {
      setBusy(false);
      // Butonul apăsat s-a dezactivat și a pierdut focusul: tastatura continuă din panou.
      if (document.activeElement === document.body) panel.current?.focus({ preventScroll: true });
    }
  };
  const scan = async () => {
    if (!trackId) return;
    try {
      await api.scanRadar(trackId);
      await reloadJobs();
    } catch (e) {
      toast({ tone: "error", title: "Scanarea nu a pornit", text: (e as Error).message });
    }
  };

  return (
    <>
      <PageHead
        title="Radar" lead="Căutăm pe YouTube variante neoficiale, apoi ascultăm fiecare video și îl comparăm cu masterul. În cifre intră doar ce e confirmat după sunet."
        actions={
          <>
            <SelectField label="Piesa" hideLabel value={trackId ?? ""} onChange={(e) => router.replace(e.target.value ? `/radar?piesa=${e.target.value}` : "/radar")}>
              <option value="">Toate piesele</option>
              {tracks.data?.map(({ track }) => <option key={track.id} value={track.id}>{track.title}</option>)}
            </SelectField>
            <Button icon={RefreshCw} disabled={!trackId || scans.length > 0} busy={scans.length > 0} title={trackId ? undefined : "Alege întâi piesa, din listă"} onClick={() => void scan()}>Scanează YouTube</Button>
          </>
        }
      />
      <JobProgress title="Căutăm variante neoficiale" jobs={scans} nameOf={() => trackOf(trackId ?? "")?.title ?? "Piesa aleasă"} />
      {scans.length === 0 && lastScan?.status === "failed" && (
        <ErrorState title="Ultima scanare nu s-a terminat" message={lastScan.error ?? "YouTube n-a răspuns. Încearcă din nou."} />
      )}
      {error && !data ? <ErrorState message={error} onRetry={() => void reload()} /> : !data ? <Skeleton rows={5} /> : (
        <div className="bt-grid rd-grid">
          <div className="bt-col" style={place(8)}>
            <Hero trackId={trackId ?? undefined} className="bt-hero--radar" label="Pe scurt">
              <Headline name={trackId ? (trackOf(trackId)?.title ?? "Piesa aleasă") : "Tot catalogul"} summary={summary} videos={data} empty={data.length === 0} searching={searching} />
              <RadarDish videos={data} selected={selected?.id} scanning={scans.length > 0} onSelect={select} />
            </Hero>
            <section className="bt-card rd-videos" aria-label="Videouri găsite">
              <CardHead icon={ListVideo} title="Videouri găsite" aside={<ClaimAll videos={claimable} onStart={settle} onDone={() => void reload()} />} />
              {data.length > 0 && <VideoFilters videos={data} filter={filter} onChange={change} />}
              {rows.length > 0 ? (
                <VideoList view={JSON.stringify(shown)} rows={rows} selected={selected?.id} showStatus={shown.state !== "new"} sort={shown.sort} onSort={(sort) => change({ sort })} onSelect={select} />
              ) : data.length === 0 ? (
                <EmptyState icon={Radar} title={searching ? "Căutarea e în curs" : "Niciun video aici"}>{searching ? "Lista se completează singură când se termină." : "Scanează o piesă ca să căutăm variante neoficiale."}</EmptyState>
              ) : shown.proof === "confirmed" && shown.state === "new" && !shown.text && shown.type === "all" ? (
                <EmptyState icon={BadgeCheck} title="Ai hotărât pentru toate confirmatele" action={<Button onClick={() => change({ state: "handled" })}>Arată-le pe cele rezolvate</Button>}>Ce mai confirmă radarul apare aici singur.</EmptyState>
              ) : (
                <EmptyState icon={SearchX} title="Niciun video nu se potrivește" action={<Button onClick={() => change({ text: "", state: "all", type: "all", proof: "all" })}>Arată toate videourile</Button>}>Schimbă filtrele de mai sus. Videourile pentru care ai hotărât sunt la „Rezolvate”.</EmptyState>
              )}
            </section>
          </div>
          <div className="bt-col" style={place(4)}>
            <div ref={detail} className="rd-side">
              {selected ? (
                <section ref={panel} tabIndex={-1} className="bt-card mv-detail" aria-label="Videoul selectat">
                  <Evidence key={selected.id} video={selected} track={trackOf(selected.track_id)} />
                  <VideoActions video={selected} busy={busy} onAct={(a) => void act(selected, a)} />
                </section>
              ) : <section className="bt-card"><p className="bt-sub">Când alegi un video, aici vezi dovada și hotărăști ce facem cu el.</p></section>}
            </div>
          </div>
        </div>
      )}
    </>
  );
}

/** Cifrele de sus. Titlul numără doar variantele confirmate; candidații și reîncărcările originalului stau separat. */
function Headline({ name, summary, videos, empty, searching }: { name: string; summary: RadarSummary; videos: RadarVideo[]; empty: boolean; searching: boolean }) {
  const { variants, reuploads } = summary;
  const waiting = videos.filter((v) => v.status === "new" && isCandidate(v)).length;
  const claimed = videos.filter((v) => v.status === "claimed").length;
  return (
    <div>
      <p className="bt-hero__tag">{name}</p>
      <h2 className="bt-hero__title">
        {searching ? "Căutăm pe YouTube" : variants.videos === 0 ? "Nimic confirmat încă" : <><Count value={variants.videos} format={(n) => plural(n, "variantă confirmată", "variante confirmate")} /> după sunet</>}
      </h2>
      {empty ? <p className="bt-sub">{searching ? "Videourile găsite apar aici singure." : "Niciun video neoficial găsit până acum."}</p> : (
        <dl className="rd-facts">
          {variants.videos > 0 && <><div className="is-proof"><dt>vizualizări</dt><dd><Count value={variants.views} format={formatCompact} /></dd></div><div className="is-proof"><dt>{variants.channels === 1 ? "canal" : "canale"}</dt><dd><Count value={variants.channels} /></dd></div></>}
          <div><dt>{waiting === 1 ? "candidat" : "candidați"} de ascultat</dt><dd><Count value={waiting} /></dd></div>
          {claimed > 0 && <div><dt>{claimed === 1 ? "revendicat" : "revendicate"}</dt><dd><Count value={claimed} /></dd></div>}
        </dl>
      )}
      {reuploads.videos > 0 && <p className="bt-sub">Separat, {plural(reuploads.videos, "reîncărcare", "reîncărcări")} ale originalului, cu {compactPlural(reuploads.views, "vizualizare", "vizualizări")}.</p>}
    </div>
  );
}

function VideoActions({ video, busy, onAct }: { video: RadarVideo; busy: boolean; onAct: (action: RadarAction) => void }) {
  const done = video.status !== "new";
  const confirmed = isConfirmed(video);
  return (
    <div className="rd-actions">
      <Button variant={done || !confirmed ? "secondary" : "primary"} block icon={BadgeCheck} disabled={busy || video.status === "claimed"} onClick={() => onAct("claim")}>Revendică videoul</Button>
      <p className="mv-sub">
        {done ? `Ai hotărât: ${STATUS[video.status].toLowerCase()}. Poți schimba oricând decizia.`
          : confirmed ? "Îl marchezi pentru revendicare prin Content ID. Videoul rămâne online."
          : "Nu e confirmat după sunet. Ascultă-l pe YouTube înainte să-l revendici."}
      </p>
      <div className="mv-card__actions">
        <Button icon={Handshake} disabled={busy || video.status === "partner"} onClick={() => onAct("partner")}>Invită canalul</Button>
        <Button icon={ShieldX} disabled={busy || video.status === "takedown"} onClick={() => onAct("takedown")}>Cere ștergerea</Button>
        <Button variant="ghost" icon={EyeOff} disabled={busy || video.status === "ignored"} onClick={() => onAct("ignore")}>Ignoră videoul</Button>
        {/^https:\/\//.test(video.url) && <a className="mv-btn mv-btn--ghost" href={video.url} target="_blank" rel="noreferrer"><Icon as={ExternalLink} />Vezi pe YouTube</a>}
      </div>
    </div>
  );
}
