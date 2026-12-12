import React from 'react';
import { theme } from '../theme';

const { tag, font, color, hook } = theme;

/** Etichetă mică, cu punct chihlimbariu: numele variantei sau „original”. */
export const Tag: React.FC<{ text: string }> = ({ text }) => (
  <div
    style={{
      display: 'inline-flex',
      alignItems: 'center',
      gap: 14,
      padding: `${hook.padY * tag.fontSize + 6}px ${hook.padX * tag.fontSize + 8}px`,
      borderRadius: 999,
      background: color.box,
      color: color.text,
      fontFamily: font.family,
      fontWeight: font.weight,
      fontSize: tag.fontSize,
      lineHeight: 1.1,
    }}
  >
    <span style={{ width: tag.dot, height: tag.dot, borderRadius: tag.dot, background: color.accent }} />
    {text}
  </div>
);
