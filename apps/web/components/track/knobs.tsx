"use client";

import { RotateCw, Undo2 } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Slider } from "@/components/ui/field";
import { useToast } from "@/components/ui/toast";
import { api } from "@/lib/api";
import { formatPercent, formatSigned } from "@/lib/format";
import type { Variant, VariantParams } from "@/lib/types";
import { useTrack } from "./track-context";

/** Limitele din contract (VariantParams). */
const KNOBS: { key: keyof VariantParams; label: string; min: number; max: number; show: (v: number) => string }[] = [
  { key: "tempo_pct", label: "Tempo", min: -30, max: 30, show: (v) => formatSigned(v, "%") },
  { key: "reverb_mix_pct", label: "Reverb (mix)", min: 0, max: 100, show: formatPercent },
  { key: "pitch_st", label: "Înălțime", min: -6, max: 6, show: (v) => formatSigned(v, "st") },
  { key: "bass_db", label: "Bas", min: 0, max: 12, show: (v) => formatSigned(v, "dB") },
];

/** Reglajele unei variante. Nimic nu se schimbă până nu randezi din nou. */
export function Knobs({ variant }: { variant: Variant }) {
  const { refresh } = useTrack();
  const [params, setParams] = useState(variant.params);
  const [busy, setBusy] = useState(false);
  const toast = useToast();
  // Basul apare la bass boost sau dacă a fost deja pornit; altfel rămân cele trei din design.
  const knobs = KNOBS.filter((k) => k.key !== "bass_db" || variant.type === "bass_boost" || variant.params.bass_db > 0);
  const dirty = knobs.some((k) => params[k.key] !== variant.params[k.key]);

  const render = async () => {
    setBusy(true);
    try {
      await api.updateVariant(variant.id, params);
      await refresh();
    } catch (e) {
      toast({ tone: "error", title: "Randarea nu a pornit", text: (e as Error).message });
      setBusy(false);
    }
  };

  return (
    <div className="mv-stack">
      <div className="mv-grid-3 mv-knobs" style={{ gridTemplateColumns: `repeat(${knobs.length}, minmax(0, 1fr))`, gap: "var(--space-5)" }}>
        {knobs.map(({ key, label, min, max, show }) => (
          <Slider
            key={key} label={label} min={min} max={max} value={params[key]} display={show(params[key])}
            led={params[key] !== variant.params[key] ? "amber" : "on"} disabled={busy} onChange={(v) => setParams({ ...params, [key]: v })}
          />
        ))}
      </div>
      {dirty && (
        <div className="mv-approval">
          <p>Auzi reglajele noi după randare. Varianta și clipul ei se trimit apoi iar la aprobare.</p>
          <Button variant="ghost" icon={Undo2} disabled={busy} onClick={() => setParams(variant.params)}>Anulează reglajele</Button>
          <Button icon={RotateCw} busy={busy} onClick={() => void render()}>Randează varianta</Button>
        </div>
      )}
    </div>
  );
}
