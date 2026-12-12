"use client";

import { useRef, type KeyboardEvent } from "react";
import { STAGE_TEXT, VARIANT_LABEL, type Stage } from "@/lib/variants";
import type { VariantType } from "@/lib/types";
import { Icon, VARIANT_ICON } from "./icon";
import { Equalizer, Led } from "./readout";

export interface VariantOption {
  /** Id-ul variantei, „original” sau tipul care lipsește. */
  key: string;
  type: VariantType;
  stage: Stage | "missing";
  /** Alt nume decât tipul, când sunt mai multe de același fel. */
  label?: string;
}

interface VariantPickerProps {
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

/** Grila de variante. Se comportă ca un grup radio: săgețile mută selecția. */
export function VariantPicker({ options, value, playing = false, onChange }: VariantPickerProps) {
  const refs = useRef<(HTMLButtonElement | null)[]>([]);

  const onKeyDown = (e: KeyboardEvent, i: number) => {
    const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
    if (!step) return;
    e.preventDefault();
    const n = (i + step + options.length) % options.length;
    onChange(options[n]!.key);
    refs.current[n]?.focus();
  };

  return (
    <div className="mv-variants" role="radiogroup" aria-label="Variantă">
      {options.map((option, i) => {
        const { key, type, stage, label = VARIANT_LABEL[type] } = option;
        const selected = key === value;
        return (
          <button
            key={key} ref={(el) => void (refs.current[i] = el)} type="button" role="radio" aria-checked={selected} tabIndex={selected ? 0 : -1}
            aria-label={type === "original" ? "Original" : `${label}, ${STAGE_TEXT[stage]}`}
            className={`mv-variant${stage === "missing" ? " is-missing" : ""}`} onClick={() => onChange(key)} onKeyDown={(e) => onKeyDown(e, i)}
          >
            <Icon as={VARIANT_ICON[type]} />
            <span>{label}</span>
            <span className="mv-variant__end"><End option={option} sounding={selected && playing} /></span>
          </button>
        );
      })}
    </div>
  );
}
