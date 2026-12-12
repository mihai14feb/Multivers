import type { CSSProperties } from "react";
import { formatCompact, formatNumber } from "@/lib/format";

/** Vizualizările, cu bara față de cel mai mare rând. Bara doar arată ce spune deja cifra. */
export function ViewsBar({ views, top }: { views: number; top: number }) {
  return (
    <span className="gm-views" title={formatNumber(views)}>
      <i aria-hidden="true" style={{ "--p": `${(views / Math.max(1, top)) * 100}%` } as CSSProperties} />
      <b>{formatCompact(views)}</b>
    </span>
  );
}
