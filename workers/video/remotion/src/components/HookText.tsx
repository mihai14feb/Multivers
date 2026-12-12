import React, { useMemo } from 'react';
import { AbsoluteFill, Easing, interpolate, useCurrentFrame } from 'remotion';
import { measureText } from '@remotion/layout-utils';
import { fitText, type Measure } from '../lib/fit-text';
import { useFontReady } from '../lib/use-font';
import { HOOK_ZONE } from '../safe-zones';
import { theme } from '../theme';

const { hook, font, color } = theme;

/** Lățimea unei casete: textul plus spațiul din stânga și din dreapta. */
const measureBox: Measure = (text, fontSize) =>
  measureText({ text, fontFamily: font.family, fontSize, fontWeight: font.weight }).width + 2 * hook.padX * fontSize;

type Props = {
  text: string;
  /** Cadrul primului beat: aici „sare” textul. */
  beatFrame: number;
};

/** Hook-ul mare, în casete închise pe rânduri, cu „pop” pe primul beat. */
export const HookText: React.FC<Props> = ({ text, beatFrame }) => {
  const frame = useCurrentFrame();
  const fontReady = useFontReady();

  const fit = useMemo(
    () =>
      fontReady
        ? fitText(text, measureBox, {
            maxWidth: HOOK_ZONE.width,
            maxHeight: HOOK_ZONE.height,
            maxLines: hook.maxLines,
            lineHeight: hook.lineHeight,
            sizes: hook.sizes,
          })
        : null,
    [fontReady, text],
  );

  const local = frame - beatFrame;
  if (!fit || local < 0) return null;

  // Pop: 70 % → 110 % în 0,1 s, apoi se așază la 100 % la 0,3 s.
  const scale = interpolate(local, [0, 3, 9], [0.7, 1.1, 1], {
    extrapolateRight: 'clamp',
    easing: Easing.out(Easing.cubic),
  });
  const opacity = interpolate(local, [0, 2], [0, 1], { extrapolateRight: 'clamp' });

  const size = fit.fontSize;
  const padY = hook.padY * size;

  return (
    <AbsoluteFill style={{ pointerEvents: 'none' }}>
      <div
        style={{
          position: 'absolute',
          left: HOOK_ZONE.x,
          top: HOOK_ZONE.y,
          width: HOOK_ZONE.width,
          height: HOOK_ZONE.height,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          transform: `scale(${scale})`,
          opacity,
        }}
      >
        {fit.lines.map((line, i) => (
          <div
            key={i}
            style={{
              marginTop: i === 0 ? 0 : -2 * padY,
              padding: `${padY}px ${hook.padX * size}px`,
              borderRadius: hook.radius * size,
              background: color.box,
              color: color.text,
              fontFamily: font.family,
              fontWeight: font.weight,
              fontSize: size,
              lineHeight: hook.lineHeight,
              whiteSpace: 'nowrap',
              textAlign: 'center',
            }}
          >
            {line}
          </div>
        ))}
      </div>
    </AbsoluteFill>
  );
};
