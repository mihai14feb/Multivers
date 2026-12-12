"""Compară ascultările directe cu amprentele, fără a porni o scanare."""

import argparse
import json
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATE = ROOT / "data" / "radar"
DOCS = ROOT / "docs" / "echipa" / "radar"
TAG = "v2:56e1f539c43c"  # versiunea și amprenta masterului Rampampam din score_tag()
CONFIRMAT = "Confirmată (≥ 40 %)"
RESPINS = "Altă înregistrare (< 10 %)"
INCERT = "Incertă (10 % până sub 40 %)"
LIPSA = "Fără scor"
GRUPE = (CONFIRMAT, RESPINS, INCERT, LIPSA)


def citeste_json(path: Path) -> dict:
    date = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(date, dict):
        raise ValueError(f"{path.name} trebuie să conțină un obiect JSON.")
    return date


def citeste_scoruri(path: Path, tag: str) -> dict[str, float]:
    """Un singur master și o singură versiune, inclusiv pentru videouri scoase din Radar."""
    scoruri = {}
    for cheie, valoare in citeste_json(path).items():
        video, _, eticheta = cheie.partition(":")
        if eticheta != tag:
            continue
        scor = valoare["pct"] if isinstance(valoare, dict) else valoare
        if type(scor) not in (int, float) or not 0 <= scor <= 100:
            raise ValueError(f"Scor audio invalid pentru {cheie}.")
        scoruri[video] = float(scor)
    return scoruri


def grupa(scor: float | None) -> str:
    if scor is None:
        return LIPSA
    if scor < 10:
        return RESPINS
    return CONFIRMAT if scor >= 40 else INCERT


def celula(text: str) -> str:
    return " ".join(text.split()).replace("|", r"\|")


def raport(catalog: dict, scoruri: dict[str, float], verdicte: dict, tag: str) -> str:
    piesa = catalog["track"]
    titluri = {v["youtube_id"]: v["title"] for v in catalog["radar"]}
    tabel = Counter()
    detalii = []
    for video, verdict in sorted(verdicte.items()):
        raspuns = verdict["same"]
        if raspuns is not None and type(raspuns) is not bool:
            raise ValueError(f"Verdict invalid pentru {video}. Se acceptă true, false sau null.")
        scor = scoruri.get(video)
        rand = grupa(scor)
        tabel[rand, raspuns] += 1
        if (rand == CONFIRMAT and raspuns is True) or (rand == RESPINS and raspuns is False):
            continue
        decizie = {True: "Aceeași", False: "Alta", None: "Incert"}[raspuns]
        procent = f"{scor:g} %".replace(".", ",") if scor is not None else "—"
        titlu = celula(titluri.get(video, ""))
        nota = celula(verdict.get("note") or "—")
        detalii.append(f"| {video} {titlu} | {procent} | {decizie} | {nota} |")

    acord = tabel[CONFIRMAT, True] + tabel[RESPINS, False]
    dezacord = tabel[CONFIRMAT, False] + tabel[RESPINS, True]
    comparabile = acord + dezacord
    recuperate = tabel[INCERT, True] + tabel[INCERT, False]
    linii = [
        f"# Radar · {piesa['artist']} — {piesa['title']}",
        "",
        f"Amprentă `{tag}` · {len(scoruri)} videouri cu scor audio · {len(verdicte)} verdicte de ascultare.",
        "",
    ]
    if comparabile:
        procent = f"{100 * acord / comparabile:.1f}".replace(".", ",")
        linii.append(f"**Acord {acord}/{comparabile} ({procent} %)** la verdicte ferme de ambele părți. "
                     f"Dezacorduri — {dezacord}.")
    else:
        linii.append("Acordul nu poate fi calculat încă. Lipsesc perechile de verdicte ferme.")
    linii += [
        "",
        f"Cazuri incerte pentru amprentă, clarificate prin ascultare — {recuperate}.",
        "",
        "| Amprentă audio | Aceeași înregistrare | Alta | Ascultător indecis |",
        "| --- | ---: | ---: | ---: |",
    ]
    for rand in GRUPE:
        linii.append(f"| {rand} | {tabel[rand, True]} | {tabel[rand, False]} | {tabel[rand, None]} |")
    linii += [
        "",
        "Coloanele arată verdictul ascultătorului. Eșantionul prioritizează cazurile dificile. "
        "Acordul măsoară doar acest eșantion. Scorurile provin din `scoruri.json`, iar titlurile din exportul Radar.",
    ]
    if detalii:
        linii += [
            "",
            "## Dezacorduri, incertitudini și scoruri lipsă",
            "",
            "| Video | Amprentă | Ascultător | Observație la ascultare |",
            "| --- | ---: | --- | --- |",
            *detalii,
        ]
    return "\n".join(linii) + "\n"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=DOCS / "date" / "rampampam.json")
    parser.add_argument("--scoruri", type=Path, default=DATE / "audio" / "scoruri.json")
    parser.add_argument("--verdicte", type=Path, help="Implicit, fișierul local al piesei din catalog.")
    parser.add_argument("--raport", type=Path, default=DOCS / "EVALUARE.md")
    parser.add_argument("--tag", default=TAG, help="Versiune și identificator de master din scoruri.json")
    args = parser.parse_args(argv)
    try:
        catalog = citeste_json(args.catalog)
        piesa = catalog["track"]["id"]
        cale = args.verdicte or DATE / "verdicte" / f"{piesa}.json"
        lipsesc_verdicte = not cale.exists()
        lipsesc_scoruri = not args.scoruri.exists()
        verdicte = {} if lipsesc_verdicte else citeste_json(cale)
        scoruri = {} if lipsesc_scoruri else citeste_scoruri(args.scoruri, args.tag)
        text = raport(catalog, scoruri, verdicte, args.tag)
        if lipsesc_verdicte:
            text += "\nFișierul de verdicte lipsește. Nicio ascultare directă raportată.\n"
        if lipsesc_scoruri:
            text += "\nLipsește fișierul de scoruri audio.\n"
        args.raport.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=args.raport.parent) as tmp:
            fisier = Path(tmp) / "evaluare.md"
            fisier.write_text(text, encoding="utf-8")
            fisier.replace(args.raport)
    except (OSError, KeyError, ValueError, TypeError) as exc:
        parser.error(f"Evaluarea a eșuat. {exc}")


if __name__ == "__main__":
    main()
