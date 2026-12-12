import { TrendingUp } from "lucide-react";
import { Card } from "@/components/ui/card";
import { formatCompact, plural } from "@/lib/format";
import { growthOf } from "@/lib/growth";
import { compactPlural, viewsWord } from "@/lib/overview";
import type { RadarVideo } from "@/lib/types";

const W = 640, H = 180, PAD = 6;

export function GrowthCard({ videos, now = new Date() }: { videos: RadarVideo[]; now?: Date }) {
  const { points, undated, recent } = growthOf(videos, now);
  if (points.length === 0) return null;
  const top = Math.max(1, points.at(-1)!.views);
  const x = (i: number) => (points.length === 1 ? W / 2 : (i / (points.length - 1)) * W);
  const y = (v: number) => H - PAD - (v / top) * (H - 2 * PAD);
  const line = points.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(p.views).toFixed(1)}`).join(" ");
  const years = points.map((p, i) => ({ i, year: p.quarter.slice(0, 4) })).filter((p, n, all) => n === 0 || all[n - 1]!.year !== p.year);
  const last = points.at(-1)!;
  return (
    <Card icon={TrendingUp} title="Când au apărut variantele" span={12} className="gm-growth">
      <p className="gm-growth__sum">
        <b>{formatCompact(last.views)}</b> {viewsWord(last.views)} pe {plural(last.videos, "variantă confirmată", "variante confirmate")}, apărute din {points[0]!.quarter.slice(0, 4)}
        {recent.videos > 0 && <span> · <b>{recent.videos}</b> noi în ultimul an, cu {compactPlural(recent.views, "vizualizare", "vizualizări")}</span>}
      </p>
      <svg className="gm-growth__chart" viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img"
        aria-label={`Vizualizările variantelor confirmate, adunate după trimestrul în care au apărut: de la ${formatCompact(points[0]!.views)} în ${points[0]!.quarter} la ${formatCompact(last.views)} în ${last.quarter}.`}>
        <path className="gm-growth__area" d={`${line} L${W},${H} L0,${H} Z`} />
        <path className="gm-growth__line" d={line} vectorEffect="non-scaling-stroke" />
      </svg>
      <div className="gm-growth__axis" aria-hidden="true">
        {years.map((p) => <span key={p.year} style={{ left: `${(x(p.i) / W) * 100}%` }}>{p.year}</span>)}
      </div>
      <p className="bt-sub gm-foot">
        Fiecare variantă e pusă la data la care a fost urcată, cu vizualizările de azi. YouTube nu dă istoricul pe zile, așa că nu-l desenăm.
        {undated > 0 && ` ${plural(undated, "variantă fără dată", "variante fără dată")} nu apar pe grafic.`}
      </p>
    </Card>
  );
}
