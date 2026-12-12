import { staticFile } from 'remotion';
import { FPS } from './safe-zones';

export type Lang = 'ro' | 'en' | 'es';

/** Props comune pentru toate șabloanele (docs/echipa/andrei.md). */
export type ClipProps = {
  /** Audio-ul variantei, deja tăiat la secvența aleasă (pornește pe un beat). */
  audioUrl: string;
  /** Clipul artistului sau cel Pexels, 9:16 sau orice raport (se taie centrat). */
  videoUrl: string;
  /** Hook-ul în limba `lang`, din clip.hooks. Cel mult 60 de caractere. */
  hookText: string;
  /** clip.caption_cta */
  caption: string;
  durationSec: number;
  lang: Lang;
  /** Autorul filmării de stoc („video: Nume / Pixabay”). Gol pentru filmarea artistului. */
  credit?: string;
  /** Beat-urile din audio, în secunde de la începutul clipului. Fără ele, șabloanele le estimează. */
  beats?: number[];
  /** „Înainte / după”: audio-ul original, redat până la `splitSec`. După, pornește `audioUrl`. */
  beforeAudioUrl?: string;
  splitSec?: number;
  beforeLabel?: string;
  afterLabel?: string;
};

export const HOOK_MAX_CHARS = 60;

export const durationInFrames = (durationSec: number): number => Math.max(1, Math.round(durationSec * FPS));

/** Adresele http(s) și căile absolute rămân așa; numele simple vin din folderul public (testele locale). */
export const resolveSrc = (src: string): string =>
  /^(https?:|blob:|data:|\/)/.test(src) ? src : staticFile(src);
