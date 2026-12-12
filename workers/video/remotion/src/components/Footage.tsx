import React from 'react';
import { OffthreadVideo } from 'remotion';
import { resolveSrc } from '../props';

/** Filmarea artistului, fără sunet, care umple cadrul părintelui. Fără filmare nu desenează nimic. */
export const Footage: React.FC<{ src: string; style?: React.CSSProperties }> = ({ src, style }) =>
  src ? (
    <OffthreadVideo src={resolveSrc(src)} muted style={{ width: '100%', height: '100%', objectFit: 'cover', ...style }} />
  ) : null;
