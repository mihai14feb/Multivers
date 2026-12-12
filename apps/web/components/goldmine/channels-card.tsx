"use client";

import { Users } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { Card } from "@/components/ui/card";
import { ChipGroup } from "@/components/ui/tabs";
import { formatPercent, plural } from "@/lib/format";
import { compactPlural, openVariants } from "@/lib/overview";
import { tally, topChannels } from "@/lib/radar";
import type { RadarVideo } from "@/lib/types";
import { ViewsBar } from "./views-bar";

type Scope = "track" | "catalog";

interface ChannelsCardProps {
  videos: RadarVideo[];
  trackId: string;
  trackTitle: string;
  /** Când sunt mai multe piese în catalog, permite comutarea între piesa aleasă și tot catalogul. */
  catalogVideos?: RadarVideo[];
}

/** Canalele cu cele mai multe vizualizări. Videourile revendicate sau ale partenerilor nu mai câștigă „în locul tău”, deci nu intră. */
export function ChannelsCard({ videos, trackId, trackTitle, catalogVideos }: ChannelsCardProps) {
  const [scope, setScope] = useState<Scope>("track");
  const activeScope: Scope = catalogVideos ? scope : "track";
  const source = activeScope === "catalog" && catalogVideos ? catalogVideos : videos;
  const open = openVariants(source);
  const top = topChannels(open);
  const all = tally(open);
  const share = (top.reduce((sum, c) => sum + c.views, 0) / Math.max(1, all.views)) * 100;
  const href = activeScope === "catalog" ? "/radar" : `/radar?piesa=${trackId}`;

  return (
    <Card
      icon={Users}
      title="Cine câștigă în locul tău"
      span={7}
      aside={catalogVideos && (
        <ChipGroup
          label="Pentru ce piese"
          value={activeScope}
          onChange={setScope}
          options={[{ value: "track", label: trackTitle }, { value: "catalog", label: "Tot catalogul" }]}
        />
      )}
    >
      {top.length === 0 ? <p className="bt-sub">Ai hotărât pentru toate variantele confirmate. Aici apar canalele noi pe care le găsește radarul.</p> : (
        <>
          <table className="mv-table gm-table gm-table--channels">
            <caption className="mv-hidden">Canalele cu cele mai multe vizualizări pe variante confirmate după sunet și nerevendicate</caption>
            <thead><tr><th scope="col">Canal</th><th scope="col">Vizualizări</th></tr></thead>
            <tbody>
              {top.map((c) => (
                <tr key={c.channel}>
                  <th scope="row">
                    <span className="gm-type">
                      <span>
                        <b><Link className="gm-chlink" href={href}><bdi>{c.channel}</bdi></Link></b>
                        <small>{c.subscribers !== null && `${compactPlural(c.subscribers, "abonat", "abonați")} · `}{plural(c.videos, "video", "videouri")}</small>
                      </span>
                    </span>
                  </th>
                  <td><ViewsBar views={c.views} top={top[0]!.views} /></td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="bt-sub gm-foot">{all.channels > top.length && `Primele ${top.length} din ${plural(all.channels, "canal", "canale")} au ${formatPercent(share)} din vizualizări. `}Numărăm variantele confirmate după sunet și nerevendicate.</p>
        </>
      )}
    </Card>
  );
}
