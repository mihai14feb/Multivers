"use client";

import { AudioLines, Radar, WandSparkles } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Badge, StageBadge } from "@/components/ui/badge";
import { Button, ButtonLink } from "@/components/ui/button";
import { Count } from "@/components/ui/count";
import { Hero } from "@/components/ui/hero";
import { Icon, VARIANT_ICON } from "@/components/ui/icon";
import { useToast } from "@/components/ui/toast";
import { api } from "@/lib/api";
import { formatCompact, plural } from "@/lib/format";
import { compactPlural, missingTypes, viewsWord, type TrackDemand } from "@/lib/overview";
import type { VariantType } from "@/lib/types";
import { stageOf, VARIANT_LABEL } from "@/lib/variants";
import { ViewsBar } from "./views-bar";

/** Cât se ascultă neoficial dintr-o piesă, pe tipuri, și ce variantă oficială lipsește. Doar videouri confirmate după sunet. */
export function DemandHero({ item }: { item: TrackDemand }) {
  const { track, summary, demand } = item;
  const { views, videos, channels } = summary.variants;
  const { reuploads } = summary;
  return (
    <Hero trackId={track.id} className="gm-mine" label={`Cererea pentru ${track.title}`}>
      <div className="gm-total">
        <p className="bt-hero__tag">{track.title} · {track.artist}</p>
        <h2 className="bt-hero__title"><Count value={views} format={formatCompact} /></h2>
        <p className="gm-total__text">{viewsWord(views)} pe {plural(videos, "variantă neoficială", "variante neoficiale")}, de pe {plural(channels, "canal", "canale")}</p>
        <p className="gm-proof"><Icon as={AudioLines} />{videos === 1 ? "Confirmată" : "Confirmate"} după sunet</p>
        {reuploads.videos > 0 && (
          <dl className="gm-copies"><dt>Separat, {plural(reuploads.videos, "reîncărcare a originalului", "reîncărcări ale originalului")}</dt><dd>{compactPlural(reuploads.views, "vizualizare", "vizualizări")}</dd></dl>
        )}
        <Actions item={item} />
      </div>
      <table className="mv-table gm-table">
        <caption className="mv-hidden">Variantele neoficiale confirmate după sunet, pe tipuri</caption>
        <thead><tr><th scope="col">Ce ascultă fanii</th><th scope="col">Vizualizări</th><th scope="col">Varianta ta</th></tr></thead>
        <tbody>
          {demand.map((d) => (
            <tr key={d.type}>
              <th scope="row"><span className="gm-type"><span className="bt-chipicon"><Icon as={VARIANT_ICON[d.type]} /></span><span><b>{VARIANT_LABEL[d.type]}</b><small>{plural(d.videos, "video", "videouri")} · {plural(d.channels, "canal", "canale")}</small></span></span></th>
              <td><ViewsBar views={d.views} top={demand[0]!.views} /></td>
              <td><Official item={item} type={d.type} /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </Hero>
  );
}

function Official({ item, type }: { item: TrackDemand; type: VariantType }) {
  const variant = item.official.find((v) => v.type === type);
  return variant ? <StageBadge stage={stageOf(variant)} feminine /> : <Badge tone="wait">Lipsește</Badge>;
}

function Actions({ item }: { item: TrackDemand }) {
  const router = useRouter();
  const toast = useToast();
  const [busy, setBusy] = useState(false);
  const missing = missingTypes(item);
  const id = item.track.id;

  const generate = async () => {
    setBusy(true);
    try {
      await api.startVariants(id, { types: missing as [VariantType, ...VariantType[]], generate_clips: true, hook_langs: ["ro", "en"] });
      router.push(`/piese/${id}/variante`);
    } catch (e) {
      toast({ tone: "error", title: "Generarea nu a pornit", text: (e as Error).message });
      setBusy(false);
    }
  };

  return (
    <div className="gm-actions">
      {missing.length === 0
        ? <ButtonLink variant="primary" href={`/piese/${id}/variante`}>Deschide variantele</ButtonLink>
        : <Button variant="primary" icon={WandSparkles} busy={busy} onClick={() => void generate()}>{missing.length === 1 ? "Generează varianta cerută" : "Generează variantele cerute"}</Button>}
      <ButtonLink icon={Radar} href={`/radar?piesa=${id}`}>Vezi videourile</ButtonLink>
      {missing.length > 0 && <p className="bt-sub">Generăm {missing.length === 1 ? "varianta oficială" : "variantele oficiale"}: {missing.map((t) => VARIANT_LABEL[t].toLowerCase()).join(", ")}.</p>}
    </div>
  );
}

/** Piesă la care încă nu e confirmat nimic: spunem ce știm și nu punem nicio cifră de cerere. */
export function NothingYet({ item: { track, summary, videos } }: { item: TrackDemand }) {
  const { unheard } = summary;
  const found = `Radarul a găsit ${plural(videos.length, "video", "videouri")}`;
  return (
    <Hero trackId={track.id} span={7} className="gm-mine gm-mine--empty" label={`Cererea pentru ${track.title}`}>
      <div className="gm-total">
        <p className="bt-hero__tag">{track.title} · {track.artist}</p>
        <h2 className="bt-hero__title">Nicio variantă confirmată încă</h2>
        <p className="gm-total__text">
          {unheard === 0 ? `${found}, dar la niciunul sunetul nu arată o variantă a piesei.`
            : unheard === videos.length ? `${found}, dar încă nu ${videos.length === 1 ? "l-a" : "le-a"} ascultat. Cererea apare aici după ce confirmă sunetul.`
              : `${found} și mai are ${unheard} de ascultat. Cererea apare aici după ce confirmă sunetul.`}
        </p>
        {summary.reuploads.videos > 0 && (
          <dl className="gm-copies">
            <dt>Separat, {plural(summary.reuploads.videos, "reîncărcare a originalului", "reîncărcări ale originalului")}</dt>
            <dd>{compactPlural(summary.reuploads.views, "vizualizare", "vizualizări")}</dd>
          </dl>
        )}
        <div className="gm-actions"><ButtonLink variant="primary" icon={Radar} href={`/radar?piesa=${track.id}`}>{unheard > 0 ? "Vezi candidații" : "Vezi videourile"}</ButtonLink></div>
      </div>
    </Hero>
  );
}
