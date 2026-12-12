"use client";

import { AudioWaveform, Gauge, Music2, RotateCw, Speaker, Undo2, type LucideIcon } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { place } from "@/components/ui/card";
import { Slider } from "@/components/ui/field";
import { Icon } from "@/components/ui/icon";
import { useToast } from "@/components/ui/toast";
import { api } from "@/lib/api";
import { formatPercent, formatSigned } from "@/lib/format";
import type { Variant, VariantParams } from "@/lib/types";
import { useTrack } from "./track-context";

/** Limitele din contract (VariantParams). */
const KNOBS: { key: keyof VariantParams; label: string; icon: LucideIcon; min: number; max: number; show: (v: number) => string }[] = [
  { key: "tempo_pct", label: "Tempo", icon: Gauge, min: -30, max: 30, show: (v) => formatSigned(v, "%") },
  { key: "reverb_mix_pct", label: "Reverb (mix)", icon: AudioWaveform, min: 0, max: 100, show: formatPercent },
  { key: "pitch_st", label: "Înălțime", icon: Music2, min: -6, max: 6, show: (v) => formatSigned(v, "st") },
  { key: "bass_db", label: "Bas", icon: Speaker, min: 0, max: 12, show: (v) => formatSigned(v, "dB") },
];

/** Reglajele unei variante. Nimic nu se schimbă până nu randezi din nou. */
export function Knobs({ variant, onTune }: { variant: Variant; onTune?: (params: VariantParams | null) => void }) {
  const { refresh } = useTrack();
  const [params, setParams] = useState(variant.params);
  const [busy, setBusy] = useState(false);
  const toast = useToast();
  // Basul apare la bass boost sau dacă a fost deja pornit; altfel rămân cele trei din design.
  const knobs = KNOBS.filter((k) => k.key !== "bass_db" || variant.type === "bass_boost" || variant.params.bass_db > 0);
  const dirty = knobs.some((k) => params[k.key] !== variant.params[k.key]);

  const change = (next: VariantParams) => {
    setParams(next);
    onTune?.(next);
  };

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
    <div className="bt-col">
      <div className="bt-grid bt-knobs">
        {knobs.map(({ key, label, icon, min, max, show }) => (
          <div key={key} className="bt-card bt-knob" style={place(12 / knobs.length)}>
            <span className="bt-chipicon"><Icon as={icon} /></span>
            <Slider
              label={label} min={min} max={max} value={params[key]} display={show(params[key])}
              led={params[key] !== variant.params[key] ? "amber" : undefined} disabled={busy} onChange={(v) => change({ ...params, [key]: v })}
            />
          </div>
        ))}
      </div>
      {dirty && (
        <div className="bt-card bt-row">
          <p>Auzi reglajele noi după randare. Varianta și clipul ei se trimit apoi iar la aprobare.</p>
          <Button variant="ghost" icon={Undo2} disabled={busy} onClick={() => change(variant.params)}>Anulează reglajele</Button>
          <Button icon={RotateCw} busy={busy} onClick={() => void render()}>Randează varianta</Button>
        </div>
      )}
    </div>
  );
}
