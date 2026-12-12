import { Users } from "lucide-react";
import { Card } from "@/components/ui/card";
import { formatPercent, plural } from "@/lib/format";
import { compactPlural, openVariants } from "@/lib/overview";
import { tally, topChannels } from "@/lib/radar";
import type { RadarVideo } from "@/lib/types";
import { ViewsBar } from "./views-bar";

/** Canalele cu cele mai multe vizualizări. Videourile revendicate sau ale partenerilor nu mai câștigă „în locul tău”, deci nu intră. */
export function ChannelsCard({ videos }: { videos: RadarVideo[] }) {
  const open = openVariants(videos);
  const top = topChannels(open);
  const all = tally(open);
  const share = (top.reduce((sum, c) => sum + c.views, 0) / Math.max(1, all.views)) * 100;
  return (
    <Card icon={Users} title="Cine câștigă în locul tău" span={7}>
      {top.length === 0 ? <p className="bt-sub">Ai hotărât pentru toate variantele confirmate. Aici apar canalele noi pe care le găsește radarul.</p> : (
        <>
          <table className="mv-table gm-table gm-table--channels">
            <caption className="mv-hidden">Canalele cu cele mai multe vizualizări pe variante confirmate după sunet și nerevendicate</caption>
            <thead><tr><th scope="col">Canal</th><th scope="col">Vizualizări</th></tr></thead>
            <tbody>
              {top.map((c) => (
                <tr key={c.channel}>
                  <th scope="row"><span className="gm-type"><span><b><bdi>{c.channel}</bdi></b><small>{c.subscribers !== null && `${compactPlural(c.subscribers, "abonat", "abonați")} · `}{plural(c.videos, "video", "videouri")}</small></span></span></th>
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
