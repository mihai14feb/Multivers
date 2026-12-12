"use client";

import { Clapperboard, Download, Layers, RotateCw, WandSparkles } from "lucide-react";
import Link from "next/link";
import { useMemo, useState } from "react";
import { StageBadge } from "@/components/ui/badge";
import { Button, ButtonLink } from "@/components/ui/button";
import { Card, place } from "@/components/ui/card";
import { ClipPreview } from "@/components/ui/clip-preview";
import { VARIANT_ICON } from "@/components/ui/icon";
import { JobProgress } from "@/components/ui/job-progress";
import { Player } from "@/components/ui/player";
import { Readout } from "@/components/ui/readout";
import { EmptyState } from "@/components/ui/state";
import { useToast } from "@/components/ui/toast";
import { VariantPicker, type VariantOption } from "@/components/ui/variant-picker";
import { api } from "@/lib/api";
import { formatAgo, formatLufs, formatTime, handleOf } from "@/lib/format";
import { currentBatch, jobName } from "@/lib/jobs";
import type { Clip, Variant, VariantParams, VariantType } from "@/lib/types";
import { GENERATED_TYPES, stageOf, unseenClips, VARIANT_LABEL } from "@/lib/variants";
import { ApprovalButton } from "./approval-button";
import { Knobs } from "./knobs";
import { useTrack } from "./track-context";
import { TrackHeader } from "./track-header";

/** Originalul, cele cinci variante generate (și cele care lipsesc), apoi mashup-urile. */
function pickerOptions(variants: Variant[]): VariantOption[] {
  const generated = GENERATED_TYPES.map((type): VariantOption => {
    const v = variants.find((x) => x.type === type);
    return v ? { key: v.id, type, stage: stageOf(v) } : { key: type, type, stage: "missing" };
  });
  const mashups = variants.filter((v) => v.type === "mashup").map((v, i, all): VariantOption => ({
    key: v.id, type: "mashup", stage: stageOf(v), label: all.length > 1 ? `Mashup ${i + 1}` : undefined,
  }));
  return [{ key: "original", type: "original", stage: "approved" }, ...generated, ...mashups];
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
  const options = useMemo(() => pickerOptions(variants), [variants]);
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
      <TrackHeader actions={<><ButtonLink icon={Download} href={`/piese/${track.id}/lansare`}>Exportă pachetul</ButtonLink><ApprovalButton /></>} />
      <div className="bt-grid bt-grid--variants">
        <div className="bt-col" style={place(8)}>
          {body()}
          {selected.stage !== "rendering" && progress}
        </div>
        <div className="bt-col" style={place(4)}>
          <Card icon={Layers} title="Variante" aside={<span className="bt-pill">{variants.length} / 6</span>}>
            <VariantPicker options={options} value={selected.key} playing={playing} onChange={setChoice} />
            {variant && !["rendering", "failed"].includes(selected.stage) && <ApprovalRow variant={variant} />}
          </Card>
          <ClipCard variant={variant} clip={clip} progress={jobs.find((j) => j.target_id === clip?.id)?.progress} />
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
      <StageBadge stage={stage} feminine />
      <p>{text}</p>
      <div className="mv-teles">
        {variant.isrc && <Readout label="ISRC" small>{variant.isrc}</Readout>}
        {variant.bpm && <Readout small>{Math.round(variant.bpm)} BPM</Readout>}
        {variant.lufs !== null && <Readout small>{formatLufs(variant.lufs)}</Readout>}
      </div>
      {open && <ButtonLink size="sm" href={`/aprobare/${approval.token}`} target="_blank">Vezi ce primește artistul</ButtonLink>}
    </div>
  );
}

function ClipCard({ variant, clip, progress }: { variant: Variant | null; clip: Clip | undefined; progress: number | undefined }) {
  const { track, clips } = useTrack();
  if (clips.length === 0) return null;
  return (
    <Card icon={Clapperboard} title="Clip 9:16" aside={<Link className="bt-pill" href={`/piese/${track.id}/clipuri`}>Vezi clipurile</Link>}>
      {clip ? (
        <div className="bt-phonewrap">
          <ClipPreview
            clip={clip} hook={clip.hooks[0]?.text ?? ""} caption={clip.caption_cta} handle={handleOf(track.artist)}
            sound={variant?.title_at_distributor ?? track.title} rendering={progress}
          />
        </div>
      ) : <p className="bt-sub">{variant ? "Varianta asta nu are clip." : "Alege o variantă ca să-i vezi clipul."}</p>}
    </Card>
  );
}
