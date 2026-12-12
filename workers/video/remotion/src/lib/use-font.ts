import { useEffect, useState } from 'react';
import { cancelRender, continueRender, delayRender } from 'remotion';
import { theme } from '../theme';

// Literele românești cer subsetul latin-ext; le cerem explicit, ca randarea să aștepte ambele fișiere.
const SAMPLE = 'AaĂăÂâÎîȘșȚț';

/** Ține randarea pe loc până se încarcă fontul, ca măsurătorile textului să fie corecte. */
export const useFontReady = (): boolean => {
  const [handle] = useState(() => delayRender('Încarc fontul TikTok Sans'));
  const [ready, setReady] = useState(false);

  useEffect(() => {
    const { family, weight, weightLight } = theme.font;
    Promise.all([
      document.fonts.load(`${weight} 100px "${family}"`, SAMPLE),
      document.fonts.load(`${weightLight} 100px "${family}"`, SAMPLE),
    ])
      .then(() => {
        setReady(true);
        continueRender(handle);
      })
      .catch((err: unknown) => cancelRender(err));
  }, [handle]);

  return ready;
};
