"use client";

import { Disc, ListMusic, Plus, SearchX } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { CatalogStats } from "@/components/home-screen";
import { PageHead } from "@/components/shell/page-head";
import { Button, ButtonLink } from "@/components/ui/button";
import { CardHead } from "@/components/ui/card";
import { Cover } from "@/components/ui/cover";
import { SearchField } from "@/components/ui/field";
import { Readout } from "@/components/ui/readout";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/state";
import { ChipGroup } from "@/components/ui/tabs";
import { api } from "@/lib/api";
import { fold, formatDay, formatNumber, formatTime, plural } from "@/lib/format";
import { useQuery } from "@/lib/hooks";
import { overviewOf } from "@/lib/overview";
import type { TrackListItem } from "@/lib/types";
import { OFFICIAL_TYPES, STAGE_TEXT, stageOf, trackStage, VARIANT_LABEL, type TrackStage } from "@/lib/variants";

type Filter = "all" | "pending" | "empty" | "unofficial";
const FILTERS: { value: Filter; label: string; test: (t: TrackListItem) => boolean }[] = [
  { value: "all", label: "Toate", test: () => true },
  { value: "pending", label: "De aprobat", test: (t) => t.variants.some((v) => stageOf(v) === "pending") },
  { value: "empty", label: "Fără variante", test: (t) => trackStage(t.variants) === "empty" },
  { value: "unofficial", label: "Cu variante neoficiale", test: (t) => t.unofficial_count > 0 },
];

export function CatalogScreen({ show }: { show?: string }) {
  const { data, error, reload } = useQuery("tracks", api.tracks, 6000);
  const goldmine = useQuery("goldmine", api.goldmine);
  const [filter, setFilter] = useState<Filter>(FILTERS.find((f) => f.value === show)?.value ?? "all");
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
      {data && data.length > 0 && <CatalogStats row tracks={data} facts={overviewOf(data, goldmine.data)} goldmine={goldmine.data} />}
      {error && !data ? <ErrorState message={error} onRetry={() => void reload()} /> : !rows ? <Skeleton rows={6} /> : data?.length === 0 ? (
        <EmptyState icon={Disc} title="Catalogul e gol">Încarcă primul master și îți propunem variantele oficiale.</EmptyState>
      ) : (
        <section className="bt-card" aria-label="Catalog">
          <CardHead icon={ListMusic} title="Catalog" aside={<SearchField label="Caută după titlu sau ISRC" value={search} onChange={setSearch} />} />
          <ChipGroup label="Filtrează piesele" options={FILTERS} value={filter} onChange={setFilter} />
          {rows.length === 0 ? (
            <EmptyState icon={SearchX} title="Nicio piesă nu se potrivește" action={<Button onClick={reset}>Arată toate piesele</Button>}>Schimbă filtrul sau textul căutat.</EmptyState>
          ) : <TrackTable rows={rows} />}
        </section>
      )}
    </>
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
                  <td><span className={`bt-st bt-st--${stage.tone}`}><i />{stage.text}</span></td>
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
