"use client";

import { LoaderCircle, Pause, Play } from "lucide-react";
import { useCallback, useEffect, useRef, useState, type KeyboardEvent, type PointerEvent, type ReactNode } from "react";
import { Icon } from "@/components/ui/icon";
import { fileUrl } from "@/lib/api";
import { judgeWords, peaksOf, shownPct } from "@/lib/evidence";
import { formatDay, formatNumber, formatPercent, formatTime, plural } from "@/lib/format";
import { AUDIO_CONFIRMED_PCT, pitchWords, PROOF_LABEL, proofOf, speedWords, type Proof } from "@/lib/radar";
import type { RadarVideo, Track } from "@/lib/types";

/** Panoul „Dovada”: ce a găsit radarul la sunet și cele două înregistrări, ca omul să compare cu urechea. */
export function Evidence({ video, track }: { video: RadarVideo; track: Track | undefined }) {
  const facts: [string, string][] = [["Vizualizări", formatNumber(video.views)]];
  if (video.published_at) facts.push(["Urcat", formatDay(video.published_at)]);
  if (video.duration_sec) facts.push(["Durată", formatTime(video.duration_sec)]);
  return (
    <div className="ev-panel">
      <header className="ev-head">
        <h2>{video.title}</h2>
        <p>{video.channel}{video.channel_subscribers != null && ` · ${plural(video.channel_subscribers, "abonat", "abonați")}`}</p>
        <dl className="ev-facts">{facts.map(([name, value]) => <div key={name}><dt>{name}</dt><dd>{value}</dd></div>)}</dl>
      </header>
      <Verdict video={video} />
      {video.has_clip ? <Compare video={video} track={track} /> : proofOf(video) !== "unheard" && (
        <p className="ev-note">Bucata ascultată de radar nu e pe acest calculator, deci nu o poți compara aici cu originalul.</p>
      )}
    </div>
  );
}

const MEANING: Record<Proof, string | null> = {
  confirmed: null,
  weak: "Nu ajunge la prag, deci nu e confirmat. Ascultă videoul înainte să hotărăști.",
  different: "Poate fi un cover, un remix sau altă piesă cu același titlu.",
  unheard: "Radarul l-a găsit după titlu și descriere. Sunetul nu e comparat încă cu originalul.",
};

/** Al doilea ascultător poate confirma și un video la care amprenta a rămas sub prag sau n-a ieșit deloc. */
function meaningOf(video: RadarVideo, proof: Proof): string | null {
  const byFingerprint = video.audio_pct != null && video.audio_pct >= AUDIO_CONFIRMED_PCT;
  if (proof !== "confirmed" || byFingerprint) return MEANING[proof];
  return `Al doilea ascultător a recunoscut aceeași înregistrare${video.audio_pct != null ? ", deși amprenta audio a rămas sub prag" : ""}.`;
}

function Verdict({ video }: { video: RadarVideo }) {
  const proof = proofOf(video);
  const meaning = meaningOf(video, proof);
  // Când fraza spune deja cine a confirmat, nu mai repetăm dedesubt.
  const judge = proof === "unheard" || (proof === "confirmed" && meaning) ? null : judgeWords(video.audio_judge);
  // Viteza și înălțimea au sens doar dacă e aceeași înregistrare, ca în lista din Radar.
  const speed = proof === "confirmed" ? speedWords(video.audio_speed) : null;
  const pitch = proof === "confirmed" ? pitchWords(video.audio_pitch) : null;
  return (
    <section className={`ev-verdict ev-verdict--${proof}`} aria-label="Dovada">
      <h3><i aria-hidden="true" />{PROOF_LABEL[proof]}</h3>
      {video.audio_pct != null && <Meter pct={video.audio_pct} />}
      {meaning && <p>{meaning}</p>}
      {(speed || pitch || judge) && (
        <dl>
          {speed && <div><dt>Viteză</dt><dd>{speed}</dd></div>}
          {pitch && <div><dt>Înălțime</dt><dd>{pitch}</dd></div>}
          {judge && <div><dt>{proof === "confirmed" ? "Confirmat de" : "Comparat de"}</dt><dd>{judge}</dd></div>}
        </dl>
      )}
    </section>
  );
}

function Meter({ pct }: { pct: number }) {
  const shown = shownPct(pct);
  return (
    <div className={pct >= AUDIO_CONFIRMED_PCT ? "ev-match is-passed" : "ev-match"}>
      <p><b>{formatPercent(shown)}</b> asemănare cu înregistrarea oficială</p>
      <div
        className="ev-meter" role="meter" aria-label="Asemănarea sunetului cu înregistrarea oficială" aria-valuemin={0} aria-valuemax={100} aria-valuenow={shown}
        aria-valuetext={`${formatPercent(shown)}, pragul de confirmare e ${formatPercent(AUDIO_CONFIRMED_PCT)}`}
      >
        <span style={{ width: `${pct}%` }} />
        <i style={{ left: `${AUDIO_CONFIRMED_PCT}%` }} />
      </div>
      <small style={{ marginLeft: `${AUDIO_CONFIRMED_PCT}%` }} aria-hidden="true">prag {formatPercent(AUDIO_CONFIRMED_PCT)}</small>
    </div>
  );
}

/** Cele două înregistrări, una sub alta. Când pornește una, cealaltă se oprește și își păstrează locul. */
function Compare({ video, track }: { video: RadarVideo; track: Track | undefined }) {
  const sounding = useRef<HTMLAudioElement | null>(null);
  const onStart = useCallback((audio: HTMLAudioElement) => {
    if (sounding.current !== audio) sounding.current?.pause();
    sounding.current = audio;
  }, []);
  return (
    <section className="ev-compare" aria-label="Compară cu urechea">
      <h3>Compară cu urechea</h3>
      <Sound side="clip" src={fileUrl.radarClip(video.id)} onStart={onStart} name="Bucata din video" object="bucata din video" />
      <Sound side="master" src={fileUrl.master(video.track_id)} onStart={onStart} name={track ? `Originalul · ${track.artist}` : "Originalul"} object="originalul">
        Radarul nu spune din ce loc al piesei e bucata. Caută locul pe linia originalului.
      </Sound>
    </section>
  );
}

interface SoundProps {
  side: "clip" | "master";
  src: string;
  name: string;
  /** Ce redă butonul: „Redă originalul”. */
  object: string;
  onStart: (audio: HTMLAudioElement) => void;
  children?: ReactNode;
}

function Sound({ side, src, name, object, onStart, children }: SoundProps) {
  const audio = useRef<HTMLAudioElement>(null);
  const line = useRef<HTMLDivElement>(null);
  const [phase, setPhase] = useState<"paused" | "loading" | "playing">("paused");
  const [problem, setProblem] = useState<"missing" | "failed" | null>(null);
  const [heard, setHeard] = useState(false);
  const [time, setTime] = useState(0);
  const [length, setLength] = useState(0);
  const peaks = usePeaks(src, heard);
  const on = phase !== "paused";

  /** Linia se mută direct, la fiecare cadru; React află doar când se schimbă secunda. */
  const paint = useCallback(() => {
    const { currentTime = 0, duration = 0 } = audio.current ?? {};
    line.current?.style.setProperty("--at", String(Number.isFinite(duration) && duration > 0 ? currentTime / duration : 0));
    setTime(Math.floor(currentTime));
  }, []);
  useEffect(() => {
    if (phase !== "playing") return;
    let frame = requestAnimationFrame(function next() {
      paint();
      frame = requestAnimationFrame(next);
    });
    return () => cancelAnimationFrame(frame);
  }, [phase, paint]);
  useEffect(() => {
    const el = audio.current;
    return () => el?.pause();
  }, []);

  const toggle = () => {
    const el = audio.current!;
    if (on) el.pause();
    else el.play().catch(() => undefined); // un fișier stricat ajunge la onError
  };
  const onError = async () => {
    setPhase("paused");
    const status = await fetch(src, { headers: { Range: "bytes=0-0" } }).then((r) => (void r.body?.cancel(), r.status), () => 0);
    setProblem(status === 404 ? "missing" : "failed");
  };
  const reload = () => {
    setProblem(null);
    audio.current?.load();
  };
  const seek = (seconds: number) => {
    if (!length) return;
    audio.current!.currentTime = Math.max(0, Math.min(length, seconds));
    paint();
  };
  const seekAt = (e: PointerEvent<HTMLDivElement>) => {
    const box = e.currentTarget.getBoundingClientRect();
    seek(((e.clientX - box.left) / box.width) * length);
  };
  const onKeyDown = (e: KeyboardEvent) => {
    const step = side === "clip" ? 1 : 5;
    const to = { ArrowRight: time + step, ArrowUp: time + step, ArrowLeft: time - step, ArrowDown: time - step, Home: 0, End: length }[e.key];
    if (to === undefined) return;
    e.preventDefault();
    seek(to);
  };

  return (
    <div className={`ev-sound ev-sound--${side}${on ? " is-on" : ""}`}>
      <audio
        ref={audio} src={src} preload="metadata" onLoadedMetadata={(e) => setLength(Number.isFinite(e.currentTarget.duration) ? e.currentTarget.duration : 0)}
        onPlay={(e) => { onStart(e.currentTarget); setPhase("loading"); }} onPlaying={() => { setPhase("playing"); setHeard(true); }} onWaiting={() => setPhase("loading")}
        onPause={() => setPhase("paused")} onEnded={() => seek(0)} onTimeUpdate={paint} onError={() => void onError()}
      />
      <button type="button" className="ev-play" aria-label={`${on ? "Oprește" : "Redă"} ${object}`} aria-busy={phase === "loading" || undefined} disabled={problem !== null} onClick={toggle}>
        <Icon as={phase === "loading" ? LoaderCircle : on ? Pause : Play} fill={phase !== "loading"} spin={phase === "loading"} />
      </button>
      <div className="ev-sound__body">
        <p className="ev-sound__name"><b>{name}</b>{!problem && length > 0 && <span><em>{formatTime(time)}</em> / {formatTime(length)}</span>}</p>
        {problem === "missing" ? <p className="ev-note">Nu e pe acest calculator, deci nu se poate asculta aici.</p> : problem === "failed" ? (
          <p className="ev-error" role="alert">Sunetul nu s-a încărcat. <button type="button" onClick={reload}>Reîncarcă {object}</button></p>
        ) : (
          <>
            <div
              ref={line} className="ev-line" role="slider" tabIndex={length ? 0 : -1} aria-label={`${name}: locul redat`} aria-disabled={!length}
              aria-valuemin={0} aria-valuemax={Math.floor(length)} aria-valuenow={time} aria-valuetext={`${formatTime(time)} din ${formatTime(length)}`} onKeyDown={onKeyDown}
              onPointerDown={(e) => { e.currentTarget.setPointerCapture(e.pointerId); seekAt(e); }} onPointerMove={(e) => e.buttons > 0 && seekAt(e)}
            >
              {peaks ? <><Wave peaks={peaks} /><Wave peaks={peaks} played /></> : <span className="ev-rail"><i /></span>}
            </div>
            {children && <p className="ev-note">{children}</p>}
          </>
        )}
      </div>
    </div>
  );
}

const BARS = 64;

function Wave({ peaks, played }: { peaks: number[]; played?: boolean }) {
  const path = peaks.map((p, i) => `M${i + 0.5} ${50 - Math.max(3, p * 46)}V${50 + Math.max(3, p * 46)}`).join("");
  return <svg className={played ? "ev-wave is-played" : "ev-wave"} viewBox={`0 0 ${BARS} 100`} preserveAspectRatio="none" aria-hidden="true"><path d={path} /></svg>;
}

/** Forma de undă, din fișierul adevărat, după prima redare. Dacă nu se poate decoda, rămâne linia simplă. */
function usePeaks(src: string, wanted: boolean): number[] | null {
  const [peaks, setPeaks] = useState<number[] | null>(null);
  useEffect(() => {
    if (!wanted) return;
    const gone = new AbortController();
    const read = async () => {
      const res = await fetch(src, { signal: gone.signal });
      if (!res.ok) return;
      const sound = await new OfflineAudioContext(1, 1, 8000).decodeAudioData(await res.arrayBuffer());
      if (!gone.signal.aborted) setPeaks(peaksOf(sound.getChannelData(0), BARS));
    };
    read().catch(() => undefined);
    return () => gone.abort();
  }, [src, wanted]);
  return peaks;
}
