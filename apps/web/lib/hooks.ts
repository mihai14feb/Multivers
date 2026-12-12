"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, watchJob } from "./api";
import type { Job, JobEvent } from "./types";

export interface Query<T> {
  data: T | undefined;
  error: string | null;
  reload: () => Promise<void>;
  /** Pune direct rezultatul unei modificări, fără încă o cerere. */
  set: (next: T) => void;
}

/** Cere date și, opțional, le reîmprospătează periodic cât timp fila e vizibilă. `key` null oprește cererea. */
export function useQuery<T>(key: string | null, load: () => Promise<T>, refreshMs?: number): Query<T> {
  const [state, setState] = useState<{ key: string | null; data?: T; error: string | null }>({ key: null, error: null });
  const loadRef = useRef(load);
  /** Numărul de ordine al cererilor și ultimul arătat: un răspuns întârziat nu suprascrie unul mai nou, dar nici nu se pierde pe o rețea lentă. */
  const version = useRef(0);
  const shown = useRef(0);
  useEffect(() => {
    loadRef.current = load;
  });

  const reload = useCallback(async () => {
    if (key === null) return;
    const mine = ++version.current;
    try {
      const data = await loadRef.current();
      if (mine <= shown.current) return;
      shown.current = mine;
      setState({ key, data, error: null });
    } catch (e) {
      if (mine <= shown.current) return;
      shown.current = mine;
      const error = e instanceof Error ? e.message : "Ceva n-a mers. Încearcă din nou.";
      setState((s) => ({ key, data: s.key === key ? s.data : undefined, error }));
    }
  }, [key]);

  const set = useCallback(
    (data: T) => {
      shown.current = ++version.current;
      setState({ key, data, error: null });
    },
    [key],
  );

  useEffect(() => {
    void reload();
    return () => {
      shown.current = ++version.current;
    };
  }, [reload]);

  useEffect(() => {
    if (!refreshMs) return;
    const tick = () => {
      if (document.visibilityState === "visible") void reload();
    };
    const timer = setInterval(tick, refreshMs);
    document.addEventListener("visibilitychange", tick);
    return () => {
      clearInterval(timer);
      document.removeEventListener("visibilitychange", tick);
    };
  }, [reload, refreshMs]);

  const current = state.key === key;
  return { data: current ? state.data : undefined, error: current ? state.error : null, reload, set };
}

const isActive = (job: Job) => job.status === "queued" || job.status === "running";

/** Browserul ține puține conexiuni deschise spre aceeași adresă; restul job-urilor vin din lista reîmprospătată. */
const MAX_STREAMS = 3;

/**
 * Job-urile unei piese, live: lista din `/tracks/{id}/jobs`, plus SSE pentru cele care rulează.
 * `onFinish` se cheamă când se termină câte unul, ca ecranul să-și reîncarce datele.
 */
export function useTrackJobs(trackId: string | null, onFinish?: () => void) {
  const [live, setLive] = useState<Record<string, JobEvent>>({});
  const [busy, setBusy] = useState(false);
  const { data, reload } = useQuery(trackId && `jobs:${trackId}`, () => api.jobs(trackId!), busy ? 1000 : 6000);
  const finishRef = useRef(onFinish);
  useEffect(() => {
    finishRef.current = onFinish;
  });

  const jobs = useMemo(
    () =>
      (data ?? []).map((job): Job => {
        const event = live[job.id];
        if (!event || !isActive(job) || (event.status !== "failed" && event.progress < job.progress)) return job;
        const { status, step, progress, error } = event;
        return { ...job, status, step, progress, error };
      }),
    [data, live],
  );
  const active = useMemo(() => jobs.filter(isActive), [jobs]);
  useEffect(() => setBusy(active.length > 0), [active.length]);

  const streamed = active.filter((j) => j.status === "running").slice(-MAX_STREAMS).map((j) => j.id).join(",");
  useEffect(() => {
    if (!streamed) return;
    const stops = streamed.split(",").map((id) =>
      watchJob(id, (event) => {
        setLive((all) => ({ ...all, [id]: event }));
        if (event.status === "done" || event.status === "failed") void reload();
      }),
    );
    return () => stops.forEach((stop) => stop());
  }, [streamed, reload]);

  const finished = jobs.length - active.length;
  const before = useRef<number | null>(null);
  useEffect(() => {
    before.current = null;
  }, [trackId]);
  useEffect(() => {
    if (!data) return;
    if (before.current !== null && finished > before.current) finishRef.current?.();
    before.current = finished;
  }, [finished, data]);

  return { jobs, active, reload };
}
