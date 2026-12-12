"use client";

import { AudioLines, TrendingUp } from "lucide-react";
import { useState } from "react";
import { ChannelsCard } from "@/components/goldmine/channels-card";
import { DemandHero, NothingYet } from "@/components/goldmine/demand-hero";
import { HeardCard } from "@/components/goldmine/heard-card";
import { TrackPicker } from "@/components/goldmine/track-picker";
import { PageHead } from "@/components/shell/page-head";
import { ButtonLink } from "@/components/ui/button";
import { Count } from "@/components/ui/count";
import { Icon } from "@/components/ui/icon";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/state";
import { api } from "@/lib/api";
import { formatCompact, plural } from "@/lib/format";
import { useQuery } from "@/lib/hooks";
import { catalogSummary, demandByTrack } from "@/lib/overview";
import { uniqueVideos, type RadarSummary } from "@/lib/radar";

/** Cât ascultă radarul, cifrele cresc singure. */
const REFRESH_MS = 15_000;

export function GoldmineScreen() {
  const tracks = useQuery("tracks", api.tracks, REFRESH_MS);
  const radar = useQuery("radar:null", () => api.radar(), REFRESH_MS);
  const [choice, setChoice] = useState<string | null>(null);
  const items = tracks.data && radar.data && demandByTrack(tracks.data, radar.data);
  const selected = items?.find((t) => t.track.id === choice) ?? items?.[0];
  const error = (!tracks.data && tracks.error) || (!radar.data && radar.error);
  const multi = Boolean(items && items.length > 1);
  const catalogVideos = multi && radar.data ? uniqueVideos(radar.data) : undefined;
  const catalog = multi && radar.data ? catalogSummary(radar.data) : null;

  return (
    <>
      <PageHead title="Mina de aur" lead="Ce variante neoficiale ale pieselor tale ascultă fanii și cine le-a urcat. Vizualizările vin doar din videouri confirmate după sunet." />
      {error ? <ErrorState message={error} onRetry={() => void Promise.all([tracks.reload(), radar.reload()])} /> : !items ? <Skeleton rows={3} height={160} /> : !selected ? (
        <EmptyState icon={TrendingUp} title="Încă nu știm ce se cere" action={<ButtonLink href="/radar">Deschide Radarul</ButtonLink>}>Scanează o piesă în Radar și aici vezi ce variante ascultă fanii.</EmptyState>
      ) : (
        <div className="bt-grid">
          {catalog && <CatalogBanner tracksCount={items.length} summary={catalog} />}
          {multi && <TrackPicker items={items} selected={selected.track.id} onSelect={setChoice} />}
          {selected.summary.variants.videos > 0 ? (
            <>
              <DemandHero key={selected.track.id} item={selected} />
              <ChannelsCard videos={selected.videos} trackId={selected.track.id} trackTitle={selected.track.title} catalogVideos={catalogVideos} />
            </>
          ) : <NothingYet item={selected} />}
          <HeardCard key={`heard:${selected.track.id}`} item={selected} />
        </div>
      )}
    </>
  );
}

/** Totalul pe tot catalogul, când sunt mai multe piese: confirmate, reîncărcări ale originalului și candidați — toate separate. */
function CatalogBanner({ tracksCount, summary }: { tracksCount: number; summary: RadarSummary }) {
  const { variants, reuploads, unheard } = summary;
  return (
    <section className="bt-card gm-catalog" aria-label={`Total pe toate cele ${plural(tracksCount, "piesă", "piese")}`}>
      <div className="gm-catalog__main">
        <span className="gm-proof"><Icon as={AudioLines} />Total pe {plural(tracksCount, "piesă", "piese")}</span>
        <p className="gm-catalog__big">
          <Count value={variants.views} format={formatCompact} />
          <small>{plural(variants.videos, "variantă confirmată", "variante confirmate")} · {plural(variants.channels, "canal", "canale")}</small>
        </p>
      </div>
      {reuploads.videos > 0 && (
        <div className="gm-catalog__part">
          <span>Reîncărcări ale originalului</span>
          <b>{formatCompact(reuploads.views)} <small>· {plural(reuploads.videos, "video", "videouri")}</small></b>
        </div>
      )}
      {unheard > 0 && (
        <div className="gm-catalog__part">
          <span>Candidați de ascultat</span>
          <b>{plural(unheard, "video", "videouri")}</b>
        </div>
      )}
    </section>
  );
}
