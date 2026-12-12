"use client";

import { Heart, MessageCircle, Music, Pause, Play, Share2 } from "lucide-react";
import { useEffect, useRef, useState, type CSSProperties } from "react";
import { fileUrl, USES_MOCKS } from "@/lib/api";
import { formatTime } from "@/lib/format";
import type { Clip, TemplateStyle } from "@/lib/types";
import { stageOf } from "@/lib/variants";
import { Icon } from "./icon";
import { Equalizer, ProgressBar } from "./readout";

interface ClipPreviewProps {
  clip: Clip;
  /** Textul de pe ecran, în limba aleasă. Cât timp editezi, e ciorna. */
  hook: string;
  caption: string;
  template?: TemplateStyle;
  /** Numele piesei din bara de jos, ca pe TikTok. */
  sound: string;
  handle: string;
  selected?: boolean;
  showSafe?: boolean;
  /** Are modificări nesalvate: MP4-ul e cel vechi, deci arătăm compoziția. */
  draft?: boolean;
  /** Progresul randării, dacă e în lucru. */
  rendering?: number;
  onSelect?: () => void;
  audio?: { playing: boolean; loading: boolean; progress: number; toggle: () => void };
}

const SCENE: Record<TemplateStyle, string> = { hook_mare: "night", versuri_pe_ecran: "sunset", inainte_dupa: "studio", reactie: "club" };

/** Clipul 9:16. Cu MP4-ul de la worker, îl redă; fără el, desenează compoziția din șablon, hook și descriere. */
export function ClipPreview(props: ClipPreviewProps) {
  const { clip, hook, caption, template = clip.template_style, sound, handle, selected, showSafe, draft, rendering, onSelect, audio } = props;
  const [broken, setBroken] = useState(false);
  const stage = stageOf(clip);
  const hasVideo = !draft && !USES_MOCKS && clip.video_key !== null && stage !== "rendering" && stage !== "failed" && !broken;
  useEffect(() => setBroken(false), [clip.video_key, clip.status]);

  const classes = ["mv-clip", `mv-clip--${template}`, selected && "is-selected", showSafe && "show-safe"].filter(Boolean).join(" ");
  return (
    <div className={classes} style={{ "--p": `${(audio?.progress ?? 0) * 100}%` } as CSSProperties}>
      {hasVideo ? <ClipVideo key={clip.id} clip={clip} onBroken={() => setBroken(true)} /> : (
        <>
          <div className={`mv-scene mv-scene--${SCENE[template]}`}><div className="mv-scene__fig" /></div>
          {template === "inainte_dupa" && <div className="mv-clip__split" />}
          {template === "reactie" && <div className="mv-clip__pip"><div className="mv-scene mv-scene--studio"><div className="mv-scene__fig" /></div></div>}
          <div className="mv-clip__vig" />
          <div className="mv-clip__progress" />
          {hook && <p className="mv-clip__hook"><span>{hook}</span></p>}
          <div className="mv-clip__rail" aria-hidden="true">
            <span className="mv-av" /><Icon as={Heart} fill /><Icon as={MessageCircle} fill /><Icon as={Share2} />
          </div>
          <div className="mv-clip__cap">
            <b>{handle}</b>{caption}
            <span><Icon as={Music} /><em>{sound}</em></span>
          </div>
        </>
      )}
      <div className="mv-clip__safe" aria-hidden="true">
        <span className="mv-clip__zone mv-clip__zone--top">bara de sus</span>
        <span className="mv-clip__zone mv-clip__zone--rail">butoane</span>
        <span className="mv-clip__zone mv-clip__zone--bottom">descriere</span>
      </div>
      {onSelect && <button type="button" className="mv-clip__hit" aria-label={`Selectează clipul „${hook || sound}”`} aria-pressed={selected} onClick={onSelect} />}
      {stage === "rendering" && (
        <div className="mv-clip__wait">Se randează<ProgressBar value={rendering ?? 0} label="Randarea clipului" /></div>
      )}
      {stage === "failed" && <div className="mv-clip__wait">Randarea a eșuat</div>}
      {!hasVideo && audio && (selected || audio.playing) && stage !== "rendering" && stage !== "failed" && (
        <>
          {audio.playing && (
            <span className="mv-clip__live"><Equalizer />{formatTime(audio.progress * clip.duration_sec)} / {formatTime(clip.duration_sec)}</span>
          )}
          <button type="button" className="mv-clip__ctrl" aria-label={audio.playing ? "Oprește clipul" : "Redă clipul"} aria-busy={audio.loading} onClick={audio.toggle}>
            {audio.loading ? <Equalizer /> : <Icon as={audio.playing ? Pause : Play} fill />}
          </button>
        </>
      )}
    </div>
  );
}

function ClipVideo({ clip, onBroken }: { clip: Clip; onBroken: () => void }) {
  const video = useRef<HTMLVideoElement>(null);
  const [playing, setPlaying] = useState(false);
  // Componenta dispare cât se randează, deci fiecare randare primește altă versiune.
  const [version] = useState(() => Date.now().toString(36));
  return (
    <>
      <video
        ref={video} src={fileUrl.clip(clip.id, version)} poster={fileUrl.clipThumb(clip.id, version)} playsInline loop preload="metadata"
        onError={onBroken} onPlay={() => setPlaying(true)} onPause={() => setPlaying(false)}
      />
      <button
        type="button" className="mv-clip__ctrl" aria-label={playing ? "Oprește clipul" : "Redă clipul"} style={{ opacity: playing ? 0.35 : 1 }}
        // O pauză rapidă anulează pornirea; un fișier stricat ajunge oricum la onError.
        onClick={() => void (playing ? video.current?.pause() : video.current?.play().catch(() => undefined))}
      >
        <Icon as={playing ? Pause : Play} fill />
      </button>
    </>
  );
}
