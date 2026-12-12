import React, { useMemo } from 'react';
import { AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig } from 'remotion';
import { measureText } from '@remotion/layout-utils';
import { fitText, type Measure } from '../lib/fit-text';
import { useFontReady } from '../lib/use-font';
import { currentWord } from '../lib/word-times';
import { HOOK_ZONE } from '../safe-zones';
import { theme } from '../theme';

const { hook, font, color } = theme;

const measureBox: Measure = (text, fontSize) =>
  measureText({ text, fontFamily: font.family, fontSize, fontWeight: font.weight }).width + 2 * hook.padX * fontSize;

type Props = {
  text: string;
  /** Secunda la care apare fiecare cuvânt (lib/word-times). */
  times: readonly number[];
};

/** Hook-ul afișat cuvânt cu cuvânt: cel curent e alb, cele spuse rămân stinse, iar la final se aprind toate. */
export const WordsText: React.FC<Props> = ({ text, times }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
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
  if (!fit || times.length === 0) return null;

  const now = frame / fps;
  const active = currentWord(times, now);
  if (active < 0) return null;

  const last = times[times.length - 1];
  const step = times.length > 1 ? times[1] - times[0] : 0.5;
  // După ultimul cuvânt, tot hook-ul se aprinde și rămâne de citit.
  const finale = interpolate(now, [last + step, last + step + 0.25], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

  const size = fit.fontSize;
  const padY = hook.padY * size;
  let index = 0;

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
        }}
      >
        {fit.lines.map((line, li) => {
          const words = line.split(' ');
          const first = index;
          const lineStart = times[first];
          const boxIn = interpolate(now - lineStart, [0, 0.1], [0, 1], {
            extrapolateLeft: 'clamp',
            extrapolateRight: 'clamp',
          });
          const row = (
            <div
              key={li}
              style={{
                marginTop: li === 0 ? 0 : -2 * padY,
                padding: `${padY}px ${hook.padX * size}px`,
                borderRadius: hook.radius * size,
                background: color.box,
                opacity: boxIn,
                fontFamily: font.family,
                fontWeight: font.weight,
                fontSize: size,
                lineHeight: hook.lineHeight,
                whiteSpace: 'nowrap',
                color: color.text,
              }}
            >
              {words.map((word, wi) => {
                const i = first + wi;
                const since = now - times[i];
                const shown = since >= 0;
                const pop = interpolate(since, [0, 0.07, 0.2], [0.82, 1.12, 1], {
                  extrapolateLeft: 'clamp',
                  extrapolateRight: 'clamp',
                  easing: Easing.out(Easing.cubic),
                });
                const said = i < active ? hook.saidOpacity + (1 - hook.saidOpacity) * finale : 1;
                return (
                  <span
                    key={wi}
                    style={{
                      display: 'inline-block',
                      marginRight: wi < words.length - 1 ? '0.26em' : 0,
                      opacity: shown ? said : 0,
                      transform: `scale(${shown ? pop : 1})`,
                    }}
                  >
                    {word}
                  </span>
                );
              })}
            </div>
          );
          index += words.length;
          return row;
        })}
      </div>
    </AbsoluteFill>
  );
};
