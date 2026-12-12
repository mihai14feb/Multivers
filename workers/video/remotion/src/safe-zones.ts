// Zonele sigure TikTok / Reels pentru 1080 × 1920 (docs/echipa/andrei.md).
// Nimic important în primele 9 % de sus, în ultimele 24 % de jos
// și în coloana de butoane din dreapta (15 % din lățime, între 40 % și 74 % din înălțime).

export const WIDTH = 1080;
export const HEIGHT = 1920;
export const FPS = 30;

export type Rect = { x: number; y: number; width: number; height: number };

export const SAFE_RATIOS = {
  top: 0.09,
  bottom: 0.24,
  buttonsWidth: 0.15,
  buttonsFrom: 0.4,
  buttonsTo: 0.74,
} as const;

/** Zonele interzise, în pixeli. */
export const BLOCKED: Record<'top' | 'bottom' | 'buttons', Rect> = {
  top: { x: 0, y: 0, width: WIDTH, height: Math.round(HEIGHT * SAFE_RATIOS.top) },
  bottom: {
    x: 0,
    y: Math.round(HEIGHT * (1 - SAFE_RATIOS.bottom)),
    width: WIDTH,
    height: Math.round(HEIGHT * SAFE_RATIOS.bottom),
  },
  buttons: {
    x: Math.round(WIDTH * (1 - SAFE_RATIOS.buttonsWidth)),
    y: Math.round(HEIGHT * SAFE_RATIOS.buttonsFrom),
    width: Math.round(WIDTH * SAFE_RATIOS.buttonsWidth),
    height: Math.round(HEIGHT * (SAFE_RATIOS.buttonsTo - SAFE_RATIOS.buttonsFrom)),
  },
};

/** Marginea laterală pe care o păstrăm în plus, ca textul să nu atingă marginea ecranului. */
export const SIDE_MARGIN = 64;

/** Zona pentru hook: sub banda de sus și deasupra coloanei de butoane, pe toată lățimea utilă. */
export const HOOK_ZONE: Rect = {
  x: SIDE_MARGIN,
  y: BLOCKED.top.height + 48,
  width: WIDTH - 2 * SIDE_MARGIN,
  height: BLOCKED.buttons.y - BLOCKED.top.height - 48 - 32,
};

/** Zona pentru caption: deasupra benzii de jos, la stânga coloanei de butoane. */
export const CAPTION_ZONE: Rect = {
  x: SIDE_MARGIN,
  y: BLOCKED.buttons.y + 32,
  width: BLOCKED.buttons.x - SIDE_MARGIN - 32,
  height: BLOCKED.bottom.y - BLOCKED.buttons.y - 64,
};

/** Autorul filmării de stoc: un rând mic sub caption, deasupra benzii de jos. */
export const CREDIT_ZONE: Rect = {
  x: SIDE_MARGIN,
  y: CAPTION_ZONE.y + CAPTION_ZONE.height + 4,
  width: CAPTION_ZONE.width,
  height: 26,
};

/** „Reacție”: cadrul filmării, portret 4:5, sub banda de sus. */
export const REACTION_VIDEO: Rect = { x: 195, y: BLOCKED.top.height + 48, width: 560, height: 700 };

/** „Reacție”: hook-ul ca replică, sub filmare, la stânga coloanei de butoane și deasupra caption-ului. */
export const REACTION_HOOK: Rect = {
  x: SIDE_MARGIN,
  y: REACTION_VIDEO.y + REACTION_VIDEO.height + 40,
  width: BLOCKED.buttons.x - SIDE_MARGIN - 32,
  height: 220,
};

export const intersects = (a: Rect, b: Rect): boolean =>
  a.x < b.x + b.width && a.x + a.width > b.x && a.y < b.y + b.height && a.y + a.height > b.y;

/** Adevărat dacă dreptunghiul e pe ecran și nu atinge nicio zonă interzisă. */
export const isSafe = (r: Rect): boolean =>
  r.x >= 0 &&
  r.y >= 0 &&
  r.x + r.width <= WIDTH &&
  r.y + r.height <= HEIGHT &&
  !Object.values(BLOCKED).some((b) => intersects(r, b));
