"use client";

import { Radar, TrendingUp, WandSparkles } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { PageHead } from "@/components/shell/page-head";
import { Badge } from "@/components/ui/badge";
import { Button, ButtonLink } from "@/components/ui/button";
import { CardHead, place } from "@/components/ui/card";
import { Count } from "@/components/ui/count";
import { Cover } from "@/components/ui/cover";
import { Hero } from "@/components/ui/hero";
import { ProgressBar } from "@/components/ui/readout";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/state";
import { useToast } from "@/components/ui/toast";
import { api } from "@/lib/api";
import { formatCompact, formatSigned, plural } from "@/lib/format";
import { useQuery } from "@/lib/hooks";
import { withoutDuplicates } from "@/lib/radar";
import type { GoldmineItem, VariantType } from "@/lib/types";
import { GENERATED_TYPES, VARIANT_LABEL } from "@/lib/variants";

export function GoldmineScreen() {
  const { data: raw, error, reload } = useQuery("goldmine", api.goldmine);
  const radar = useQuery("radar:null", () => api.radar(), 15_000);
  const tracks = useQuery("tracks", api.tracks);
  const data = raw && radar.data && tracks.data ? withoutDuplicates(raw, radar.data, (id) => tracks.data!.find((t) => t.track.id === id)?.track.title) : raw;
  const [choice, setChoice] = useState<string | null>(null);
  const selected = data?.find((g) => g.track_id === choice) ?? data?.[0];

  return (
    <>
      <PageHead title="Mina de aur" lead="Piesele pe care fanii le ascultă deja sped up sau slowed, dar fără variantă oficială. Cele mai cerute sunt sus." />
      {error && !data ? <ErrorState message={error} onRetry={() => void reload()} /> : !data ? <Skeleton rows={5} /> : !selected ? (
        <EmptyState icon={TrendingUp} title="Încă nu știm ce se cere">Scanează piesele în Radar și aici apare cererea pentru fiecare.</EmptyState>
      ) : (
        <div className="bt-grid">
          <section className="bt-card" style={place(8)} aria-label="Piese cerute">
          <CardHead icon={TrendingUp} title="Piese cerute" aside={<span className="bt-pill">{plural(data.length, "piesă", "piese")}</span>} />
          <div className="mv-tablewrap">
            <table className="mv-table">
              <thead><tr><th scope="col">Piesă</th><th scope="col" className="mv-num">Vizualizări</th><th scope="col" className="mv-num">Trend</th><th scope="col">Cea mai cerută</th><th scope="col" className="mv-num">Oficiale</th></tr></thead>
              <tbody>
                {data.map((g) => (
                  <tr key={g.track_id} className={`is-clickable${g.track_id === selected.track_id ? " is-selected" : ""}`} onClick={() => setChoice(g.track_id)}>
                    <td>
                      <div className="mv-celltrack">
                        <Cover track={{ id: g.track_id, title: g.title }} />
                        <button type="button" className="mv-cell-title mv-cellbtn" aria-pressed={g.track_id === selected.track_id}><b>{g.title}</b><span>{g.subtitle}</span></button>
                      </div>
                    </td>
                    <td className="mv-num">{formatCompact(g.unofficial_views)}</td>
                    {/* fără istoric de scanări, API-ul dă 0: nu arătăm un trend pe care nu-l știm */}
                    <td className="mv-num">{g.trend_pct ? formatSigned(Math.round(g.trend_pct), "%") : "—"}</td>
                    <td className="mv-nowrap">{VARIANT_LABEL[g.top_variant]}</td>
                    <td className={`mv-num${g.official_variants === 0 ? " is-gold" : ""}`}>{g.official_variants} / 6</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          </section>
          <Demand key={selected.track_id} item={selected} />
        </div>
      )}
    </>
  );
}

function Demand({ item }: { item: GoldmineItem }) {
  const router = useRouter();
  const toast = useToast();
  const [busy, setBusy] = useState(false);
  const variants = useQuery(`variants:${item.track_id}`, () => api.variants(item.track_id));
  const top = Math.max(1, ...item.demand.map((d) => d.views));
  const existing = new Set(variants.data?.map((v) => v.type));
  // Ce se cere, se poate genera și nu există încă, în ordinea cererii.
  const missing = [...item.demand].sort((a, b) => b.views - a.views).map((d) => d.variant_type)
    .filter((t) => (GENERATED_TYPES as readonly VariantType[]).includes(t) && !existing.has(t));

  const generate = async () => {
    setBusy(true);
    try {
      await api.startVariants(item.track_id, { types: missing as [VariantType, ...VariantType[]], generate_clips: true, hook_langs: ["ro", "en"] });
      router.push(`/piese/${item.track_id}/variante`);
    } catch (e) {
      toast({ tone: "error", title: "Generarea nu a pornit", text: (e as Error).message });
      setBusy(false);
    }
  };

  return (
    <Hero trackId={item.track_id} span={4} className="bt-hero--side" label={`Cererea pentru ${item.title}`}>
      <div>
        <p className="bt-hero__tag">{item.title}</p>
        <h2 className="bt-hero__title"><Count value={item.unofficial_views} format={formatCompact} /></h2>
        <p className="bt-sub">vizualizări, din {plural(item.videos_count, "video neoficial", "videouri neoficiale")} pe {plural(item.channels_count, "canal", "canale")}</p>
      </div>
      <div className="mv-demand">
        {item.demand.map((d) => (
          <div key={d.variant_type}>
            <span>{VARIANT_LABEL[d.variant_type]}</span>
            <ProgressBar value={(d.views / top) * 100} label={`Cererea pentru ${VARIANT_LABEL[d.variant_type]}`} />
            <span className="mv-mono">{formatCompact(d.views)}</span>
          </div>
        ))}
      </div>
      <div className="mv-row">
        <Badge tone={item.content_id_claimed ? "neutral" : "wait"}>{item.content_id_claimed ? "Content ID revendicat" : "Content ID nerevendicat"}</Badge>
      </div>
      <div className="mv-stack" style={{ gap: "var(--space-2)" }}>
        {variants.data && missing.length === 0
          ? <ButtonLink variant="primary" block href={`/piese/${item.track_id}/variante`}>Deschide variantele</ButtonLink>
          : <Button variant="primary" block icon={WandSparkles} busy={busy} disabled={!variants.data} onClick={() => void generate()}>{missing.length === 1 ? "Generează varianta cerută" : "Generează variantele cerute"}</Button>}
        <ButtonLink block icon={Radar} href={`/radar?piesa=${item.track_id}`}>Vezi videourile</ButtonLink>
      </div>
      {missing.length > 0 && <p className="mv-sub">Generăm: {missing.map((t) => VARIANT_LABEL[t].toLowerCase()).join(", ")}.</p>}
    </Hero>
  );
}
