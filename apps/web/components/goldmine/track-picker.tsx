import { Cover } from "@/components/ui/cover";
import { formatCompact, plural } from "@/lib/format";
import type { TrackDemand } from "@/lib/overview";

/** Alegerea piesei, cu ce se cere din fiecare. Apare doar când sunt mai multe. */
export function TrackPicker({ items, selected, onSelect }: { items: TrackDemand[]; selected: string; onSelect: (id: string) => void }) {
  return (
    <div className="gm-picks" role="group" aria-label="Alege piesa">
      {items.map(({ track, summary }) => (
        <button key={track.id} type="button" className="gm-pick" aria-pressed={track.id === selected} onClick={() => onSelect(track.id)}>
          <Cover track={track} />
          <span>
            <b>{track.title}</b>
            <small>
              {summary.variants.videos > 0
                ? `${formatCompact(summary.variants.views)} · ${plural(summary.variants.videos, "variantă", "variante")}`
                : summary.reuploads.videos > 0
                  ? `${plural(summary.reuploads.videos, "reîncărcare", "reîncărcări")} · ${formatCompact(summary.reuploads.views)}`
                  : summary.unheard > 0
                    ? `${plural(summary.unheard, "candidat", "candidați")} de ascultat`
                    : "nimic confirmat"}
            </small>
          </span>
        </button>
      ))}
    </div>
  );
}
