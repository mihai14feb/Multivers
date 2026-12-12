import { ArrowUpRight, Ear } from "lucide-react";
import Link from "next/link";
import { Card } from "@/components/ui/card";
import { Count } from "@/components/ui/count";
import { Icon } from "@/components/ui/icon";
import { formatNumber, plural } from "@/lib/format";
import type { TrackDemand } from "@/lib/overview";

/** Din ce ies cifrele: cât a ascultat radarul și ce rămâne pe dinafară. */
export function HeardCard({ item: { track, videos, summary } }: { item: TrackDemand }) {
  const { variants, reuploads, candidates, unheard } = summary;
  const parts = [
    { key: "yes", n: variants.videos, text: "variante confirmate, cele numărate" },
    { key: "copy", n: reuploads.videos, text: `${reuploads.videos === 1 ? "reîncărcare a" : "reîncărcări ale"} originalului` },
    { key: "no", n: candidates.videos - unheard, text: "ascultate, dar neconfirmate" },
    { key: "wait", n: unheard, text: "candidați încă neascultați" },
  ].filter((p) => p.n > 0);
  return (
    <Card icon={Ear} title="Cât a ascultat radarul" span={5} className="gm-heard" aside={<Link className="bt-pill" href={`/radar?piesa=${track.id}`}>Deschide Radarul<Icon as={ArrowUpRight} /></Link>}>
      <p className="gm-heard__sum"><b><Count value={videos.length - unheard} format={formatNumber} /></b> din {plural(videos.length, "video găsit", "videouri găsite")}</p>
      <div className="gm-split" aria-hidden="true">{parts.map((p) => <i key={p.key} data-part={p.key} style={{ flexGrow: p.n }} />)}</div>
      <ul className="gm-legend">
        {parts.map((p) => <li key={p.key}><i data-part={p.key} aria-hidden="true" /><b>{formatNumber(p.n)}</b> {p.text}</li>)}
      </ul>
      <p className="bt-sub gm-foot">{unheard > 0 ? "Cifrele cresc singure, pe măsură ce radarul ascultă." : "Radarul a ascultat tot ce a găsit."}</p>
    </Card>
  );
}
