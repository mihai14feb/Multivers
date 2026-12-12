from __future__ import annotations

import json
import logging
import os
import re
from collections.abc import Sequence
from typing import Literal

from multivers_contracts import VariantType
from pydantic import BaseModel

log = logging.getLogger("multivers.radar.classify")

MODEL = "claude-haiku-5-5"
BATCH = 40
OTHER = "altceva"

SYSTEM = """Primești titlul unei piese și o listă de videouri YouTube găsite când am căutat-o. Pentru fiecare video spui ce fel de variantă neoficială a piesei este, după titlu și descriere:
- sped_up: accelerată, inclusiv nightcore;
- slowed_reverb: încetinită și/sau cu reverb;
- bass_boost: cu bas amplificat;
- acapella: doar vocea;
- karaoke: instrumental sau cu versuri de cântat;
- mashup: amestecată cu altă piesă;
- original: piesa neschimbată, reurcată;
- altceva: altă piesă, cover cântat de altcineva, reacție, tutorial, 8D sau orice nu e una dintre variantele de mai sus.
Răspunzi pentru fiecare index primit."""

Label = Literal["sped_up", "slowed_reverb", "bass_boost", "acapella", "karaoke", "mashup", "original", "altceva"]


class Item(BaseModel):
    index: int
    variant_type: Label


class Answer(BaseModel):
    items: list[Item]


RULES: tuple[tuple[str, VariantType], ...] = (
    (r"karaoke|instrumental", VariantType.karaoke),
    (r"acap+el+a|vocals? only", VariantType.acapella),
    (r"mash-?up", VariantType.mashup),
    (r"sped[\s-]?up|speed[\s-]?up|nightcore", VariantType.sped_up),
    (r"slow|reverb", VariantType.slowed_reverb),
    (r"bass[\s-]?boost", VariantType.bass_boost),
)


def by_rules(title: str, description: str = "") -> VariantType | None:
    for text in (title, description):
        for pattern, vtype in RULES:
            if re.search(pattern, text, re.IGNORECASE):
                return vtype
    return None


def to_type(label: str) -> VariantType | None:
    return None if label == OTHER else VariantType(label)


def prompt(song: str, videos: Sequence[tuple[str, str]], offset: int) -> str:
    rows = [{"index": offset + i, "titlu": t, "descriere": d[:500]} for i, (t, d) in enumerate(videos)]
    return f"Piesa: „{song}”.\nVideouri:\n" + "\n".join(json.dumps(r, ensure_ascii=False) for r in rows)


class Classifier:
    def __init__(self, client=None, api_key: str | None = None, model: str = MODEL):
        self.model = model
        self.client = client
        key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        if client is None and key:
            import anthropic

            self.client = anthropic.Anthropic(api_key=key, timeout=60)

    def classify(self, song: str, videos: Sequence[tuple[str, str]]) -> list[VariantType | None]:
        out = [by_rules(t, d) for t, d in videos]
        if self.client is None:
            return out
        for start in range(0, len(videos), BATCH):
            try:
                resp = self.client.messages.parse(
                    model=self.model,
                    max_tokens=8000,
                    system=SYSTEM,
                    messages=[{"role": "user", "content": prompt(song, videos[start : start + BATCH], start)}],
                    output_format=Answer,
                )
            except Exception as exc:
                log.warning("Claude n-a răspuns (%s); rămân regulile după cuvinte.", exc)
                continue
            if resp.stop_reason == "refusal" or resp.parsed_output is None:
                continue
            for item in resp.parsed_output.items:
                if start <= item.index < min(start + BATCH, len(videos)):
                    out[item.index] = to_type(item.variant_type)
        return out
