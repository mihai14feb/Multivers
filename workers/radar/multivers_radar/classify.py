from __future__ import annotations

import json
import logging
import os
import re
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from typing import Literal

from multivers_contracts import VariantType
from pydantic import BaseModel

log = logging.getLogger("multivers.radar.classify")

MODEL = "claude-haiku-5-5"
BATCH = 40
OTHER = "altceva"

SYSTEM = """Primești o piesă (titlu și artist) și o listă de videouri YouTube găsite când am căutat-o. Pentru fiecare video spui ce fel de variantă neoficială a ACESTEI înregistrări este, după titlu și descriere:
- sped_up: accelerată, inclusiv nightcore;
- slowed_reverb: încetinită și/sau cu reverb;
- bass_boost: cu bas amplificat;
- acapella: doar vocea;
- karaoke: instrumental, fără vocea principală („instrumental”, „karaoke”, „minus”, „backing track”);
- mashup: amestecată cu altă piesă;
- original: piesa neschimbată, cu vocea ei, reurcată de altcineva. Un video cu versuri pe ecran („lyrics”, „versuri”, „letra”, „traducere”, „tradução”, „текст”) e tot original, nu karaoke;
- altceva: orice altceva. În special:
  * altă piesă cu titlu asemănător, a altui artist (titlul videoului numește alt artist și nu pe al nostru);
  * un remix, bootleg sau edit făcut de alt producător („(X Remix)”), fără alt cuvânt de variantă: e altă înregistrare, de multe ori lansată oficial;
  * cover cântat de altcineva, interpretare live, reacție, tutorial, dans, 8D;
  * mixuri și compilații cu mai multe piese („mix”, „1 hour mix”, „best of”, „playlist”).
Un remix care e și modificat („(X Remix) bass boosted”, „remix slowed”) primește tipul modificării.
Dacă titlul nu numește niciun artist, dar numește piesa și un tip de variantă, e o variantă a piesei noastre.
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


MEMO_VERSION = "v3"  # se schimbă odată cu SYSTEM: răspunsurile ținute minte cu regulile vechi nu mai sunt bune


def prompt(song: str, videos: Sequence[tuple[str, str]], offset: int, artist: str = "") -> str:
    rows = [{"index": offset + i, "titlu": t, "descriere": d[:500]} for i, (t, d) in enumerate(videos)]
    who = f" de {artist}" if artist else ""
    return f"Piesa: „{song}”{who}.\nVideouri:\n" + "\n".join(json.dumps(r, ensure_ascii=False) for r in rows)


class Classifier:
    def __init__(self, client=None, api_key: str | None = None, model: str = MODEL):
        self.model = model
        self.client = client
        key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        if client is None and key:
            import anthropic

            self.client = anthropic.Anthropic(api_key=key, timeout=60)

    def classify(self, song: str, videos: Sequence[tuple[str, str]], memo: dict[str, str] | None = None,
                 artist: str = "") -> list[VariantType | None]:
        """Tipul fiecărui video. `memo` (titlu → etichetă) ține răspunsurile lui Claude între scanări: căutarea adâncă
        aduce sute de videouri, iar a le clasifica din nou la fiecare scanare ar dura minute."""
        out = [by_rules(t, d) for t, d in videos]
        if self.client is None:
            return out
        memo = memo if memo is not None else {}
        key = lambda i: f"{MEMO_VERSION}|{artist.casefold()}|{song.casefold()}|{videos[i][0]}"  # noqa: E731
        todo = [i for i in range(len(videos)) if key(i) not in memo]
        for i in range(len(videos)):
            if key(i) in memo:
                out[i] = to_type(memo[key(i)])

        def ask(chunk: list[int]) -> list[tuple[int, str]]:
            try:
                resp = self.client.messages.parse(
                    model=self.model,
                    max_tokens=8000,
                    system=SYSTEM,
                    messages=[{"role": "user", "content": prompt(song, [videos[i] for i in chunk], 0, artist)}],
                    output_format=Answer,
                )
            except Exception as exc:
                log.warning("Claude n-a răspuns (%s); rămân regulile după cuvinte.", exc)
                return []
            if resp.stop_reason == "refusal" or resp.parsed_output is None:
                return []
            return [(chunk[item.index], item.variant_type) for item in resp.parsed_output.items if 0 <= item.index < len(chunk)]

        chunks = [todo[s : s + BATCH] for s in range(0, len(todo), BATCH)]
        with ThreadPoolExecutor(max_workers=4) as pool:
            for answers in pool.map(ask, chunks):
                for i, label in answers:
                    memo[key(i)] = label
                    out[i] = to_type(label)
        return out
