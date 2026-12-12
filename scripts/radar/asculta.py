"""Comparație A/B pe Dell sau într-o echipă din aceeași rețea locală."""

import argparse
import ipaddress
import json
import re
import secrets
import tempfile
import threading
from collections import Counter
from pathlib import Path
from typing import Literal

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse, Response
from pydantic import BaseModel, ConfigDict, Field, StrictBool

if __package__:
    from .evaluare import DATE, DOCS, ROOT, TAG, citeste_json, citeste_scoruri
else:
    from evaluare import DATE, DOCS, ROOT, TAG, citeste_json, citeste_scoruri

STIL = ROOT / "apps/web/styles"
FISIERE = {
    "/": Path(__file__).with_name("asculta.html"),
    "/tokens.css": STIL / "tokens.css",
    "/fonts/sora-latin-wght-normal.woff2": STIL / "fonts/sora-latin-wght-normal.woff2",
    "/fonts/sora-latin-ext-wght-normal.woff2": STIL / "fonts/sora-latin-ext-wght-normal.woff2",
}
MASTER = ROOT / "data/rampampam/Minelli - Rampampam.flac"
CATALOG = DOCS / "date/rampampam.json"
ID_VIDEO = re.compile(r"[A-Za-z0-9_-]{11}")
ORDINE = ("incert", "respins", "control", "nou")


def imparte(catalog: dict, scoruri: dict, folder: Path, numar: int) -> list[list[dict]]:
    """Un lot fix pe sesiune. Cazurile incerte cu impact mare vin primele."""
    meta = {v["youtube_id"]: v for v in catalog["radar"]}
    grupuri = {grup: [] for grup in ORDINE}
    for video in meta.keys() | scoruri.keys():
        if not ID_VIDEO.fullmatch(video):
            continue
        fisier = folder / f"{video}.webm"
        if not fisier.is_file() or fisier.stat().st_size == 0:
            continue
        date = meta.get(video, {})
        scor = scoruri.get(video, date.get("audio_pct"))
        if scor is None:
            grup = "nou"
        elif scor < 10:
            grup = "respins"
        elif scor < 40:
            grup = "incert"
        else:
            grup = "control"
        grupuri[grup].append(video)

    loturi = [[] for _ in range(numar)]
    index = 0
    for grup, ids in grupuri.items():
        ids.sort(key=lambda i: (-(meta.get(i, {}).get("views") or 0), i))
        if grup == "control":
            ids = ids[:20]
        for video in ids:
            date = meta.get(video, {})
            loturi[index % numar].append({
                "id": video, "group": grup, "title": date.get("title") or video,
                "channel": date.get("channel") or "",
            })
            index += 1
    return loturi


class Decizie(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    id: str
    same: StrictBool | None
    type: Literal["sped_up", "slowed_reverb", "bass_boost", "acapella", "karaoke", "mashup", "original", "altceva"]
    speed: float | None = Field(default=None, ge=0.25, le=4, strict=True)
    note: str = Field(max_length=500)
    previous: dict | None = None


class Sesiune:
    def __init__(self, loturi: list[list[dict]], audio: Path, original: Path, destinatie: Path):
        self.loturi = loturi
        self.audio = audio
        self.original = original
        self.destinatie = destinatie
        self.chei = {secrets.token_urlsafe(24): pc for pc in range(len(loturi))}
        self.lock = threading.Lock()

    def permite(self, pc: int, video: str) -> bool:
        return any(item["id"] == video for item in self.loturi[pc])

    def citeste(self) -> dict:
        return citeste_json(self.destinatie) if self.destinatie.exists() else {}

    def salveaza(self, pc: int, decizie: Decizie) -> dict:
        if not self.permite(pc, decizie.id):
            raise HTTPException(404, "Videoul lipsește din lot.")
        if decizie.same is not None and not decizie.note:
            raise HTTPException(422, "Scrie ce ai auzit.")
        if decizie.same is True and decizie.type == "altceva":
            raise HTTPException(422, "Alege tipul variantei.")
        verdict = decizie.model_dump(exclude={"id", "previous"})
        verdict["by"] = f"om-pc-{pc + 1}"
        with self.lock:
            verdicte = self.citeste()
            anterior = verdicte.get(decizie.id)
            if anterior == verdict:
                return verdict
            if anterior != decizie.previous:
                raise HTTPException(409, "Decizia s-a schimbat. Reîncarcă pagina.")
            verdicte[decizie.id] = verdict
            self.destinatie.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=self.destinatie.parent) as tmp:
                cale = Path(tmp) / "verdicte.json"
                cale.write_text(json.dumps(verdicte, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                cale.replace(self.destinatie)
        return verdict


def aplicatie(sesiune: Sesiune, local: str | None = None) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def acces(request: Request, call_next):
        path = request.url.path
        if local:
            if request.headers.get("host") != local or request.headers.get("origin", f"http://{local}") != f"http://{local}":
                return Response(status_code=403)
            request.state.pc = 0
            response = await call_next(request)
        elif path.startswith("/lot/"):
            cheie = path.removeprefix("/lot/")
            if cheie not in sesiune.chei:
                return Response(status_code=403)
            response = RedirectResponse("/", status_code=303)
            response.set_cookie("multivers_radar", cheie, httponly=True, samesite="strict")
        else:
            pc = sesiune.chei.get(request.cookies.get("multivers_radar"))
            if pc is None:
                return Response(status_code=403)
            request.state.pc = pc
            response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        return response

    @app.get("/api/coada")
    def coada(request: Request):
        pc = request.state.pc
        verdicte = sesiune.citeste()
        items = [dict(item, verdict=verdicte.get(item["id"])) for item in sesiune.loturi[pc]]
        return {"items": items, "pc": pc + 1, "total_pc": len(sesiune.loturi)}

    @app.post("/api/verdict")
    def verdict(request: Request, decizie: Decizie):
        return {"ok": True, "verdict": sesiune.salveaza(request.state.pc, decizie)}

    @app.get("/audio/{video}")
    def audio(request: Request, video: str):
        if not sesiune.permite(request.state.pc, video):
            raise HTTPException(404)
        return FileResponse(sesiune.audio / f"{video}.webm", media_type="audio/webm")

    @app.get("/original")
    def original():
        return FileResponse(sesiune.original, media_type="audio/flac")

    @app.get("/{cale:path}")
    def statice(cale: str):
        fisier = FISIERE.get("/" + cale)
        if fisier is None:
            raise HTTPException(404)
        return FileResponse(fisier)

    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pc", type=int, default=1, choices=range(1, 21), metavar="N")
    parser.add_argument("--ip", default="127.0.0.1", type=ipaddress.IPv4Address)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--inventar", action="store_true", help="Arată loturile fără pornirea serverului.")
    args = parser.parse_args()
    ip = args.ip
    if not (ip.is_loopback or ip.is_private) or ip.is_unspecified:
        parser.error("Alege adresa locală a laptopului.")
    if not MASTER.is_file():
        parser.error(f"Lipsește masterul {MASTER}.")
    catalog = citeste_json(CATALOG)
    folder = DATE / "audio"
    scoruri = citeste_scoruri(folder / "scoruri.json", TAG)
    loturi = imparte(catalog, scoruri, folder, args.pc)
    for i, lot in enumerate(loturi, 1):
        print(f"PC {i} · {len(lot)} fragmente · {dict(Counter(v['group'] for v in lot))}")
    if args.inventar:
        return
    if not any(loturi):
        parser.error("Nu există încă fragmente locale pentru această piesă.")
    destinatie = DATE / "verdicte" / (catalog["track"]["id"] + ".json")
    sesiune = Sesiune(loturi, folder, MASTER, destinatie)
    local = f"{ip}:{args.port}" if ip.is_loopback and args.pc == 1 else None
    if local:
        print(f"http://{local}/", flush=True)
    else:
        for cheie, pc in sesiune.chei.items():
            print(f"PC {pc + 1}  http://{ip}:{args.port}/lot/{cheie}", flush=True)
    uvicorn.run(aplicatie(sesiune, local), host=str(ip), port=args.port, access_log=False)


if __name__ == "__main__":
    main()
