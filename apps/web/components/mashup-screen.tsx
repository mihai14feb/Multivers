"use client";

import { ArrowLeftRight, Gauge, ListMusic, Music2, Pause, Play, Shuffle, SlidersHorizontal, Target, type LucideIcon } from "lucide-react";
import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";
import { PageHead } from "@/components/shell/page-head";
import { Button } from "@/components/ui/button";
import { Card, place } from "@/components/ui/card";
import { Count } from "@/components/ui/count";
import { Cover } from "@/components/ui/cover";
import { SelectField, Slider } from "@/components/ui/field";
import { Hero } from "@/components/ui/hero";
import { Icon } from "@/components/ui/icon";
import { ProgressBar, Readout } from "@/components/ui/readout";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/state";
import { useToast } from "@/components/ui/toast";
import { api } from "@/lib/api";
import { arrangement, mashupPreview } from "@/lib/demo-audio";
import { formatPercent, formatSigned, formatTime, plural } from "@/lib/format";
import { barsToSeconds } from "@/lib/harmony";
import { useQuery } from "@/lib/hooks";
import type { MashupFit, MashupMode, Track } from "@/lib/types";
import { usePreview } from "@/lib/use-preview";

const MODES: { id: MashupMode; title: string; text: string }[] = [
  { id: "vocals_a_instrumental_b", title: "Vocea A + instrumental B", text: "Vocea primei piese, peste instrumentalul celei de-a doua." },
  { id: "alternate_choruses", title: "Refrene alternate", text: "Refrenele celor două piese vin pe rând, cu tranziții pe bătaie." },
];
const BARS = [4, 8, 16, 32];

export function MashupScreen() {
  const router = useRouter();
  const toast = useToast();
  const tracks = useQuery("tracks", api.tracks);
  // Doar piesele deja analizate au tempo și tonalitate de potrivit.
  const usable = useMemo(() => (tracks.data ?? []).map((t) => t.track).filter((t) => t.bpm && t.key && t.duration_sec), [tracks.data]);
  const [aId, setA] = useState<string | null>(null);
  const [bId, setB] = useState<string | null>(null);
  const [mode, setMode] = useState<MashupMode>("vocals_a_instrumental_b");
  const [bars, setBars] = useState(16);
  const [start, setStart] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const preview = usePreview((message) => toast({ tone: "error", title: "Tranziția nu se aude", text: message }));

  const a = usable.find((t) => t.id === aId) ?? usable.find((t) => t.id === "trk_noapte") ?? usable[0];
  const fits = useQuery(a ? `fits:${a.id}` : null, () => api.mashupFits(a!.id));
  const ranked = fits.data?.flatMap((fit) => {
    const track = usable.find((t) => t.id === fit.track_b_id);
    return track ? [{ fit, track }] : [];
  });
  const pair = ranked?.find((r) => r.track.id === bId) ?? ranked?.[0];

  if (tracks.error && !tracks.data) return <><Head /><ErrorState message={tracks.error} onRetry={() => void tracks.reload()} /></>;
  if (!tracks.data) return <><Head /><Skeleton rows={3} height={120} /></>;
  if (!a || usable.length < 2) return <><Head /><EmptyState icon={Shuffle} title="Ai nevoie de două piese analizate">Încarcă încă un master, apoi revino aici.</EmptyState></>;

  const duration = a.duration_sec!;
  const transition = barsToSeconds(bars, a.bpm!);
  const latest = Math.max(0, Math.floor(duration - transition));
  const startSec = Math.min(start ?? Math.round(duration * 0.235), latest);

  const pick = (next: { a?: string; b?: string }) => {
    preview.stop();
    if (next.a) {
      setA(next.a);
      setStart(null);
    }
    if (next.b !== undefined || next.a) setB(next.b ?? null);
  };
  const create = async () => {
    if (!pair) return;
    setBusy(true);
    try {
      await api.createMashup({ track_a_id: a.id, track_b_id: pair.track.id, mode, transition_bars: bars, start_sec: startSec });
      toast({ title: "Mashup-ul se generează", text: "Îl găsești la variantele piesei A. Trece și el pe la artist, pentru aprobare." });
      router.push(`/piese/${a.id}/variante`);
    } catch (e) {
      toast({ tone: "error", title: "Mashup-ul nu a pornit", text: (e as Error).message });
      setBusy(false);
    }
  };
  const listen = () => pair && preview.toggle("mashup", () => mashupPreview(a, pair.track, { startSec, transitionSec: transition }));

  return (
    <>
      <Head
        pair={pair && [a, pair.track]}
        actions={
          <>
            <Button icon={preview.playing ? Pause : Play} iconFill busy={preview.loading} disabled={!pair} onClick={listen}>{preview.playing ? "Oprește tranziția" : "Ascultă tranziția"}</Button>
            <Button variant="primary" icon={Shuffle} busy={busy} disabled={!pair} onClick={() => void create()}>Generează mashup</Button>
          </>
        }
      />
      {fits.error ? <ErrorState message={fits.error} onRetry={() => void fits.reload()} /> : !pair ? <Skeleton rows={2} height={120} /> : (
        <div className="bt-grid">
          <Fit fit={pair.fit} bars={bars} transition={transition} />
          <Hero trackId={a.id} label="Cum se leagă piesele" className="bt-hero--lanes">
            <Lane name="A" track={a} bpm={a.bpm!} start={startSec} length={transition} total={duration} from={0} />
            <Lane name="B" track={pair.track} bpm={pair.fit.target_bpm} start={startSec} length={transition} total={duration} from={startSec} />
            {preview.key === "mashup" && <p className="bt-sub" role="status">Audio demo: previzualizarea e compusă în browser. Mashup-ul real îl face worker-ul audio.</p>}
          </Hero>
          <Card icon={ListMusic} title="Piesa B" span={7} aside={<Button size="sm" icon={ArrowLeftRight} onClick={() => pick({ a: pair.track.id, b: a.id })}>Inversează piesele</Button>}>
            <p className="bt-sub">Ordonate după cât de bine se potrivesc cu {a.title}.</p>
            <div className="mv-choices">
              {ranked!.map(({ fit, track }) => (
                <label key={track.id} className="mv-choice mv-choice--track">
                  <input type="radio" name="piesa-b" className="mv-radio" checked={track.id === pair.track.id} onChange={() => pick({ b: track.id })} />
                  <Cover track={track} />
                  <div><b>{track.title}</b><span>{Math.round(track.bpm!)} BPM · {track.key}</span></div>
                  <span className="mv-score"><ProgressBar value={fit.score_pct} label={`Potrivirea cu ${track.title}`} /><span className="mv-mono">{formatPercent(fit.score_pct)}</span></span>
                </label>
              ))}
            </div>
          </Card>
          <Card icon={SlidersHorizontal} title="Structură" span={5}>
            <SelectField label="Piesa A" value={a.id} onChange={(e) => pick({ a: e.target.value })}>
              {usable.map((t) => <option key={t.id} value={t.id}>{t.title}</option>)}
            </SelectField>
            <div className="mv-choices" role="group" aria-label="Structură">
              {MODES.map((m) => (
                <label key={m.id} className="mv-choice">
                  <input type="radio" name="structura" className="mv-radio" checked={m.id === mode} onChange={() => setMode(m.id)} />
                  <div><b>{m.title}</b><span>{m.text}</span></div>
                </label>
              ))}
            </div>
            <SelectField label="Tranziție" value={bars} onChange={(e) => { preview.stop(); setBars(Number(e.target.value)); }}>
              {BARS.map((n) => <option key={n} value={n}>{plural(n, "măsură", "măsuri")}</option>)}
            </SelectField>
            <Slider label="Începe la" min={0} max={latest} value={startSec} display={formatTime(startSec)} onChange={(v) => { preview.stop(); setStart(v); }} />
          </Card>
        </div>
      )}
    </>
  );
}

function Head({ pair, actions }: { pair?: [Track, Track]; actions?: React.ReactNode }) {
  if (!pair) return <PageHead title="Mashup" lead="Alege două piese. Le aducem la același tempo și le legăm pe bătaie." />;
  return (
    <header className="mv-head">
      <div className="mv-titlerow">
        <div className="mv-coverpair"><Cover track={pair[0]} size="lg" /><Cover track={pair[1]} size="lg" /></div>
        <div><h1>Mashup</h1><p className="mv-lead">{pair[0].title} × {pair[1].title}</p></div>
      </div>
      {actions && <div className="mv-row">{actions}</div>}
    </header>
  );
}

function Fit({ fit, bars, transition }: { fit: MashupFit; bars: number; transition: number }) {
  return (
    <section className="bt-card bt-trio" style={place(12)} aria-label="Potrivirea pieselor">
      <Fact icon={Gauge} title="Tempo comun" note={`piesa B se schimbă cu ${formatSigned(fit.b_tempo_change_pct, "%").replace(".", ",")}`}><Count value={Math.round(fit.target_bpm)} /> BPM</Fact>
      <Fact icon={Music2} title="Tonalități" note={fit.keys_compatible ? "se potrivesc" : "nu se potrivesc, pot suna disonant"}>{fit.key_a} + {fit.key_b}</Fact>
      <Fact icon={Target} title="Potrivire" note={`tranziție de ${plural(bars, "măsură", "măsuri")}, ${Math.round(transition)} s`}><Count value={Math.round(fit.score_pct)} format={formatPercent} /></Fact>
    </section>
  );
}

function Fact({ icon, title, note, children }: { icon: LucideIcon; title: string; note: string; children: React.ReactNode }) {
  return (
    <div className="bt-fact">
      <span className="bt-chipicon"><Icon as={icon} /></span>
      <div><small>{title}</small><b>{children}</b><p className="bt-sub">{note}</p></div>
    </div>
  );
}

const LANE_BARS = 160;

/** Unde sună fiecare piesă. Desenul e o schiță a structurii, nu unda reală: pe aceea o face worker-ul. */
function Lane({ name, track, bpm, start, length, total, from }: { name: string; track: Track; bpm: number; start: number; length: number; total: number; from: number }) {
  return (
    <div className="mv-lane">
      <div className="mv-lanehead">
        <Cover track={track} size="md" />
        <div><b>{name} · {track.title}</b><div className="mv-teles"><Readout small>{Math.round(bpm)} BPM</Readout><Readout small>{track.key}</Readout></div></div>
      </div>
      <div className="mv-scope mv-scope--lane" aria-hidden="true">
        <div className="mv-scope__body">
          <div className="mv-scope__band mv-scope__band--x" style={{ left: `${(start / total) * 100}%`, width: `${Math.min(100 - (start / total) * 100, (length / total) * 100)}%` }}>
            <span>Tranziție · {formatTime(start)}</span>
          </div>
          <div className="mv-lanebars">
            {Array.from({ length: LANE_BARS }, (_, i) => {
              const at = i / LANE_BARS;
              const mix = arrangement(at);
              const energy = (mix.drums + mix.bass + mix.pad + mix.voice) / 4;
              return <i key={i} className={at * total >= from ? "p" : undefined} style={{ height: `${8 + energy * (64 + 18 * Math.sin(i * 2.4))}%` }} />;
            })}
          </div>
        </div>
      </div>
    </div>
  );
}
