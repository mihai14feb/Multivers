import type { RadarVideo } from "./types";

/** De la acest scor în sus, amprenta audio confirmă varianta (același prag ca în workers/radar). */
export const AUDIO_CONFIRMED_PCT = 40;

/** Confirmat după sunet: de amprenta audio sau de al doilea ascultător. */
export const isConfirmed = (v: RadarVideo) => v.audio_judge === "listener" || (v.audio_pct != null && v.audio_pct >= AUDIO_CONFIRMED_PCT);

/** Găsit, dar neascultat încă: candidat, nu intră în cifre. */
export const isCandidate = (v: RadarVideo) => v.audio_pct == null && v.audio_judge == null;

/**
 * Videourile care intră în cifrele arătate: variante (nu reîncărcări ale originalului) confirmate după sunet.
 * La o piesă din care radarul n-a ascultat încă nimic (calculator fără amprentă audio), intră toate variantele.
 */
export function counted(videos: RadarVideo[]): RadarVideo[] {
  const heard = new Set(videos.filter((v) => !isCandidate(v)).map((v) => v.track_id));
  return videos.filter((v) => v.variant_type !== "original" && (heard.has(v.track_id) ? isConfirmed(v) : true));
}
