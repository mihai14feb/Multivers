import type { Lang, TemplateStyle, VariantType } from "./types";

export interface Copy {
  caption: string;
  template: TemplateStyle;
  hooks: Record<Lang, string>[];
}

export const DEFAULT_COPY: Copy = {
  caption: "varianta slowed e aici · link în bio",
  template: "hook_mare",
  hooks: [
    { ro: "când pui piesa pe repeat la 3 noaptea", en: "when it's 3am and this is on repeat", es: "cuando son las 3am y esto suena en bucle" },
    { ro: "autostradă goală, geamul întredeschis", en: "empty highway, window cracked open", es: "autopista vacía, ventana entreabierta" },
  ],
};

/** Textele de rezervă din `apps/api/app/services/claude.py`, plus câte unul în plus, ca „Alt hook” să aibă ce schimba. */
export const COPY: Partial<Record<VariantType, Copy>> = {
  slowed_reverb: DEFAULT_COPY,
  sped_up: {
    caption: "sped up, cum ați cerut · link în bio",
    template: "versuri_pe_ecran",
    hooks: [
      { ro: "pentru drumul spre mare cu geamurile jos", en: "for the drive with the windows down", es: "para el camino con las ventanas abajo" },
      { ro: "15 secunde și ai chef de plecat", en: "15 seconds and you want to leave town", es: "15 segundos y ya quieres irte" },
    ],
  },
  bass_boost: {
    caption: "bass boosted, varianta oficială · link în bio",
    template: "hook_mare",
    hooks: [
      { ro: "dă-l tare până tremură mașina", en: "turn it up until the car shakes", es: "súbele hasta que tiemble el coche" },
      { ro: "vecinii încă nu știu piesa. încă.", en: "the neighbours don't know it. yet.", es: "los vecinos aún no la conocen. aún." },
    ],
  },
  acapella: {
    caption: "acapella oficială · link în bio",
    template: "inainte_dupa",
    hooks: [
      { ro: "doar vocea. fără beat.", en: "just the voice. no beat.", es: "solo la voz. sin beat." },
      { ro: "ia vocea și fă-ți propriul beat", en: "take the vocal, make your own beat", es: "coge la voz y haz tu propia base" },
    ],
  },
  karaoke: {
    caption: "karaoke oficial, cu versuri · link în bio",
    template: "versuri_pe_ecran",
    hooks: [
      { ro: "acum e rândul tău să cânți", en: "your turn to sing it", es: "ahora te toca cantar" },
      { ro: "știi toate versurile? dovedește.", en: "know every word? prove it.", es: "¿te sabes la letra? demuéstralo." },
    ],
  },
};
