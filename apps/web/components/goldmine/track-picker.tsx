import { Cover } from "@/components/ui/cover";
import { plural } from "@/lib/format";
import { compactPlural, type TrackDemand } from "@/lib/overview";

/** Alegerea piesei, cu ce se cere din fiecare. Apare doar când sunt mai multe. */
export function TrackPicker({ items, selected, onSelect }: { items: TrackDemand[]; selected: string; onSelect: (id: string) => void }) {
  return (
    <div className="gm-picks" role="group" aria-label="Alege piesa">
      {items.map(({ track, summary }) => (
        <button key={track.id} type="button" className="gm-pick" aria-pressed={track.id === selected} onClick={() => onSelect(track.id)}>
          <Cover track={track} />
          <span><b>{track.title}</b><small>{summary.variants.videos > 0 ? compactPlural(summary.variants.views, "vizualizare", "vizualizări") : summary.unheard > 0 ? `${plural(summary.unheard, "video", "videouri")} de ascultat` : "nimic confirmat"}</small></span>
        </button>
      ))}
    </div>
  );
}
