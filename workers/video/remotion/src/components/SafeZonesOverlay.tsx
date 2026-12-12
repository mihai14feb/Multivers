import React from 'react';
import { AbsoluteFill } from 'remotion';
import { BLOCKED, CAPTION_ZONE, HOOK_ZONE, type Rect } from '../safe-zones';
import { theme } from '../theme';

const box = (r: Rect): React.CSSProperties => ({
  position: 'absolute',
  left: r.x,
  top: r.y,
  width: r.width,
  height: r.height,
});

/** Desenează zonele interzise (portocaliu) și zonele pentru text (contur albastru). Doar pentru previzualizare. */
export const SafeZonesOverlay: React.FC = () => (
  <AbsoluteFill style={{ pointerEvents: 'none' }}>
    {Object.entries(BLOCKED).map(([name, r]) => (
      <div
        key={name}
        style={{
          ...box(r),
          background: theme.color.zoneFill,
          outline: `3px dashed ${theme.color.zoneLine}`,
          outlineOffset: -3,
        }}
      />
    ))}
    {[HOOK_ZONE, CAPTION_ZONE].map((r, i) => (
      <div key={i} style={{ ...box(r), outline: `3px solid ${theme.color.zoneSafeLine}`, outlineOffset: -3 }} />
    ))}
  </AbsoluteFill>
);
