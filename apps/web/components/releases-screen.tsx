"use client";

import { Send } from "lucide-react";
import Link from "next/link";
import { PageHead } from "@/components/shell/page-head";
import { Badge } from "@/components/ui/badge";
import { ButtonLink } from "@/components/ui/button";
import { Cover } from "@/components/ui/cover";
import { ProgressBar } from "@/components/ui/readout";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/state";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { useQuery } from "@/lib/hooks";
import type { Release, TrackListItem } from "@/lib/types";

interface Row {
  track: TrackListItem["track"];
  release: Release;
}

/** Contractul nu are o listă de pachete, deci o compunem din pachetul fiecărei piese care are variante gata. */
async function loadReleases(): Promise<Row[]> {
  const tracks = (await api.tracks()).filter((t) => t.variants.some((v) => v.status === "ready"));
  const rows = await Promise.all(tracks.map(async ({ track }) => ({ track, release: await api.release(track.id) })));
  return rows.filter((r) => r.release.items.length > 0).sort((a, b) => (a.release.release_date ?? "9999").localeCompare(b.release.release_date ?? "9999"));
}

function state({ status, package_key }: Release): { tone: "ok" | "neutral" | "wait"; text: string } {
  if (status === "sent") return { tone: "neutral", text: "Trimis" };
  if (package_key) return { tone: "neutral", text: "Exportat" };
  return status === "ready" ? { tone: "neutral", text: "Gata de export" } : { tone: "wait", text: "În pregătire" };
}

export function ReleasesScreen() {
  const { data, error, reload } = useQuery("releases", loadReleases, 15_000);
  return (
    <>
      <PageHead title="Lansări" lead="Pachetele pentru distribuitor: variantele aprobate, cu ISRC, Content ID și clipuri pentru Canvas." />
      {error && !data ? <ErrorState message={error} onRetry={() => void reload()} /> : !data ? <Skeleton rows={4} /> : data.length === 0 ? (
        <EmptyState icon={Send} title="Niciun pachet în pregătire" action={<ButtonLink href="/piese">Deschide catalogul</ButtonLink>}>Un pachet apare aici când prima variantă a unei piese e gata.</EmptyState>
      ) : (
        <div className="mv-tablewrap">
          <table className="mv-table">
            <thead><tr><th scope="col">Piesă</th><th scope="col">Data lansării</th><th scope="col" className="mv-num">Variante</th><th scope="col">Verificări</th><th scope="col">Stare</th><th scope="col"><span className="mv-hidden">Acțiuni</span></th></tr></thead>
            <tbody>
              {data.map(({ track, release }) => {
                const done = release.checklist.filter((c) => c.done).length;
                const { tone, text } = state(release);
                const href = `/piese/${track.id}/lansare`;
                return (
                  <tr key={track.id}>
                    <td><div className="mv-celltrack"><Cover track={track} /><span className="mv-cell-title"><b><Link href={href}>{track.title}</Link></b><span>{release.distributor ?? "Fără distribuitor"}</span></span></div></td>
                    <td className="mv-nowrap">{release.release_date ? `${formatDate(release.release_date)}${release.release_time ? `, ${release.release_time.slice(0, 5)}` : ""}` : "Nestabilită"}</td>
                    <td className="mv-num">{release.items.length}</td>
                    <td><span className="mv-score"><ProgressBar value={(done / release.checklist.length) * 100} label="Verificări făcute" /><span className="mv-mono">{done} / {release.checklist.length}</span></span></td>
                    <td><Badge tone={tone}>{text}</Badge></td>
                    <td className="mv-act"><ButtonLink size="sm" href={href}>Deschide pachetul</ButtonLink></td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
