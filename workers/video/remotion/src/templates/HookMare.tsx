import React, { useMemo } from 'react';
import { AbsoluteFill, Audio, OffthreadVideo, useVideoConfig } from 'remotion';
import { useAudioData } from '@remotion/media-utils';
import { Caption } from '../components/Caption';
import { HookText } from '../components/HookText';
import { SafeZonesOverlay } from '../components/SafeZonesOverlay';
import { firstBeatFrame } from '../lib/first-beat';
import { resolveSrc, type ClipProps } from '../props';
import { theme } from '../theme';

/** Șablonul „Hook mare”: clipul artistului, varianta pe fundal și hook-ul mare care sare pe primul beat. */
export const HookMare: React.FC<ClipProps> = ({ audioUrl, videoUrl, hookText, caption }) => {
  const { fps } = useVideoConfig();
  const audioSrc = resolveSrc(audioUrl);
  const audio = useAudioData(audioSrc);

  const beatFrame = useMemo(
    () => (audio ? firstBeatFrame(audio.channelWaveforms[0], audio.sampleRate, fps) : null),
    [audio, fps],
  );

  return (
    <AbsoluteFill style={{ backgroundColor: theme.color.backdrop }}>
      {videoUrl ? (
        <OffthreadVideo
          src={resolveSrc(videoUrl)}
          muted
          style={{ width: '100%', height: '100%', objectFit: 'cover' }}
        />
      ) : null}
      <Audio src={audioSrc} />
      {beatFrame !== null ? <HookText text={hookText} beatFrame={beatFrame} /> : null}
      {beatFrame !== null ? (
        <Caption text={caption} audio={audio} startFrame={beatFrame + 9 + theme.caption.delayAfterHook} />
      ) : null}
    </AbsoluteFill>
  );
};

/** Același șablon, cu zonele sigure desenate peste. Doar pentru verificare. */
export const HookMareZone: React.FC<ClipProps> = (props) => (
  <AbsoluteFill>
    <HookMare {...props} />
    <SafeZonesOverlay />
  </AbsoluteFill>
);
