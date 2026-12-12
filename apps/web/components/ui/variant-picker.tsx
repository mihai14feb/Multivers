"use client";

import { useRef, type CSSProperties, type KeyboardEvent } from "react";
import { coverFor } from "@/lib/covers";
import { formatTime } from "@/lib/format";
import { STAGE_TEXT, VARIANT_LABEL, type Stage } from "@/lib/variants";
import type { VariantParams, VariantType } from "@/lib/types";
import { Icon, VARIANT_ICON } from "./icon";
import { Equalizer, Led } from "./readout";

export interface VariantOption {
  /** Id-ul variantei, „original” sau tipul care lipsește. */
  key: string;
  type: VariantType;
  stage: Stage | "missing";
  /** Alt nume decât tipul, când sunt mai multe de același fel. */
  label?: string;
  seconds?: number | null;
  bpm?: number | null;
  params?: VariantParams;
}

interface VariantPickerProps {
  /** Piesa dă culorile barelor. */
  trackId: string;
  options: VariantOption[];
  value: string;
  playing?: boolean;
  onChange: (key: string) => void;
}

function End({ option, sounding }: { option: VariantOption; sounding: boolean }) {
  if (sounding) return <Equalizer />;
  if (option.type === "original") return null;
  switch (option.stage) {
    case "approved": return <span className="mv-variant__ok" />;
    case "pending": return <Led tone="amber" />;
    case "rendering": return <span className="mv-dot mv-dot--live" />;
    case "rejected":
    case "failed": return <span className="mv-dot mv-dot--no" />;
    default: return <span className="mv-dot" />;
  }
}

/** Câți timpi ține un segment din bară. Toate variantele au la fel de multe segmente: e aceeași piesă, întinsă sau strânsă. */
const BEATS = 32;

/** Lungimea variantei față de cea mai lungă. Basul o îngroașă, reverbul îi lasă o coadă. */
function Length({ option: { seconds, bpm, params }, longest }: { option: VariantOption; longest: number }) {
  if (!seconds) return <span className="bt-len is-empty" aria-hidden="true" />;
  const size = {
    "--len": `${(seconds / longest) * 100}%`,
    "--beat": bpm ? `${((BEATS * 60) / bpm / seconds) * 100}%` : "100%",
    "--thick": `${4 + (params?.bass_db ?? 0) * 0.7}px`,
    "--tail": `${(params?.reverb_mix_pct ?? 0) * 0.6}px`,
  } as CSSProperties;
  return <span className="bt-len" style={size} aria-hidden="true"><i /></span>;
}

/** Variantele, ca lungimi ale aceleiași piese. Lista se comportă ca un grup radio: săgețile mută selecția. */
export function VariantPicker({ trackId, options, value, playing = false, onChange }: VariantPickerProps) {
  const refs = useRef<(HTMLButtonElement | null)[]>([]);
  const longest = Math.max(1, ...options.map((o) => o.seconds ?? 0));

  const onKeyDown = (e: KeyboardEvent, i: number) => {
    const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
    if (!step) return;
    e.preventDefault();
    const n = (i + step + options.length) % options.length;
    onChange(options[n]!.key);
    refs.current[n]?.focus();
  };

  return (
    <div className="mv-variants" role="radiogroup" aria-label="Variantă" data-tone={coverFor(trackId)}>
      {options.map((option, i) => {
        const { key, type, stage, seconds, label = VARIANT_LABEL[type] } = option;
        const selected = key === value;
        return (
          <button
            key={key} ref={(el) => void (refs.current[i] = el)} type="button" role="radio" aria-checked={selected} tabIndex={selected ? 0 : -1}
            aria-label={[label, type !== "original" && STAGE_TEXT[stage], seconds && formatTime(seconds)].filter(Boolean).join(", ")}
            className={`mv-variant${stage === "missing" ? " is-missing" : ""}`} onClick={() => onChange(key)} onKeyDown={(e) => onKeyDown(e, i)}
          >
            <Icon as={VARIANT_ICON[type]} />
            <span>{label}</span>
            <small>{seconds ? formatTime(seconds) : ""}</small>
            <span className="mv-variant__end"><End option={option} sounding={selected && playing} /></span>
            <Length option={option} longest={longest} />
          </button>
        );
      })}
    </div>
  );
}
