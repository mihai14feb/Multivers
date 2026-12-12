import React from 'react';
import { AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig } from 'remotion';
import { visualizeAudio, type MediaUtilsAudioData } from '@remotion/media-utils';
import { splitCaption } from '../lib/split-caption';
import { Tag } from './Tag';
import { CAPTION_ZONE, HEIGHT } from '../safe-zones';
import { theme } from '../theme';

const { caption, font, color } = theme;
const { bars } = caption;

// Benzile de frecvență urmărite de fiecare bară: bas, corp, voce, strălucire.
// Frecvențele înalte au mai puțină energie, așa că primesc o amplificare mai mare.
const BANDS = [1, 3, 6, 11] as const;
const GAINS = [5, 9, 16, 28] as const;

const Equalizer: React.FC<{ audio: MediaUtilsAudioData | null; grow: number }> = ({ audio, grow }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const spectrum = audio ? visualizeAudio({ fps, frame, audioData: audio, numberOfSamples: 32, smoothing: true }) : [];

  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: bars.gap, height: bars.maxHeight, flexShrink: 0 }}>
      {BANDS.slice(0, bars.count).map((band, i) => {
        // Spectrul e mic în valori absolute; rădăcina îl face vizibil fără să sature barele.
        const level = Math.min(1, Math.sqrt((spectrum[band] ?? 0) * GAINS[i]));
        const h = bars.minHeight + (bars.maxHeight - bars.minHeight) * level;
        return (
          <div
            key={i}
            style={{
              width: bars.width,
              height: h * grow,
              borderRadius: bars.width,
              background: color.accent,
            }}
          />
        );
      })}
    </div>
  );
};

type Props = {
  text: string;
  audio: MediaUtilsAudioData | null;
  /** Cadrul de la care intră: imediat după pop-ul hook-ului. */
  startFrame: number;
  /** Etichetă mică deasupra casetei (de exemplu numele variantei). */
  tag?: string;
};

/** Caption-ul (clip.caption_cta), jos în stânga, pe tot clipul, cu barele care urmăresc muzica. */
export const Caption: React.FC<Props> = ({ text, audio, startFrame, tag }) => {
  const frame = useCurrentFrame();
  const local = frame - startFrame;
  if (!text || local < 0) return null;

  const t = interpolate(local, [0, 12], [0, 1], { extrapolateRight: 'clamp', easing: Easing.out(Easing.cubic) });
  const grow = interpolate(local, [4, 16], [0, 1], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' });
  const { primary, secondary } = splitCaption(text);
  const [pt, pr, pb, pl] = caption.padding;

  return (
    <AbsoluteFill style={{ pointerEvents: 'none' }}>
      <div
        style={{
          position: 'absolute',
          left: CAPTION_ZONE.x,
          bottom: HEIGHT - (CAPTION_ZONE.y + CAPTION_ZONE.height),
          maxWidth: CAPTION_ZONE.width,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'flex-start',
          gap: 16,
          opacity: t,
          transform: `translateY(${(1 - t) * 28}px)`,
        }}
      >
        {tag ? <Tag text={tag} /> : null}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: 24,
          padding: `${pt}px ${pr}px ${pb}px ${pl}px`,
          borderRadius: caption.radius,
          background: color.glass,
          border: `1.5px solid ${color.glassEdge}`,
          boxShadow: `0 18px 48px ${color.glassShadow}`,
        }}
      >
        <Equalizer audio={audio} grow={grow} />
        <div style={{ display: 'flex', flexDirection: 'column', gap: 4, color: color.text, fontFamily: font.family }}>
          <div style={{ fontSize: caption.fontSize, fontWeight: font.weight, lineHeight: caption.lineHeight }}>
            {primary}
          </div>
          {secondary ? (
            <div
              style={{
                fontSize: caption.secondarySize,
                fontWeight: font.weightLight,
                lineHeight: caption.lineHeight,
                opacity: caption.secondaryOpacity,
              }}
            >
              {secondary}
            </div>
          ) : null}
        </div>
      </div>
      </div>
    </AbsoluteFill>
  );
};
