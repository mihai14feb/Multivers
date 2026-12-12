"""Textele clipurilor, scrise de Claude: hook-ul pe limbi, descrierea și șablonul.

Un singur apel pentru toate variantele unei piese, cu răspuns JSON forțat printr-un tool.
Fără cheie sau dacă apelul eșuează, folosește texte de rezervă: demo-ul nu se oprește.
"""

import logging

from multivers_contracts import ClipCopy, Hook, Lang, TemplateStyle, Track, VariantType

log = logging.getLogger("multivers.claude")

SYSTEM = """Scrii textele pentru clipuri scurte, verticale (TikTok, Reels, Shorts), care lansează variantele oficiale ale unei piese românești: sped up, slowed + reverb, bass boost, acapella, karaoke, mashup.

Hook-ul e textul mare de pe ecran din prima secundă. Trebuie să oprească scroll-ul:
- un moment trăit, recognoscibil, la persoana a doua sau întâi: „când pui piesa pe repeat la 3 noaptea”;
- maximum 60 de caractere, de preferat sub 45;
- litere mici, ca scris de un om pe telefon; fără hashtag-uri, fără emoji, fără ghilimele;
- fără „oficial”, „nou”, „ascultă acum” sau alte formule de reclamă;
- în română cu diacritice corecte (ș, ț cu virgulă); în engleză și spaniolă, natural, nu tradus cuvânt cu cuvânt.

Descrierea (caption_cta) e o propoziție scurtă sub clip, care spune că varianta e oficială și unde e: „varianta slowed e aici · link în bio”.

Șablonul se alege după variantă:
- hook_mare: text mare sus, clipul curge (bun pentru slowed + reverb, bass boost);
- versuri_pe_ecran: versurile apar pe ritm (bun pentru sped up, karaoke);
- inainte_dupa: întâi originalul, apoi varianta (bun pentru acapella, mashup);
- reactie: clipul cuiva peste clipul artistului.

Răspunzi doar prin tool-ul scrie_clipuri, cu câte un element pentru fiecare variantă cerută."""

FALLBACK: dict[str, tuple[str, str, str, str, str]] = {
    # ro, en, es, caption, șablon
    "sped_up": ("pentru drumul spre mare cu geamurile jos", "for the drive with the windows down", "para el camino con las ventanas abajo",
                "sped up, cum ați cerut · link în bio", "versuri_pe_ecran"),
    "slowed_reverb": ("când pui piesa pe repeat la 3 noaptea", "when it's 3am and this is on repeat", "cuando son las 3am y esto suena en bucle",
                      "varianta slowed e aici · link în bio", "hook_mare"),
    "bass_boost": ("dă-l tare până tremură mașina", "turn it up until the car shakes", "súbele hasta que tiemble el coche",
                   "bass boosted, varianta oficială · link în bio", "hook_mare"),
    "acapella": ("doar vocea. fără beat.", "just the voice. no beat.", "solo la voz. sin beat.", "acapella oficială · link în bio", "inainte_dupa"),
    "karaoke": ("acum e rândul tău să cânți", "your turn to sing it", "ahora te toca cantar", "karaoke oficial, cu versuri · link în bio",
                "versuri_pe_ecran"),
    "mashup": ("două piese, un singur refren", "two songs, one chorus", "dos canciones, un solo estribillo", "mashup oficial · link în bio",
               "inainte_dupa"),
    "original": ("piesa care nu-ți iese din cap", "the song stuck in your head", "la canción que no sale de tu cabeza",
                 "piesa e aici · link în bio", "hook_mare"),
}
LANG_INDEX = {"ro": 0, "en": 1, "es": 2}


def fallback_copy(vtype: str, langs: list[str]) -> ClipCopy:
    row = FALLBACK.get(vtype, FALLBACK["original"])
    return ClipCopy(hooks=[Hook(lang=lang, text=row[LANG_INDEX[lang]]) for lang in langs], caption_cta=row[3], template_style=row[4])


def tool_schema(langs: list[str]) -> dict:
    return {
        "name": "scrie_clipuri",
        "description": "Textele pentru clipurile fiecărei variante.",
        "input_schema": {
            "type": "object",
            "properties": {
                "clipuri": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "variant_type": {"type": "string", "enum": [v.value for v in VariantType]},
                            "hooks": {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "properties": {"lang": {"type": "string", "enum": langs}, "text": {"type": "string", "maxLength": 60}},
                                    "required": ["lang", "text"],
                                },
                            },
                            "caption_cta": {"type": "string", "maxLength": 120},
                            "template_style": {"type": "string", "enum": [t.value for t in TemplateStyle]},
                        },
                        "required": ["variant_type", "hooks", "caption_cta", "template_style"],
                    },
                }
            },
            "required": ["clipuri"],
        },
    }


class CopyWriter:
    def __init__(self, api_key: str | None, model: str):
        self.model = model
        self.client = None
        if api_key:
            import anthropic

            self.client = anthropic.Anthropic(api_key=api_key, timeout=45)

    def write(self, track: Track, variants: list[str], langs: list[str]) -> dict[str, ClipCopy]:
        langs = [Lang(lang).value for lang in langs] or ["ro"]
        out = {v: fallback_copy(v, langs) for v in variants}
        if self.client is None or not variants:
            return out
        try:
            msg = self.client.messages.create(
                model=self.model, max_tokens=1500, system=SYSTEM,
                tools=[tool_schema(langs)], tool_choice={"type": "tool", "name": "scrie_clipuri"},
                messages=[{"role": "user", "content": (
                    f"Piesa: „{track.title}” de {track.artist}"
                    + (f", {track.bpm:.0f} BPM, {track.key}" if track.bpm and track.key else "")
                    + f".\nVariante: {', '.join(variants)}.\nLimbi pentru hook: {', '.join(langs)}."
                )}],
            )
            block = next(b for b in msg.content if getattr(b, "type", "") == "tool_use")
            for item in block.input.get("clipuri", []):
                vtype = item.get("variant_type")
                if vtype not in out:
                    continue
                hooks = [h for h in item.get("hooks", []) if h.get("lang") in langs and 0 < len(h.get("text", "")) <= 60]
                if {h["lang"] for h in hooks} != set(langs):
                    continue  # lipsește o limbă: rămâne textul de rezervă
                out[vtype] = ClipCopy(hooks=[Hook(lang=h["lang"], text=h["text"]) for h in hooks],
                                      caption_cta=item["caption_cta"][:120], template_style=item["template_style"])
        except Exception as exc:
            log.warning("Claude n-a răspuns (%s); folosesc textele de rezervă.", exc)
        return out
