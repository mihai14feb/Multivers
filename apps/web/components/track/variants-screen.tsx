"use client";

import { Layers, RotateCw, WandSparkles } from "lucide-react";
import { useMemo, useState } from "react";
import { StageBadge } from "@/components/ui/badge";
import { Button, ButtonLink } from "@/components/ui/button";
import { Card, place } from "@/components/ui/card";
import { VARIANT_ICON } from "@/components/ui/icon";
import { JobProgress } from "@/components/ui/job-progress";
import { Player } from "@/components/ui/player";
import { EmptyState } from "@/components/ui/state";
import { useToast } from "@/components/ui/toast";
import { VariantPicker, type VariantOption } from "@/components/ui/variant-picker";
import { api } from "@/lib/api";
import { formatAgo, formatTime } from "@/lib/format";
import { currentBatch, jobName } from "@/lib/jobs";
import type { Track, Variant, VariantParams, VariantType } from "@/lib/types";
import { GENERATED_TYPES, stageOf, unseenClips, VARIANT_LABEL } from "@/lib/variants";
import { ApprovalButton } from "./approval-button";
import { Knobs } from "./knobs";
import { useTrack } from "./track-context";
import { TrackHeader } from "./track-header";

/** Cât ține varianta și cum sună. Abia după randare se știe. */
const lengthOf = (v: Variant) => (v.status === "ready" ? { seconds: v.duration_sec, bpm: v.bpm, params: v.params } : {});

/** Originalul, cele cinci variante generate (și cele care lipsesc), apoi mashup-urile. */
function pickerOptions(track: Track, variants: Variant[]): VariantOption[] {
  const generated = GENERATED_TYPES.map((type): VariantOption => {
    const v = variants.find((x) => x.type === type);
    return v ? { key: v.id, type, stage: stageOf(v), ...lengthOf(v) } : { key: type, type, stage: "missing" };
  });
  const mashups = variants.filter((v) => v.type === "mashup").map((v, i, all): VariantOption => ({
    key: v.id, type: "mashup", stage: stageOf(v), ...lengthOf(v), label: all.length > 1 ? `Mashup ${i + 1}` : undefined,
  }));
  return [{ key: "original", type: "original", stage: "approved", seconds: track.duration_sec, bpm: track.bpm }, ...generated, ...mashups];
}

/** La deschidere: întâi ce așteaptă artistul, apoi ce se poate asculta. */
function firstChoice(options: VariantOption[]): string {
  for (const stage of ["pending", "approved", "rejected", "rendering", "failed"] as const) {
    const hit = options.find((o) => o.type !== "original" && o.stage === stage);
    if (hit) return hit.key;
  }
  return "original";
}

export function VariantsScreen() {
  const { track, variants, clips, jobs, refresh } = useTrack();
  const options = useMemo(() => pickerOptions(track, variants), [track, variants]);
  const [choice, setChoice] = useState<string | null>(null);
  const [playing, setPlaying] = useState(false);
  const [busy, setBusy] = useState(false);
  /** Reglajele mutate, dar nerandate încă: sculptura le arată imediat. */
  const [tuned, setTuned] = useState<{ id: string; params: VariantParams } | null>(null);
  const toast = useToast();

  const selected = options.find((o) => o.key === choice) ?? options.find((o) => o.key === firstChoice(options))!;
  const variant = variants.find((v) => v.id === selected.key) ?? null;
  const clip = clips.find((c) => c.variant_id === variant?.id);
  const batch = currentBatch(jobs);

  const generate = async (type: VariantType) => {
    setBusy(true);
    try {
      const created = await api.startVariants(track.id, { types: [type], generate_clips: true, hook_langs: ["ro", "en"] });
      const id = created.find((j) => j.kind === "variant")?.target_id;
      await refresh();
      if (id) setChoice(id);
    } catch (e) {
      toast({ tone: "error", title: "Generarea nu a pornit", text: (e as Error).message });
    } finally {
      setBusy(false);
    }
  };

  /** Varianta eșuată există deja: o randăm din nou, cu clipul ei, nu facem alta. */
  const retry = async (failed: Variant) => {
    setBusy(true);
    try {
      await api.updateVariant(failed.id, failed.params);
      await refresh();
    } catch (e) {
      toast({ tone: "error", title: "Randarea nu a pornit", text: (e as Error).message });
    } finally {
      setBusy(false);
    }
  };

  const progress = batch.length > 0 && <JobProgress title="Generăm variantele" jobs={batch} nameOf={(j) => jobName(j, variants, clips)} />;
  const band = variant?.duration_sec && clip?.status === "ready"
    ? {
        from: clip.start_sec / variant.duration_sec,
        to: Math.min(1, (clip.start_sec + clip.duration_sec) / variant.duration_sec),
        href: `/piese/${track.id}/clipuri`,
        label: `Clip · ${formatTime(clip.start_sec)}–${formatTime(clip.start_sec + clip.duration_sec)}`,
      }
    : null;

  const body = () => {
    switch (selected.stage) {
      case "rendering": return progress;
      case "missing": return (
        <EmptyState
          icon={VARIANT_ICON[selected.type]} title={`Varianta „${VARIANT_LABEL[selected.type]}” nu există încă`}
          action={<Button icon={WandSparkles} busy={busy} onClick={() => void generate(selected.type)}>Generează varianta</Button>}
        >
          O facem din masterul piesei, împreună cu un clip 9:16.
        </EmptyState>
      );
      case "failed": return (
        <EmptyState
          icon={VARIANT_ICON[selected.type]} title="Randarea a eșuat"
          action={variant && variant.type !== "mashup" && <Button icon={RotateCw} busy={busy} onClick={() => void retry(variant)}>Randează varianta</Button>}
        >
          {jobs.find((j) => j.target_id === variant?.id && j.status === "failed")?.error ?? "Worker-ul audio nu a terminat varianta."}
        </EmptyState>
      );
      default: return (
        <>
          <Player track={track} variant={variant} tuned={tuned?.id === variant?.id ? tuned?.params : undefined} band={band} onPlayingChange={setPlaying} />
          {variant && <Knobs key={variant.id + JSON.stringify(variant.params)} variant={variant} onTune={(params) => setTuned(params && { id: variant.id, params })} />}
        </>
      );
    }
  };

  return (
    <>
      <TrackHeader actions={<ApprovalButton />} />
      <div className="bt-grid bt-grid--variants">
        <div className="bt-col" style={place(8)}>
          {body()}
          {selected.stage !== "rendering" && progress}
        </div>
        <div className="bt-col" style={place(4)}>
          <Card icon={Layers} title="Variante" aside={<span className="bt-pill">{variants.length} / 6</span>}>
            <VariantPicker trackId={track.id} options={options} value={selected.key} playing={playing} onChange={setChoice} />
            {variant && !["rendering", "failed"].includes(selected.stage) && <ApprovalRow variant={variant} />}
          </Card>
        </div>
      </div>
    </>
  );
}

function ApprovalRow({ variant }: { variant: Variant }) {
  const { approval, clips } = useTrack();
  const stage = stageOf(variant);
  const item = approval?.items.find((i) => i.variant_id === variant.id);
  const open = approval && !approval.submitted_at && item;
  const text = unseenClips([variant], clips).length > 0
    ? "Artistul a aprobat varianta, dar nu i-a văzut clipul cel nou. Cere iar aprobarea."
    : stage === "approved"
    ? `Artistul a aprobat varianta${item?.decided_at ? ` ${formatAgo(item.decided_at)}` : ""}.`
    : stage === "rejected"
      ? "Artistul a respins varianta. Schimbă reglajele și randeaz-o din nou."
      : open
        ? `Linkul de aprobare a plecat la artist ${formatAgo(approval.requested_at)}.`
        : "Varianta e gata. Cere aprobarea, ca artistul s-o asculte pe telefon.";
  return (
    <div className={`bt-note${stage === "pending" ? " bt-note--amber" : ""}`}>
      <div className="bt-note__head"><StageBadge stage={stage} feminine />{variant.isrc && <span className="bt-facts">{variant.isrc}</span>}</div>
      <p>{text}</p>
      {open && <ButtonLink size="sm" href={`/aprobare/${approval.token}`} target="_blank">Deschide pagina artistului</ButtonLink>}
    </div>
  );
}
