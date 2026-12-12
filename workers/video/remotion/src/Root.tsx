import React from 'react';
import { AbsoluteFill, Composition, type CalculateMetadataFunction } from 'remotion';
import { SafeZonesOverlay } from './components/SafeZonesOverlay';
import { durationInFrames, type ClipProps } from './props';
import { FPS, HEIGHT, WIDTH } from './safe-zones';
import { HookMare } from './templates/HookMare';
import { InainteDupa } from './templates/InainteDupa';
import { Reactie } from './templates/Reactie';
import { VersuriPeEcran } from './templates/VersuriPeEcran';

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

/** Șabloanele, după `clip.template_style` din contract. */
const TEMPLATES: Record<string, React.FC<ClipProps>> = {
  HookMare,
  VersuriPeEcran,
  InainteDupa,
  Reactie,
};

/** Același șablon, cu zonele sigure desenate peste. Doar pentru verificare. */
const withZones = (Template: React.FC<ClipProps>): React.FC<ClipProps> => {
  const Zoned: React.FC<ClipProps> = (props) => (
    <AbsoluteFill>
      <Template {...props} />
      <SafeZonesOverlay />
    </AbsoluteFill>
  );
  return Zoned;
};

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
    {Object.entries(TEMPLATES).map(([id, Template]) => (
      <React.Fragment key={id}>
        <Composition id={id} component={Template} {...common} />
        <Composition id={`${id}-Zone`} component={withZones(Template)} {...common} />
      </React.Fragment>
    ))}
  </>
);
