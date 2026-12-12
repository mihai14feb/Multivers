import React, { useMemo } from 'react';
import { AbsoluteFill, Audio, useVideoConfig } from 'remotion';
import { Caption } from '../components/Caption';
import { Credit } from '../components/Credit';
import { Footage } from '../components/Footage';
import { WordsText } from '../components/WordsText';
import { useClipAudio } from '../lib/use-clip-audio';
import { wordTimes } from '../lib/word-times';
import { resolveSrc, type ClipProps } from '../props';
import { theme } from '../theme';

/** „Versuri pe ecran”: hook-ul apare cuvânt cu cuvânt, pe beat-uri, ca versurile de karaoke. */
export const VersuriPeEcran: React.FC<ClipProps> = ({ audioUrl, videoUrl, hookText, caption, durationSec, beats, credit }) => {
  const { fps } = useVideoConfig();
  const audioSrc = resolveSrc(audioUrl);
  const { audio, beatFrame } = useClipAudio(audioSrc);

  const times = useMemo(() => {
    if (beatFrame === null) return null;
    const words = hookText.trim().split(/\s+/).filter(Boolean).length;
    // Fără beat-uri de la worker, pornim de la primul beat găsit în audio.
    const known = beats && beats.length > 0 ? beats : [beatFrame / fps];
    return wordTimes(words, known, durationSec);
  }, [beatFrame, beats, hookText, durationSec, fps]);

  const captionStart = times && times.length > 0 ? Math.round(times[times.length - 1] * fps) + 12 : 0;

  return (
    <AbsoluteFill style={{ backgroundColor: theme.color.backdrop }}>
      <Footage src={videoUrl} />
      <Audio src={audioSrc} />
      {times ? <WordsText text={hookText} times={times} /> : null}
      {times ? <Caption text={caption} audio={audio} startFrame={captionStart} /> : null}
      <Credit text={credit} />
    </AbsoluteFill>
  );
};
