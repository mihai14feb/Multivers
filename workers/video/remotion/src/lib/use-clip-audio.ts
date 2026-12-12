import { useMemo } from 'react';
import { useVideoConfig } from 'remotion';
import { useAudioData, type MediaUtilsAudioData } from '@remotion/media-utils';
import { firstBeatFrame } from './first-beat';

/** Încarcă audio-ul clipului și găsește cadrul primului beat. `beatFrame` e null până se încarcă. */
export const useClipAudio = (src: string): { audio: MediaUtilsAudioData | null; beatFrame: number | null } => {
  const { fps } = useVideoConfig();
  const audio = useAudioData(src);
  const beatFrame = useMemo(
    () => (audio ? firstBeatFrame(audio.channelWaveforms[0], audio.sampleRate, fps) : null),
    [audio, fps],
  );
  return { audio, beatFrame };
};
