"""Textele clipurilor, scrise de Claude: hook-ul pe limbi, descrierea și șablonul.

Un singur apel pentru toate variantele unei piese, cu răspuns JSON pe schemă (structured outputs).
Fără cheie sau dacă apelul eșuează, folosește texte de rezervă: demo-ul nu se oprește.
"""

import json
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

Răspunzi cu un JSON care are, în „clipuri”, câte un element pentru fiecare variantă cerută și câte un hook pentru fiecare limbă cerută."""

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


def output_schema(langs: list[str]) -> dict:
    """Forma răspunsului (structured outputs). Lungimile nu se pot impune din schemă: le verificăm la citire."""
    hook = {
        "type": "object",
        "properties": {"lang": {"type": "string", "enum": langs},
                       "text": {"type": "string", "description": "Hook-ul, cel mult 60 de caractere."}},
        "required": ["lang", "text"],
        "additionalProperties": False,
    }
    clip = {
        "type": "object",
        "properties": {
            "variant_type": {"type": "string", "enum": [v.value for v in VariantType]},
            "hooks": {"type": "array", "items": hook, "description": "Câte un hook pentru fiecare limbă cerută."},
            "caption_cta": {"type": "string", "description": "Descrierea de sub clip, cel mult 120 de caractere."},
            "template_style": {"type": "string", "enum": [t.value for t in TemplateStyle]},
        },
        "required": ["variant_type", "hooks", "caption_cta", "template_style"],
        "additionalProperties": False,
    }
    return {"type": "object", "properties": {"clipuri": {"type": "array", "items": clip}},
            "required": ["clipuri"], "additionalProperties": False}


def parse_copies(data: dict, variants: list[str], langs: list[str]) -> dict[str, ClipCopy]:
    """Ce a scris Claude, verificat. O variantă cu o limbă lipsă sau un hook prea lung nu apare: rămâne textul de rezervă."""
    out: dict[str, ClipCopy] = {}
    styles = {t.value for t in TemplateStyle}
    for item in data.get("clipuri", []):
        vtype = str(item.get("variant_type", "")).lower()
        style = str(item.get("template_style", "")).lower()
        caption = str(item.get("caption_cta", "")).strip()
        if vtype not in variants or style not in styles or not caption:
            continue
        hooks = {}
        for h in item.get("hooks", []):
            lang, text = str(h.get("lang", "")).lower(), str(h.get("text", "")).strip()
            if lang in langs and 0 < len(text) <= 60:
                hooks.setdefault(lang, text)
        if set(hooks) != set(langs):
            continue
        out[vtype] = ClipCopy(hooks=[Hook(lang=lang, text=hooks[lang]) for lang in langs],
                              caption_cta=caption[:120], template_style=style)
    return out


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
            # claude-sonnet-5-5 nu acceptă tool_choice forțat; forma JSON vine din output_config.format
            msg = self.client.messages.create(
                model=self.model, max_tokens=4000, system=SYSTEM,
                output_config={"effort": "low", "format": {"type": "json_schema", "schema": output_schema(langs)}},
                messages=[{"role": "user", "content": (
                    f"Piesa: „{track.title}” de {track.artist}"
                    + (f", {track.bpm:.0f} BPM, {track.key}" if track.bpm and track.key else "")
                    + f".\nVariante: {', '.join(variants)}.\nLimbi pentru hook: {', '.join(langs)}."
                )}],
            )
            if msg.stop_reason not in ("end_turn", "stop_sequence"):
                raise ValueError(f"răspuns incomplet ({msg.stop_reason})")
            text = next(b.text for b in msg.content if getattr(b, "type", "") == "text")
            out.update(parse_copies(json.loads(text), variants, langs))
        except Exception as exc:
            log.warning("Claude n-a răspuns (%s); folosesc textele de rezervă.", exc)
        return out
