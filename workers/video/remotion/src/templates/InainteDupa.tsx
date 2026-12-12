import React from 'react';
import { AbsoluteFill, Audio, Sequence, interpolate, useCurrentFrame, useVideoConfig } from 'remotion';
import { Caption } from '../components/Caption';
import { Credit } from '../components/Credit';
import { Footage } from '../components/Footage';
import { HookText } from '../components/HookText';
import { useClipAudio } from '../lib/use-clip-audio';
import { resolveSrc, type ClipProps } from '../props';
import { theme } from '../theme';
import { HookMare } from './HookMare';

const { beforeAfter, color } = theme;

/** Partea „după”: varianta, cu hook-ul care sare chiar la tăietură. Cadrele sunt numărate de la tăietură. */
const After: React.FC<{ audioSrc: string; hookText: string; caption: string; tag?: string }> = ({
  audioSrc,
  hookText,
  caption,
  tag,
}) => {
  const { audio } = useClipAudio(audioSrc);
  return (
    <>
      <Audio src={audioSrc} />
      <HookText text={hookText} beatFrame={0} />
      <Caption text={caption} audio={audio} startFrame={19} tag={tag} />
    </>
  );
};

/** Partea „înainte”: originalul, cu eticheta lui mare. */
const Before: React.FC<{ audioSrc: string; label: string }> = ({ audioSrc, label }) => {
  const { beatFrame } = useClipAudio(audioSrc);
  return (
    <>
      <Audio src={audioSrc} />
      {beatFrame !== null ? <HookText text={label} beatFrame={beatFrame} /> : null}
    </>
  );
};

/** „Înainte / după”: câteva secunde din original, apoi tăietură pe beat la variantă. */
export const InainteDupa: React.FC<ClipProps> = (props) => {
  const { audioUrl, videoUrl, hookText, caption, beforeAudioUrl, splitSec, beforeLabel, afterLabel, credit } = props;
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Fără audio-ul original nu există „înainte”: clipul iese ca „Hook mare”.
  if (!beforeAudioUrl || !splitSec || splitSec <= 0) return <HookMare {...props} />;

  const split = Math.round(splitSec * fps);
  const isBefore = frame < split;
  const flash = interpolate(frame - split, [0, beforeAfter.flashFrames], [0.55, 0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

  return (
    <AbsoluteFill style={{ backgroundColor: color.backdrop }}>
      <Footage src={videoUrl} style={isBefore ? { filter: beforeAfter.beforeFilter } : undefined} />
      <Sequence durationInFrames={split} layout="none">
        <Before audioSrc={resolveSrc(beforeAudioUrl)} label={beforeLabel || 'original'} />
      </Sequence>
      <Sequence from={split} layout="none">
        <After audioSrc={resolveSrc(audioUrl)} hookText={hookText} caption={caption} tag={afterLabel} />
      </Sequence>
      {frame >= split && flash > 0 ? <AbsoluteFill style={{ backgroundColor: color.flash, opacity: flash }} /> : null}
      <Credit text={credit} />
    </AbsoluteFill>
  );
};
