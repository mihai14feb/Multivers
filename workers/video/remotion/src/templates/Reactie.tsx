import React from 'react';
import { AbsoluteFill, Audio, Easing, interpolate, useCurrentFrame } from 'remotion';
import { Caption } from '../components/Caption';
import { Credit } from '../components/Credit';
import { Footage } from '../components/Footage';
import { HookText } from '../components/HookText';
import { useClipAudio } from '../lib/use-clip-audio';
import { resolveSrc, type ClipProps } from '../props';
import { REACTION_HOOK, REACTION_VIDEO } from '../safe-zones';
import { theme } from '../theme';

const { reaction, color } = theme;

/** „Reacție”: filmarea într-un cadru mic, sus, iar hook-ul dedesubt, ca replica cuiva care ascultă. */
export const Reactie: React.FC<ClipProps> = ({ audioUrl, videoUrl, hookText, caption, credit }) => {
  const frame = useCurrentFrame();
  const audioSrc = resolveSrc(audioUrl);
  const { audio, beatFrame } = useClipAudio(audioSrc);

  const cardIn = interpolate(frame, [0, 10], [0, 1], { extrapolateRight: 'clamp', easing: Easing.out(Easing.cubic) });

  return (
    <AbsoluteFill style={{ backgroundColor: color.stage }}>
      <div
        style={{
          position: 'absolute',
          left: REACTION_VIDEO.x,
          top: REACTION_VIDEO.y,
          width: REACTION_VIDEO.width,
          height: REACTION_VIDEO.height,
          borderRadius: reaction.radius,
          overflow: 'hidden',
          background: color.box,
          border: `2px solid ${color.glassEdge}`,
          boxShadow: `0 24px 64px ${color.glassShadow}`,
          opacity: cardIn,
          transform: `scale(${0.94 + 0.06 * cardIn})`,
        }}
      >
        <Footage src={videoUrl} />
      </div>
      <Audio src={audioSrc} />
      {beatFrame !== null ? (
        <HookText
          text={hookText}
          beatFrame={beatFrame}
          zone={REACTION_HOOK}
          align="left"
          sizes={reaction.sizes}
          maxLines={reaction.maxLines}
        />
      ) : null}
      {beatFrame !== null ? <Caption text={caption} audio={audio} startFrame={beatFrame + 19} /> : null}
      <Credit text={credit} />
    </AbsoluteFill>
  );
};
