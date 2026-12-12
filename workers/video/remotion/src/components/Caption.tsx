import React from 'react';
import { AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig } from 'remotion';
import { CAPTION_ZONE, HEIGHT } from '../safe-zones';
import { theme } from '../theme';

const { caption, font, color, hook } = theme;

/** Caption-ul (clip.caption_cta), mic, jos în stânga, în ultimele secunde ale clipului. */
export const Caption: React.FC<{ text: string }> = ({ text }) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const start = Math.max(0, durationInFrames - Math.round(caption.showLastSec * fps));
  const local = frame - start;
  if (!text || local < 0) return null;

  const t = interpolate(local, [0, 8], [0, 1], { extrapolateRight: 'clamp', easing: Easing.out(Easing.cubic) });
  const size = caption.fontSize;

  return (
    <AbsoluteFill style={{ pointerEvents: 'none' }}>
      <div
        style={{
          position: 'absolute',
          left: CAPTION_ZONE.x,
          bottom: HEIGHT - (CAPTION_ZONE.y + CAPTION_ZONE.height),
          maxWidth: CAPTION_ZONE.width,
          padding: `${hook.padY * size}px ${hook.padX * size}px`,
          borderRadius: hook.radius * size,
          background: color.box,
          color: color.text,
          fontFamily: font.family,
          fontWeight: font.weight,
          fontSize: size,
          lineHeight: caption.lineHeight,
          opacity: t,
          transform: `translateY(${(1 - t) * 24}px)`,
        }}
      >
        {text}
      </div>
    </AbsoluteFill>
  );
};
