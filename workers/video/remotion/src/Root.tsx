import React from 'react';
import { Composition, type CalculateMetadataFunction } from 'remotion';
import { durationInFrames, type ClipProps } from './props';
import { FPS, HEIGHT, WIDTH } from './safe-zones';
import { HookMare, HookMareZone } from './templates/HookMare';

// Datele clipului clp_noapte_1 din packages/contracts/mocks, cu materialul de test local.
const demoProps: ClipProps = {
  audioUrl: 'noapte_slowed_test.wav',
  videoUrl: 'clip_artist_test.mp4',
  hookText: 'când pui piesa pe repeat la 3 noaptea',
  caption: 'varianta slowed e aici · link în bio',
  durationSec: 15,
  lang: 'ro',
};

const metadata: CalculateMetadataFunction<ClipProps> = ({ props }) => ({
  durationInFrames: durationInFrames(props.durationSec),
});

const common = {
  width: WIDTH,
  height: HEIGHT,
  fps: FPS,
  durationInFrames: durationInFrames(demoProps.durationSec),
  defaultProps: demoProps,
  calculateMetadata: metadata,
} as const;

export const Root: React.FC = () => (
  <>
    <Composition id="HookMare" component={HookMare} {...common} />
    <Composition id="HookMare-Zone" component={HookMareZone} {...common} />
  </>
);
