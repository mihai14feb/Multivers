"use client";

import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/state";
import { api } from "@/lib/api";
import { useTrackApproval } from "@/lib/approval-link";
import { useQuery, useTrackJobs } from "@/lib/hooks";
import type { Approval, Clip, Job, Track, Variant } from "@/lib/types";
import { isReleasable } from "@/lib/variants";
import { AudioLines } from "lucide-react";

interface TrackData {
  track: Track;
  variants: Variant[];
  clips: Clip[];
  radarCount: number;
  jobs: Job[];
  approval: Approval | undefined;
  requestApproval: () => Promise<void>;
  /** Cererea tocmai trimisă: cât e aici, fereastra cu codul QR e deschisă. */
  asked: Approval | null;
  closeAsked: () => void;
  /** Artistul a răspuns la toate variantele randate, a aprobat cel puțin una și i-a văzut clipurile. */
  releasable: boolean;
  refresh: () => Promise<void>;
  setClips: (clips: Clip[]) => void;
}

const TrackContext = createContext<TrackData | null>(null);

export function useTrack(): TrackData {
  const value = useContext(TrackContext);
  if (!value) throw new Error("useTrack se folosește numai sub TrackProvider.");
  return value;
}

/** Datele piesei, comune celor trei file. Se reîncarcă singure când se termină un job sau răspunde artistul. */
export function TrackProvider({ id, children }: { id: string; children: ReactNode }) {
  const track = useQuery(`track:${id}`, () => api.track(id), 15_000);
  const variants = useQuery(`variants:${id}`, () => api.variants(id), 6000);
  const clips = useQuery(`clips:${id}`, () => api.clips(id), 6000);
  const radar = useQuery(`radar:${id}`, () => api.radar(id), 30_000);
  const { reload: reloadTrack } = track;
  const { reload: reloadVariants } = variants;
  const { reload: reloadClips, set: setClips } = clips;
  const reloadAll = useCallback(
    async () => void (await Promise.all([reloadTrack(), reloadVariants(), reloadClips()])),
    [reloadTrack, reloadVariants, reloadClips],
  );
  const { jobs, reload: reloadJobs } = useTrackJobs(id, () => void reloadAll());
  const { approval, request } = useTrackApproval(id);
  const [asked, setAsked] = useState<Approval | null>(null);
  const requestApproval = useCallback(async () => setAsked(await request()), [request]);
  const closeAsked = useCallback(() => setAsked(null), []);
  const refresh = useCallback(async () => void (await Promise.all([reloadAll(), reloadJobs()])), [reloadAll, reloadJobs]);

  const value = useMemo<TrackData | null>(() => {
    if (!track.data || !variants.data || !clips.data) return null;
    const official = variants.data.filter((v) => v.type !== "original");
    return {
      track: track.data, variants: official, clips: clips.data, jobs, approval, requestApproval, asked, closeAsked, refresh, setClips,
      radarCount: radar.data?.filter((r) => r.status === "new").length ?? 0,
      releasable: isReleasable(official, clips.data),
    };
  }, [track.data, variants.data, clips.data, radar.data, jobs, approval, requestApproval, asked, closeAsked, refresh, setClips]);

  if (value) return <TrackContext.Provider value={value}>{children}</TrackContext.Provider>;
  const error = track.error ?? variants.error ?? clips.error;
  if (error) return <ErrorState message={error} onRetry={() => void reloadAll()} />;
  return <Skeleton rows={3} height={120} />;
}

export function NoVariants({ action }: { action: ReactNode }) {
  return (
    <EmptyState icon={AudioLines} title="Piesa nu are încă variante" action={action}>
      Alege ce variante vrei și le generăm din masterul piesei.
    </EmptyState>
  );
}
