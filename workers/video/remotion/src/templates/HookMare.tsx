import React from 'react';
import { AbsoluteFill, Audio } from 'remotion';
import { Caption } from '../components/Caption';
import { Credit } from '../components/Credit';
import { Footage } from '../components/Footage';
import { HookText } from '../components/HookText';
import { useClipAudio } from '../lib/use-clip-audio';
import { resolveSrc, type ClipProps } from '../props';
import { theme } from '../theme';

/** Șablonul „Hook mare”: clipul artistului, varianta pe fundal și hook-ul mare care sare pe primul beat. */
export const HookMare: React.FC<ClipProps> = ({ audioUrl, videoUrl, hookText, caption, credit }) => {
  const audioSrc = resolveSrc(audioUrl);
  const { audio, beatFrame } = useClipAudio(audioSrc);

  return (
    <AbsoluteFill style={{ backgroundColor: theme.color.backdrop }}>
      <Footage src={videoUrl} />
      <Audio src={audioSrc} />
      {beatFrame !== null ? <HookText text={hookText} beatFrame={beatFrame} /> : null}
      {beatFrame !== null ? (
        <Caption text={caption} audio={audio} startFrame={beatFrame + 9 + theme.caption.delayAfterHook} />
      ) : null}
      <Credit text={credit} />
    </AbsoluteFill>
  );
};
