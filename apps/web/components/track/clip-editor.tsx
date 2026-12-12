"use client";

import { Download, PenLine, RotateCw, Save, Sparkles } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { CardHead } from "@/components/ui/card";
import { FieldError, SelectField, TextArea } from "@/components/ui/field";
import { Icon } from "@/components/ui/icon";
import { useToast } from "@/components/ui/toast";
import { api, fileUrl, USES_MOCKS } from "@/lib/api";
import type { Clip, Lang, VideoSource } from "@/lib/types";
import { LANG_LABEL, stageOf, TEMPLATES } from "@/lib/variants";
import { useTrack } from "./track-context";

export type ClipDraft = Pick<Clip, "hooks" | "caption_cta" | "template_style" | "source">;
export const draftOf = ({ hooks, caption_cta, template_style, source }: Clip): ClipDraft => ({ hooks, caption_cta, template_style, source });

/** Limitele din contract: Hook.text și ClipUpdate.caption_cta. */
const HOOK_MAX = 60;
const CAPTION_MAX = 120;

interface ClipEditorProps {
  clip: Clip;
  lang: Lang;
  draft: ClipDraft;
  dirty: boolean;
  variantName: string;
  /** null: renunță la ciornă. */
  onDraft: (draft: ClipDraft | null) => void;
}

export function ClipEditor({ clip, lang, draft, dirty, variantName, onDraft }: ClipEditorProps) {
  const { clips, jobs, setClips, refresh } = useTrack();
  const [busy, setBusy] = useState<"save" | "hook" | null>(null);
  const toast = useToast();
  const hook = draft.hooks.find((h) => h.lang === lang)?.text ?? "";
  const rendering = stageOf(clip) === "rendering";
  const failed = stageOf(clip) === "failed";
  // Job-urile vin cele mai noi întâi.
  const reason = jobs.find((j) => j.target_id === clip.id && j.status === "failed")?.error;
  // O limbă golită înseamnă că nu o mai vrei; cel puțin un hook trebuie să rămână.
  const hooks = draft.hooks.map((h) => ({ ...h, text: h.text.trim() })).filter((h) => h.text);

  const setHook = (text: string) => {
    const exists = draft.hooks.some((h) => h.lang === lang);
    onDraft({ ...draft, hooks: exists ? draft.hooks.map((h) => (h.lang === lang ? { ...h, text } : h)) : [...draft.hooks, { lang, text }] });
  };

  const run = async (kind: "save" | "hook", work: () => Promise<Clip>, failure: string) => {
    setBusy(kind);
    try {
      const next = await work();
      onDraft(null);
      setClips(clips.map((c) => (c.id === next.id ? next : c)));
      void refresh();
    } catch (e) {
      toast({ tone: "error", title: failure, text: (e as Error).message });
    } finally {
      setBusy(null);
    }
  };

  return (
    <section className="bt-card" aria-label="Clipul selectat">
      <CardHead icon={PenLine} title="Clipul selectat" aside={<span className="bt-pill">{variantName} · {clip.duration_sec} s</span>} />
      {failed && <FieldError>Randarea a eșuat. {reason ?? "Worker-ul video nu a terminat clipul."}</FieldError>}
      <TextArea
        label={`Hook · ${LANG_LABEL[lang].toLowerCase()}`} aside={`${hook.length} / ${HOOK_MAX}`} maxLength={HOOK_MAX} value={hook} disabled={rendering}
        placeholder="Textul care apare în primele secunde" error={hooks.length === 0 ? "Clipul are nevoie de cel puțin un hook." : null}
        onChange={(e) => setHook(e.target.value)}
      />
      <TextArea
        label="Descriere" aside={`${draft.caption_cta.length} / ${CAPTION_MAX}`} maxLength={CAPTION_MAX} value={draft.caption_cta} disabled={rendering}
        className="mv-textarea mv-textarea--short" onChange={(e) => onDraft({ ...draft, caption_cta: e.target.value })}
      />
      <div className="mv-field">
        <span className="mv-label">Șablon</span>
        <div className="mv-templates" role="group" aria-label="Șablon">
          {TEMPLATES.map((t) => (
            <button
              key={t.id} type="button" className="mv-template" aria-pressed={draft.template_style === t.id} disabled={rendering}
              onClick={() => onDraft({ ...draft, template_style: t.id })}
            >
              {t.name}<span>{t.hint}</span>
            </button>
          ))}
        </div>
      </div>
      <SelectField label="Sursa video" value={draft.source} disabled={rendering} onChange={(e) => onDraft({ ...draft, source: e.target.value as VideoSource })}>
        <option value="artist">Clipurile artistului</option>
        <option value="pexels">Filmare de stoc (Pixabay)</option>
      </SelectField>
      {draft.source === clip.source && (clip.source === "pexels" ? clip.license?.author : clip.source_file) && <p className="mv-sub">{clip.source === "pexels" ? `Filmare de ${clip.license!.author}, de pe ${clip.license!.provider === "pexels" ? "Pexels" : "Pixabay"}.` : `Filmarea: ${clip.source_file}`}</p>}
      {dirty && <p className="mv-sub">După salvare, clipul se randează din nou și se trimite iar la aprobare.</p>}
      <div className="mv-card__actions">
        <Button
          icon={Sparkles} busy={busy === "hook"} disabled={busy !== null || rendering}
          onClick={() => void run("hook", () => api.newHooks(clip.id), "Hook-ul nou nu a venit")}
        >
          Scrie alt hook
        </Button>
        <Button
          icon={failed && !dirty ? RotateCw : Save} busy={busy === "save"} disabled={(!dirty && !failed) || busy !== null || rendering || hooks.length === 0}
          onClick={() => void run("save", () => api.updateClip(clip.id, { ...draft, hooks }), "Clipul nu s-a salvat")}
        >
          {failed && !dirty ? "Randează clipul" : "Salvează clipul"}
        </Button>
      </div>
      {!USES_MOCKS && clip.video_key && !rendering && !failed && (
        <a className="mv-btn mv-btn--ghost mv-btn--block" href={fileUrl.clip(clip.id, jobs.find((j) => j.target_id === clip.id)?.id)} download={`${clip.id}.mp4`}><Icon as={Download} />Descarcă clipul</a>
      )}
    </section>
  );
}
