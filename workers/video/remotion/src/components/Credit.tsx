import React from 'react';
import { AbsoluteFill } from 'remotion';
import { CREDIT_ZONE } from '../safe-zones';
import { theme } from '../theme';

const { credit, font, color } = theme;

/** Autorul filmării de stoc, mic, sub caption. Pe tot clipul, fără animație: e o mențiune, nu un mesaj. */
export const Credit: React.FC<{ text?: string }> = ({ text }) =>
  text ? (
    <AbsoluteFill style={{ pointerEvents: 'none' }}>
      <div
        style={{
          position: 'absolute',
          left: CREDIT_ZONE.x,
          top: CREDIT_ZONE.y,
          maxWidth: CREDIT_ZONE.width,
          height: CREDIT_ZONE.height,
          overflow: 'hidden',
          whiteSpace: 'nowrap',
          textOverflow: 'ellipsis',
          fontFamily: font.family,
          fontWeight: font.weightLight,
          fontSize: credit.fontSize,
          lineHeight: `${CREDIT_ZONE.height}px`,
          color: color.text,
          opacity: credit.opacity,
          textShadow: `0 1px 6px ${color.glassShadow}`,
        }}
      >
        {text}
      </div>
    </AbsoluteFill>
  ) : null;
