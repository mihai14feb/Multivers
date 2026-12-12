"use client";

import { ArrowDown, Search } from "lucide-react";
import { memo, useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { SelectField } from "@/components/ui/field";
import { Icon } from "@/components/ui/icon";
import { ProgressBar } from "@/components/ui/readout";
import { ChipGroup } from "@/components/ui/tabs";
import { formatAgo, formatDate, formatNumber, formatPercent, plural } from "@/lib/format";
import { filterVideos, PROOF_LABEL, proofOf, speedWords, type RadarFilter, type RadarSort } from "@/lib/radar";
import type { RadarStatus, RadarVideo, VariantType } from "@/lib/types";
import { VARIANT_LABEL } from "@/lib/variants";

export const STATUS: Record<RadarStatus, string> = {
  new: "De verificat", claimed: "Revendicat", partner: "Partener", takedown: "Cerut spre ștergere", ignored: "Ignorat",
};
const PROOFS: { value: RadarFilter["proof"]; label: string }[] = [
  { value: "all", label: "Toate" }, { value: "confirmed", label: "Confirmate" }, { value: "candidate", label: "Candidați" }, { value: "unproven", label: "Neconfirmate" },
];
/** „Original”, la un video urcat de altcineva, înseamnă că piesa a fost reîncărcată neschimbată. */
const typeName = (type: VariantType) => (type === "original" ? "Reîncărcare" : VARIANT_LABEL[type]);
/** Câte rânduri se adaugă odată. Restul vin pe măsură ce derulezi. */
const PAGE = 50;

interface FiltersProps {
  videos: RadarVideo[];
  filter: RadarFilter;
  onChange: (patch: Partial<RadarFilter>) => void;
}

export function VideoFilters({ videos, filter, onChange }: FiltersProps) {
  const count = (patch: Partial<RadarFilter>) => filterVideos(videos, { ...filter, ...patch }).length;
  const types = (Object.keys(VARIANT_LABEL) as VariantType[]).filter((t) => videos.some((v) => v.variant_type === t));
  return (
    <div className="rd-filters">
      <ChipGroup label="Filtrează după dovadă" options={PROOFS.map((p) => ({ value: p.value, label: `${p.label} (${count({ proof: p.value })})` }))} value={filter.proof} onChange={(proof) => onChange({ proof })} />
      <div className="rd-filters__row">
        <label className="rd-search">
          <Icon as={Search} />
          <input type="search" className="mv-input" placeholder="Caută titlu sau canal" aria-label="Caută după titlu sau canal" autoComplete="off" value={filter.text} onChange={(e) => onChange({ text: e.target.value })} />
        </label>
        <SelectField label="Tipul variantei" hideLabel value={filter.type} onChange={(e) => onChange({ type: e.target.value as RadarFilter["type"] })}>
          <option value="all">Toate variantele</option>
          {types.map((t) => <option key={t} value={t}>{typeName(t)}</option>)}
        </SelectField>
        <SelectField label="Starea" hideLabel value={filter.state} onChange={(e) => onChange({ state: e.target.value as RadarFilter["state"] })}>
          <option value="new">De verificat</option>
          <option value="handled">Rezolvate</option>
          <option value="all">Orice stare</option>
        </SelectField>
        <SelectField label="Ordinea" hideLabel value={filter.sort} onChange={(e) => onChange({ sort: e.target.value as RadarSort })}>
          <option value="views">După vizualizări</option>
          <option value="match">După potrivire</option>
          <option value="date">Cele mai noi</option>
        </SelectField>
      </div>
    </div>
  );
}

interface ListProps {
  rows: RadarVideo[];
  selected: string | undefined;
  showStatus: boolean;
  sort: RadarSort;
  onSort: (sort: RadarSort) => void;
  onSelect: (id: string) => void;
}

/** Tabelul cu videouri. Primește `key` după filtru, ca la fiecare schimbare să înceapă de sus. */
export function VideoList({ rows, selected, showStatus, sort, onSort, onSelect }: ListProps) {
  const [limit, setLimit] = useState(PAGE);
  const more = rows.length - limit;
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (more <= 0 || !end.current) return;
    const seen = new IntersectionObserver(([entry]) => entry?.isIntersecting && setLimit((n) => n + PAGE));
    seen.observe(end.current);
    return () => seen.disconnect();
  }, [more]);

  const sortable = (value: RadarSort, label: string, className?: string) => (
    <th scope="col" className={className} aria-sort={sort === value ? "descending" : undefined}>
      <button type="button" className="rd-sort" onClick={() => onSort(value)}>{label}{sort === value && <Icon as={ArrowDown} />}</button>
    </th>
  );
  return (
    <>
      <table className="mv-table rd-table">
        <thead><tr><th scope="col">Video</th><th scope="col">Dovadă</th><th scope="col">Variantă</th>{sortable("match", "Potrivire")}{sortable("views", "Vizualizări", "mv-num")}</tr></thead>
        <tbody>{rows.slice(0, limit).map((v) => <Row key={v.id} video={v} selected={v.id === selected} showStatus={showStatus} onSelect={onSelect} />)}</tbody>
      </table>
      <div ref={end} className="rd-more">
        <span role="status">{more > 0 ? `Primele ${limit} din ${formatNumber(rows.length)}` : plural(rows.length, "video", "videouri")}</span>
        {more > 0 && <Button size="sm" onClick={() => setLimit((n) => n + PAGE)}>Arată următoarele {Math.min(PAGE, more)}</Button>}
      </div>
    </>
  );
}

/** Lista are sute de rânduri și se reîmprospătează des: un rând neschimbat nu se mai desenează. */
const Row = memo(function Row({ video: v, selected, showStatus, onSelect }: { video: RadarVideo; selected: boolean; showStatus: boolean; onSelect: (id: string) => void }) {
  const when = v.published_at ? formatDate(v.published_at) : `găsit ${formatAgo(v.found_at)}`;
  return (
    <tr className={`is-clickable${selected ? " is-selected" : ""}`} onClick={() => onSelect(v.id)}>
      <td className="rd-title"><button type="button" className="mv-cell-title mv-cellbtn" aria-pressed={selected}><b title={v.title}>{v.title}</b><span>{v.channel} · {when}</span></button></td>
      <td className="rd-proofcell"><ProofMark video={v} />{showStatus && <small className="rd-status">{STATUS[v.status]}</small>}</td>
      <td className="rd-type mv-nowrap">{typeName(v.variant_type)}</td>
      <td className="rd-match"><span className="mv-score"><ProgressBar value={v.match_pct} label="Potrivire" /><span className="mv-mono">{formatPercent(v.match_pct)}</span></span></td>
      <td className="rd-views mv-num">{formatNumber(v.views)}</td>
    </tr>
  );
}, (a, b) => a.selected === b.selected && a.showStatus === b.showStatus && a.onSelect === b.onSelect && JSON.stringify(a.video) === JSON.stringify(b.video));

/** Dovada, scurt: punct plin la confirmate, inel la candidați. Viteza apare doar când a fost măsurată. */
function ProofMark({ video }: { video: RadarVideo }) {
  const proof = proofOf(video);
  const speed = proof === "confirmed" ? speedWords(video.audio_speed) : null;
  return <span className={`rd-proof rd-proof--${proof}`}><i /><span>{PROOF_LABEL[proof]}{speed && <small>{speed}</small>}</span></span>;
}
