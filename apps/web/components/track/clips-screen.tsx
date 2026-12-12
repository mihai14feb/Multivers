"use client";

import { Clapperboard, Download } from "lucide-react";
import { useState } from "react";
import { StageBadge } from "@/components/ui/badge";
import { ButtonLink } from "@/components/ui/button";
import { CardHead, place } from "@/components/ui/card";
import { ClipPreview } from "@/components/ui/clip-preview";
import { Switch } from "@/components/ui/field";
import { Hero } from "@/components/ui/hero";
import { EmptyState } from "@/components/ui/state";
import { ChipGroup } from "@/components/ui/tabs";
import { useToast } from "@/components/ui/toast";
import { variantAudio } from "@/lib/demo-audio";
import { handleOf } from "@/lib/format";
import type { Clip, Lang } from "@/lib/types";
import { usePreview } from "@/lib/use-preview";
import { LANG_LABEL, LANGS, stageOf, VARIANT_LABEL } from "@/lib/variants";
import { ApprovalButton } from "./approval-button";
import { ClipEditor, draftOf, type ClipDraft } from "./clip-editor";
import { NoVariants, useTrack } from "./track-context";
import { TrackHeader } from "./track-header";

/** Hook-ul în limba cerută; dacă lipsește, primul existent. */
const hookIn = (clip: Pick<Clip, "hooks">, lang: Lang) => (clip.hooks.find((h) => h.lang === lang) ?? clip.hooks[0])?.text ?? "";

function footageName(clip: Clip): string {
  if (clip.source === "pexels") return `Pexels${clip.license?.author ? ` · ${clip.license.author}` : ""}`;
  return clip.source_file ?? "Clipul artistului";
}

export function ClipsScreen() {
  const { track, variants, clips, jobs } = useTrack();
  const [choice, setChoice] = useState<string | null>(null);
  const [lang, setLang] = useState<Lang>("ro");
  const [safe, setSafe] = useState(false);
  const [drafts, setDrafts] = useState<Record<string, ClipDraft>>({});
  const toast = useToast();
  const preview = usePreview((message) => toast({ tone: "error", title: "Clipul nu se aude", text: message }));

  if (clips.length === 0) {
    const href = `/piese/${track.id}/variante`;
    return (
      <>
        <TrackHeader />
        {variants.length === 0 ? <NoVariants action={<ButtonLink href={href}>Alege variantele</ButtonLink>} /> : (
          <EmptyState icon={Clapperboard} title="Piesa nu are încă clipuri" action={<ButtonLink href={href}>Deschide variantele</ButtonLink>}>
            Clipurile se fac odată cu variantele. Generează o variantă nouă ca să primești și clipul ei.
          </EmptyState>
        )}
      </>
    );
  }

  const selected = clips.find((c) => c.id === choice) ?? clips.find((c) => stageOf(c) === "pending") ?? clips[0]!;
  const variantOf = (clip: Clip) => variants.find((v) => v.id === clip.variant_id);
  const setDraft = (id: string, draft: ClipDraft | null) =>
    setDrafts((all) => {
      const next = { ...all };
      if (draft) next[id] = draft;
      else delete next[id];
      return next;
    });

  return (
    <>
      <TrackHeader actions={<><ButtonLink icon={Download} href={`/piese/${track.id}/lansare`}>Exportă pachetul</ButtonLink><ApprovalButton /></>} />
      <div className="bt-grid bt-grid--clips">
        <Hero trackId={track.id} span={8} className="bt-hero--clips" label="Clipurile piesei">
          <CardHead icon={Clapperboard} title="Clipuri 9:16" aside={<Switch compact label="Zone sigure" checked={safe} onChange={setSafe} />} />
          <ChipGroup label="Limba hook-ului" value={lang} onChange={setLang} options={LANGS.map((value) => ({ value, label: LANG_LABEL[value] }))} />
          <div className="mv-cliprow">
            {clips.map((clip) => {
              const variant = variantOf(clip);
              const job = jobs.find((j) => j.target_id === clip.id);
              const shown = drafts[clip.id] ?? draftOf(clip);
              const heard = preview.key === clip.id;
              return (
                <article key={clip.id} className="mv-clipcard">
                  <header>
                    <b>{variant ? VARIANT_LABEL[variant.type] : "Variantă"}</b>
                    <StageBadge stage={stageOf(clip)} progress={job?.status === "running" ? job.progress : undefined} />
                  </header>
                  <ClipPreview
                    clip={clip} template={shown.template_style} hook={hookIn(shown, lang)} caption={shown.caption_cta}
                    handle={handleOf(track.artist)} sound={variant?.title_at_distributor ?? track.title}
                    selected={clip.id === selected.id} showSafe={safe} draft={clip.id in drafts} rendering={job?.progress} onSelect={() => setChoice(clip.id)}
                    audio={{
                      playing: heard && preview.playing,
                      loading: heard && preview.loading,
                      progress: heard ? preview.progress : 0,
                      toggle: () => {
                        if (variant) preview.toggle(clip.id, () => variantAudio(track, variant), { from: clip.start_sec, to: clip.start_sec + clip.duration_sec });
                      },
                    }}
                  />
                  <span className="mv-file-tag">{footageName(clip)}</span>
                </article>
              );
            })}
          </div>
        </Hero>
        <div className="bt-col" style={place(4)}>
        <ClipEditor
          key={selected.id} clip={selected} lang={lang} draft={drafts[selected.id] ?? draftOf(selected)} dirty={selected.id in drafts}
          variantName={VARIANT_LABEL[variantOf(selected)?.type ?? "original"]} onDraft={(draft) => setDraft(selected.id, draft)}
        />
        </div>
      </div>
    </>
  );
}
