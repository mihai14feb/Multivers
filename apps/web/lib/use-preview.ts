"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { AudioSource } from "./demo-audio";

export interface Preview {
  /** Ce sună sau se încarcă acum. */
  key: string | null;
  playing: boolean;
  loading: boolean;
  /** 0–1, din fragmentul ascultat. */
  progress: number;
  toggle: (key: string, load: () => Promise<AudioSource>, range?: { from: number; to: number }) => void;
  stop: () => void;
}

/** Un WAV gol. Pornit direct din atingere, deblochează sunetul pe iPhone înainte să fie gata piesa. */
const SILENCE = "data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEARKwAAIhYAQACABAAZGF0YQAAAAA=";
const IDLE = { key: null, playing: false, loading: false, progress: 0 };

/** Ascultare scurtă, câte una odată, cu un singur element audio. */
export function usePreview(onError?: (message: string) => void): Preview {
  const audio = useRef<HTMLAudioElement | null>(null);
  const range = useRef<{ from: number; to: number } | null>(null);
  const turn = useRef(0);
  const [state, setState] = useState<{ key: string | null; playing: boolean; loading: boolean; progress: number }>(IDLE);
  const errorRef = useRef(onError);
  useEffect(() => {
    errorRef.current = onError;
  });

  const stop = useCallback(() => {
    turn.current++;
    audio.current?.pause();
    setState(IDLE);
  }, []);
  useEffect(() => stop, [stop]);

  const element = useCallback(() => {
    if (audio.current) return audio.current;
    const el = new Audio();
    el.addEventListener("timeupdate", () => {
      const from = range.current?.from ?? 0;
      const to = Math.min(range.current?.to ?? Infinity, el.duration || Infinity);
      if (!Number.isFinite(to)) return;
      if (el.currentTime >= to) {
        el.pause();
        setState(IDLE);
        return;
      }
      setState((s) => (s.loading ? s : { ...s, progress: Math.max(0, (el.currentTime - from) / (to - from)) }));
    });
    el.addEventListener("ended", () => setState((s) => (s.loading ? s : IDLE)));
    return (audio.current = el);
  }, []);

  const toggle = useCallback<Preview["toggle"]>(
    (key, load, nextRange) => {
      const el = element();
      if (state.key === key && !state.loading) {
        if (state.playing) el.pause();
        else {
          el.play().catch(() => {
            setState(IDLE);
            errorRef.current?.("Audio-ul nu a pornit. Încearcă din nou.");
          });
        }
        setState((s) => ({ ...s, playing: !s.playing }));
        return;
      }
      if (state.key === key) return stop();
      const mine = ++turn.current;
      range.current = nextRange ?? null;
      setState({ key, playing: false, loading: true, progress: 0 });
      el.src = SILENCE;
      el.play().catch(() => undefined);
      load()
        .then(async ({ url }) => {
          if (mine !== turn.current) return;
          el.src = url;
          // Fragmentul media pornește direct de la secunda cerută.
          if (nextRange) el.addEventListener("loadedmetadata", () => void (el.currentTime = nextRange.from), { once: true });
          await el.play();
          // Între timp ai plecat de pe ecran sau ai pornit altceva.
          if (mine !== turn.current) return;
          setState({ key, playing: true, loading: false, progress: 0 });
        })
        .catch(() => {
          if (mine !== turn.current) return;
          setState(IDLE);
          errorRef.current?.("Audio-ul nu a pornit. Încearcă din nou.");
        });
    },
    [element, state, stop],
  );

  return { ...state, toggle, stop };
}
