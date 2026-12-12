// Tokenii vizuali ai clipurilor. Toate culorile și fonturile din șabloane vin de aici.
// Când design system-ul Multivers din apps/web/styles e gata, valorile se aliniază cu el.

import '@fontsource/tiktok-sans/800.css';

export const theme = {
  font: {
    family: 'TikTok Sans',
    weight: 800,
  },
  color: {
    /** Alb-cald pentru textul hook-ului. */
    text: '#FFF6E9',
    /** Caseta închisă de sub text, ca în stilul nativ TikTok. */
    box: 'rgba(14, 11, 9, 0.84)',
    /** Fundalul de rezervă când lipsește clipul. */
    backdrop: '#0E0B09',
    /** Previzualizarea zonelor interzise (doar în compozițiile „-Zone”). */
    zoneFill: 'rgba(255, 170, 0, 0.28)',
    zoneLine: 'rgba(255, 170, 0, 0.9)',
    zoneSafeLine: 'rgba(120, 220, 255, 0.9)',
  },
  hook: {
    lineHeight: 1.18,
    /** Spațiul din casetă, ca fracție din corpul de literă. */
    padX: 0.32,
    padY: 0.1,
    radius: 0.2,
    maxLines: 4,
    /** Corpurile de literă încercate, de la mare la mic. */
    sizes: [112, 104, 96, 90, 84, 78, 72, 66, 60] as const,
  },
  caption: {
    fontSize: 46,
    lineHeight: 1.2,
    /** Cu câte secunde înainte de final apare caption-ul. */
    showLastSec: 4,
  },
} as const;
