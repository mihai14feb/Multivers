"use client";

import { Disc, Plus, SearchX } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { PageHead } from "@/components/shell/page-head";
import { Badge } from "@/components/ui/badge";
import { Button, ButtonLink } from "@/components/ui/button";
import { Cover } from "@/components/ui/cover";
import { SearchField } from "@/components/ui/field";
import { Led, Readout } from "@/components/ui/readout";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/state";
import { ChipGroup } from "@/components/ui/tabs";
import { api } from "@/lib/api";
import { fold, formatCompact, formatDay, formatNumber, formatTime, plural } from "@/lib/format";
import { useQuery } from "@/lib/hooks";
import type { TrackListItem } from "@/lib/types";
import { OFFICIAL_TYPES, STAGE_TEXT, stageOf, trackStage, VARIANT_LABEL, type TrackStage } from "@/lib/variants";

type Filter = "all" | "pending" | "empty" | "unofficial";
const FILTERS: { value: Filter; label: string; test: (t: TrackListItem) => boolean }[] = [
  { value: "all", label: "Toate", test: () => true },
  { value: "pending", label: "De aprobat", test: (t) => t.variants.some((v) => stageOf(v) === "pending") },
  { value: "empty", label: "Fără variante", test: (t) => trackStage(t.variants) === "empty" },
  { value: "unofficial", label: "Cu variante neoficiale", test: (t) => t.unofficial_count > 0 },
];

export function CatalogScreen() {
  const { data, error, reload } = useQuery("tracks", api.tracks, 6000);
  const goldmine = useQuery("goldmine", api.goldmine);
  const [filter, setFilter] = useState<Filter>("all");
  const [search, setSearch] = useState("");

  const needle = fold(search.trim());
  const { test } = FILTERS.find((f) => f.value === filter)!;
  const rows = data?.filter((t) => test(t) && (!needle || fold(`${t.track.title} ${t.track.isrc ?? ""}`).includes(needle)));
  const reset = () => {
    setFilter("all");
    setSearch("");
  };
  const artist = data?.[0]?.track.artist;

  return (
    <>
      <PageHead
        title="Piese" lead={`${artist ? `Catalogul ${artist}. ` : ""}Fiecare piesă are până la șase variante oficiale și clipurile lor.`}
        actions={<ButtonLink variant="primary" icon={Plus} href="/piese/noua">Încarcă piesă</ButtonLink>}
      />
      {data && <Kpis tracks={data} lostViews={goldmine.data?.filter((g) => !g.content_id_claimed).reduce((sum, g) => sum + g.unofficial_views, 0)} />}
      {error && !data ? <ErrorState message={error} onRetry={() => void reload()} /> : !rows ? <Skeleton rows={6} /> : data?.length === 0 ? (
        <EmptyState icon={Disc} title="Catalogul e gol">Încarcă primul master și îți propunem variantele oficiale.</EmptyState>
      ) : (
        <>
          <div className="mv-toolbar">
            <ChipGroup label="Filtrează piesele" options={FILTERS} value={filter} onChange={setFilter} />
            <span className="mv-spacer" />
            <SearchField label="Caută după titlu sau ISRC" value={search} onChange={setSearch} />
          </div>
          {rows.length === 0 ? (
            <EmptyState icon={SearchX} title="Nicio piesă nu se potrivește" action={<Button onClick={reset}>Arată toate piesele</Button>}>Schimbă filtrul sau textul căutat.</EmptyState>
          ) : <TrackTable rows={rows} />}
        </>
      )}
    </>
  );
}

function Kpis({ tracks, lostViews }: { tracks: TrackListItem[]; lostViews: number | undefined }) {
  const all = tracks.flatMap((t) => t.variants).filter((v) => v.type !== "original");
  const approved = all.filter((v) => stageOf(v) === "approved").length;
  const pending = all.filter((v) => stageOf(v) === "pending").length;
  const clips = tracks.reduce((sum, t) => sum + t.clips_count, 0);
  return (
    <section className="mv-kpis" aria-label="Pe scurt">
      <div className="mv-kpi">
        <div className="mv-kpi__top">Catalog</div>
        <div className="mv-kpi__num">{tracks.length}</div>
        <div className="mv-kpi__label">piese și {plural(clips, "clip", "clipuri")}</div>
      </div>
      <div className="mv-kpi mv-kpi--ok">
        <div className="mv-kpi__top">Oficiale<Led /></div>
        <div className="mv-kpi__num">{approved}</div>
        <div className="mv-kpi__label">{approved === 1 ? "variantă aprobată" : "variante aprobate"} de artist</div>
      </div>
      <div className="mv-kpi">
        <div className="mv-kpi__top">La artist<Led tone={pending ? "amber" : "off"} pulse={pending > 0} /></div>
        <div className="mv-kpi__num">{pending}</div>
        <div className="mv-kpi__label">{pending === 1 ? "variantă așteaptă" : "variante așteaptă"} aprobarea</div>
      </div>
      <div className="mv-kpi mv-kpi--alert">
        <div className="mv-kpi__top">Nerevendicat<Led tone="amber" /></div>
        <div className="mv-kpi__num">{lostViews === undefined ? "…" : formatCompact(lostViews)}</div>
        <div className="mv-kpi__label">vizualizări pe variante neoficiale</div>
        <Link className="mv-kpi__link" href="/mina-de-aur">Vezi piesele cu cerere</Link>
      </div>
    </section>
  );
}

const TRACK_STAGE: Record<TrackStage, { tone: "ok" | "wait" | "live" | "error" | "neutral"; text: string }> = {
  approved: { tone: "ok", text: "Aprobată" },
  pending: { tone: "wait", text: "De aprobat" },
  rendering: { tone: "live", text: "Se randează" },
  rejected: { tone: "error", text: "Respinsă" },
  failed: { tone: "error", text: "A eșuat" },
  empty: { tone: "neutral", text: "Fără variante" },
};

function TrackTable({ rows }: { rows: TrackListItem[] }) {
  return (
    <div className="mv-stack">
      <div className="mv-tablewrap">
        <table className="mv-table">
          <thead>
            <tr>
              <th scope="col">Piesă</th><th scope="col">Variante</th><th scope="col" className="mv-num">Clipuri</th><th scope="col" className="mv-num">Neoficiale</th>
              <th scope="col">Modificată</th><th scope="col">Stare</th><th scope="col"><span className="mv-hidden">Acțiuni</span></th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => {
              const { track } = row;
              const stage = TRACK_STAGE[trackStage(row.variants)];
              const href = `/piese/${track.id}/variante`;
              return (
                <tr key={track.id}>
                  <td>
                    <div className="mv-celltrack">
                      <Cover track={track} />
                      <span className="mv-cell-title">
                        <b><Link href={href}>{track.title}</Link></b>
                        <span>{[track.bpm && `${Math.round(track.bpm)} BPM`, track.key, track.duration_sec && formatTime(track.duration_sec)].filter(Boolean).join(" · ") || "Se analizează"}</span>
                      </span>
                    </div>
                  </td>
                  <td><VariantDots variants={row.variants} /></td>
                  <td className="mv-num">{formatNumber(row.clips_count)}</td>
                  <td className="mv-num">
                    {row.unofficial_count > 0
                      ? <Link href={`/radar?piesa=${track.id}`} aria-label={`Vezi în radar: ${plural(row.unofficial_count, "variantă neoficială", "variante neoficiale")}`}><Readout small led="amber">{row.unofficial_count}</Readout></Link>
                      : 0}
                  </td>
                  <td className="mv-nowrap">{formatDay(track.updated_at)}</td>
                  <td><Badge tone={stage.tone}>{stage.text}</Badge></td>
                  <td className="mv-act">
                    <ButtonLink size="sm" href={href}>{trackStage(row.variants) === "empty" ? "Alege variante" : "Deschide piesa"}</ButtonLink>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="mv-legend">
        <span><i className="mv-dot mv-dot--ok" />aprobată</span>
        <span><i className="mv-dot mv-dot--wait" />în așteptare</span>
        <span><i className="mv-dot mv-dot--live" />se randează</span>
        <span><i className="mv-dot mv-dot--no" />respinsă</span>
        <span><i className="mv-dot" />lipsește</span>
      </p>
    </div>
  );
}

const DOT = { approved: " mv-dot--ok", pending: " mv-dot--wait", rendering: " mv-dot--live", rejected: " mv-dot--no", failed: " mv-dot--no", missing: "" };

function VariantDots({ variants }: { variants: TrackListItem["variants"] }) {
  const dots = OFFICIAL_TYPES.map((type) => {
    const v = variants.find((x) => x.type === type);
    return { type, stage: v ? stageOf(v) : ("missing" as const) };
  });
  const text = dots.map((d) => `${VARIANT_LABEL[d.type]}: ${STAGE_TEXT[d.stage]}`).join(", ");
  return (
    <span className="mv-dots" role="img" aria-label={text} title={text}>
      {dots.map((d) => <i key={d.type} className={`mv-dot${DOT[d.stage]}`} />)}
    </span>
  );
}
