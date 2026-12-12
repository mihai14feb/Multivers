"use client";

import { Search } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useId, useRef, useState, type KeyboardEvent } from "react";
import { Cover } from "@/components/ui/cover";
import { Icon } from "@/components/ui/icon";
import { fold, plural } from "@/lib/format";
import type { TrackListItem } from "@/lib/types";

const MAX = 6;

/** Căutarea din bara de sus: sari direct la o piesă, de pe orice ecran. Ctrl + K o deschide. */
export function TrackSearch({ tracks }: { tracks: TrackListItem[] | undefined }) {
  const router = useRouter();
  const id = useId();
  const input = useRef<HTMLInputElement>(null);
  const [text, setText] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);

  useEffect(() => {
    const onKey = (e: globalThis.KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        input.current?.focus();
      }
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, []);

  const needle = fold(text.trim());
  const hits = (tracks ?? []).filter(({ track }) => fold(`${track.title} ${track.isrc ?? ""}`).includes(needle)).slice(0, MAX);
  const at = Math.min(active, hits.length - 1);

  const go = (trackId: string) => {
    setText("");
    setOpen(false);
    input.current?.blur();
    router.push(`/piese/${trackId}/variante`);
  };
  const onKeyDown = (e: KeyboardEvent) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      setOpen(true);
      if (hits.length > 0) setActive((at + (e.key === "ArrowDown" ? 1 : -1) + hits.length) % hits.length);
    } else if (e.key === "Enter" && open && hits[at]) go(hits[at].track.id);
    else if (e.key === "Escape") {
      setText("");
      setOpen(false);
    }
  };

  return (
    <div className="bt-searchbox" onBlur={(e) => !e.currentTarget.contains(e.relatedTarget) && setOpen(false)}>
      <label className="bt-search">
        <Icon as={Search} />
        <input
          ref={input} type="search" placeholder="Caută o piesă sau un ISRC" aria-label="Caută o piesă sau un ISRC" autoComplete="off"
          role="combobox" aria-expanded={open} aria-controls={`${id}-l`} aria-activedescendant={open && hits[at] ? `${id}-${at}` : undefined}
          value={text} onFocus={() => setOpen(true)} onKeyDown={onKeyDown}
          onChange={(e) => {
            setText(e.target.value);
            setActive(0);
            setOpen(true);
          }}
        />
        <kbd aria-hidden="true">Ctrl K</kbd>
      </label>
      {open && tracks && (
        <div className="bt-hits">
          <ul id={`${id}-l`} role="listbox" aria-label="Piese găsite">
            {hits.map(({ track, variants }, i) => (
              <li
                key={track.id} id={`${id}-${i}`} role="option" aria-selected={i === at}
                // mousedown ar lua focusul din câmp și ar închide lista înainte de clic.
                onMouseDown={(e) => e.preventDefault()} onMouseEnter={() => setActive(i)} onClick={() => go(track.id)}
              >
                <Cover track={track} />
                <span><b>{track.title}</b><small>{variants.length === 0 ? "Fără variante" : plural(variants.length, "variantă", "variante")}{track.isrc && ` · ${track.isrc}`}</small></span>
              </li>
            ))}
          </ul>
          {hits.length === 0 && <p role="status">Nicio piesă nu se potrivește.</p>}
        </div>
      )}
    </div>
  );
}
