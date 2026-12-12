"use client";

import { LoaderCircle, Pause, Play } from "lucide-react";
import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import WaveSurfer from "wavesurfer.js";
import { variantAudio, type AudioKind } from "@/lib/demo-audio";
import { formatTime } from "@/lib/format";
import type { Track, Variant } from "@/lib/types";
import { VARIANT_LABEL } from "@/lib/variants";
import { Icon } from "./icon";
import { Equalizer } from "./readout";

interface PlayerProps {
  track: Track;
  /** null: se aude numai originalul. */
  variant: Variant | null;
  /** Fragmentul marcat pe undă, ca fracțiuni din piesă. */
  band?: { from: number; to: number; label: string } | null;
  onPlayingChange?: (playing: boolean) => void;
}

const KIND_NOTE: Record<AudioKind, string | null> = {
  worker: null,
  upload: "Previzualizare făcută în browser, din masterul tău",
  demo: "Audio demo: fișierul real vine din API",
};

/** Player cu formă de undă (wavesurfer.js) și comparație A/B. Comutarea păstrează locul din piesă. */
export function Player({ track, variant, band, onPlayingChange }: PlayerProps) {
  const holder = useRef<HTMLDivElement>(null);
  const surfer = useRef<WaveSurfer | null>(null);
  const loadedTrack = useRef(track.id);
  const [side, setSide] = useState<"a" | "b">("b");
  const [playing, setPlaying] = useState(false);
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [time, setTime] = useState(0);
  const [duration, setDuration] = useState(0);
  const [kind, setKind] = useState<AudioKind>("worker");
  const current = side === "a" ? null : variant;

  useEffect(() => {
    const css = getComputedStyle(document.documentElement);
    const color = (name: string) => css.getPropertyValue(name).trim();
    const ws = WaveSurfer.create({
      container: holder.current!, height: 84, waveColor: color("--wave"), progressColor: color("--accent"),
      cursorWidth: 0, barWidth: 2, barGap: 1, barRadius: 1, barMinHeight: 2, hideScrollbar: true, dragToSeek: true,
    });
    surfer.current = ws;
    ws.on("play", () => setPlaying(true));
    ws.on("pause", () => setPlaying(false));
    ws.on("finish", () => ws.setTime(0));
    ws.on("timeupdate", setTime);
    ws.on("ready", setDuration);
    return () => {
      surfer.current = null;
      ws.destroy();
    };
  }, []);

  useEffect(() => {
    onPlayingChange?.(playing);
    return () => onPlayingChange?.(false);
  }, [playing, onPlayingChange]);

  // Varianta contează doar prin ce schimbă sunetul: o listă reîncărcată nu repornește playerul.
  const source = [track.id, current?.id ?? "original", JSON.stringify(current?.params ?? null), attempt].join("|");
  const wanted = useRef({ track, current });
  wanted.current = { track, current };
  useEffect(() => {
    const ws = surfer.current;
    if (!ws) return;
    let live = true;
    const sameTrack = loadedTrack.current === wanted.current.track.id;
    const at = sameTrack && ws.getDuration() ? ws.getCurrentTime() / ws.getDuration() : 0;
    const resume = ws.isPlaying();
    loadedTrack.current = wanted.current.track.id;
    setLoading(true);
    setFailed(false);
    variantAudio(wanted.current.track, wanted.current.current)
      .then(async (audio) => {
        if (!live) return;
        ws.pause();
        await ws.load(audio.url);
        if (!live) return;
        ws.seekTo(at);
        setKind(audio.kind);
        setLoading(false);
        if (resume) void ws.play();
      })
      .catch(() => {
        if (!live) return;
        setLoading(false);
        setFailed(true);
      });
    return () => {
      live = false;
    };
  }, [source]);

  const onKeyDown = (e: KeyboardEvent) => {
    const ws = surfer.current;
    const step = { ArrowRight: 5, ArrowUp: 5, ArrowLeft: -5, ArrowDown: -5 }[e.key];
    if (!ws || !step) return;
    e.preventDefault();
    ws.setTime(Math.max(0, Math.min(duration, time + step)));
  };

  const share = duration ? (time / duration) * 100 : 0;
  const note = KIND_NOTE[kind];
  const title = `${track.title} · ${VARIANT_LABEL[current?.type ?? "original"]}`;

  return (
    <section className="mv-player" aria-label="Player">
      <div className="mv-player__meta">
        <span className="mv-nowplaying">
          <Equalizer paused={!playing} />
          <span className="mv-player__title">{title}</span>
        </span>
        <div className="mv-player__side">
          {variant && (
            <div className="mv-seg" role="group" aria-label="Compară">
              <button type="button" aria-pressed={side === "a"} onClick={() => setSide("a")}>A · Original</button>
              <button type="button" aria-pressed={side === "b"} onClick={() => setSide("b")}>B · Variantă</button>
            </div>
          )}
          <span className="mv-time"><b>{formatTime(time)}</b> / {formatTime(duration)}</span>
        </div>
      </div>
      <div className="mv-player__track">
        <button type="button" className="mv-play" aria-label={playing ? "Oprește piesa" : "Redă piesa"} disabled={loading || failed} onClick={() => void surfer.current?.playPause()}>
          {loading ? <Icon as={LoaderCircle} spin /> : <Icon as={playing ? Pause : Play} fill />}
        </button>
        <div>
          <div className="mv-scope">
            <div className="mv-scope__db" aria-hidden="true"><span>0 dB</span><span>−6</span><span>−∞</span><span>−6</span><span>0 dB</span></div>
            <div className="mv-scope__body">
              <div className="mv-scope__fill" style={{ width: `${share}%` }} />
              {band && (
                <div className="mv-scope__band" style={{ left: `${band.from * 100}%`, width: `${(band.to - band.from) * 100}%` }}>
                  <span>{band.label}</span>
                </div>
              )}
              <div
                ref={holder} className="mv-scope__wave" role="slider" tabIndex={0} aria-label="Poziția în piesă" onKeyDown={onKeyDown}
                aria-valuemin={0} aria-valuemax={Math.round(duration)} aria-valuenow={Math.round(time)}
                aria-valuetext={`${formatTime(time)} din ${formatTime(duration)}`} style={{ opacity: loading || failed ? 0 : 1 }}
              />
              {loading && <p className="mv-scope__wait" role="status">Pregătim audio-ul…</p>}
              {failed && (
                <p className="mv-scope__wait" role="alert">
                  Audio-ul nu s-a încărcat.
                  <button type="button" className="mv-toast__link" onClick={() => setAttempt((n) => n + 1)}>Reîncarcă audio-ul</button>
                </p>
              )}
              {!loading && !failed && <div className="mv-scope__head" style={{ left: `${share}%` }} />}
            </div>
          </div>
          <Ruler duration={duration} />
        </div>
      </div>
      {note && !loading && <p className="mv-player__foot">{note}</p>}
    </section>
  );
}

/** Gradații la 10 secunde, cu etichete la 30. Ultima etichetă e durata. */
function Ruler({ duration }: { duration: number }) {
  const at = (sec: number) => `${(sec / duration) * 100}%`;
  const ticks = duration ? Array.from({ length: Math.floor(duration / 10) + 1 }, (_, i) => i * 10) : [];
  return (
    <div className="mv-scope__ruler" aria-hidden="true">
      {ticks.map((t) => <i key={t} className={t % 30 === 0 ? "M" : undefined} style={{ left: at(t) }} />)}
      {ticks.filter((t) => t % 30 === 0 && duration - t > 18).map((t) => (
        <span key={t} className={t === 0 ? "s0" : t % 60 ? "is-half" : undefined} style={{ left: at(t) }}>{formatTime(t)}</span>
      ))}
      {duration > 0 && <span className="se" style={{ left: "100%" }}>{formatTime(duration)}</span>}
    </div>
  );
}
