from __future__ import annotations

import argparse
import base64
import html
import io
import json
import shutil
import sys
import threading
import time
import urllib.parse
import zipfile
from datetime import UTC, date, datetime
from pathlib import Path

import segno
from multivers_contracts import RadarVideo, TrackListItem, Variant
from multivers_pqcrypto import passport, sign
from multivers_radar import idei

sys.path.insert(0, str(Path(__file__).parents[1]))
import bucla  # noqa: E402

AICI = Path(__file__).parent
ROOT = bucla.ROOT
MOCKS = ROOT / "packages" / "contracts" / "mocks"
TOKENS = ROOT / "apps" / "web" / "styles" / "tokens.css"
DATE = ROOT / "data" / "idei"
STUDIO = ["sped_up", "slowed_reverb", "nightcore", "acapella", "karaoke", "8d", "bass_boost"]
CONTRACT = [t for t in STUDIO if t not in idei.FARA_CONTRACT]
STARI = {"queued": "în coadă", "processing": "se face", "ready": "gata", "failed": "eșuat"}
APROBARI = {"approved": "aprobat", "rejected": "respins", "pending": "așteaptă artistul"}
TABURI = [("/", "Catalog"), ("/studio", "Studio"), ("/alerte", "Alerte"), ("/calendar", "Calendar"), ("/content-id", "Content ID")]
ZILE = ["luni", "marți", "miercuri", "joi", "vineri", "sâmbătă", "duminică"]
LUNI = ["ian.", "feb.", "mar.", "apr.", "mai", "iun.", "iul.", "aug.", "sept.", "oct.", "nov.", "dec."]
e = html.escape


def nr(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def nume(k: str) -> str:
    return idei.NUME.get(k, k)


def citeste(path: Path, implicit):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else implicit


def scrie(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


class Date:
    mod = "auto"
    _live: tuple[float, bool] = (0, False)

    def live(self) -> bool:
        if self.mod == "demo":
            return False
        t, ok = self._live
        if time.time() - t > 5:
            try:
                bucla.api("GET", "/tracks")
                ok = True
            except bucla.Eroare:
                ok = False
            Date._live = (time.time(), ok)
        return ok

    def decizii(self) -> dict:
        return citeste(DATE / "decizii.json", {"alerte": {}, "revendicate": []})

    def piese(self) -> list[TrackListItem]:
        rows = bucla.api("GET", "/tracks") if self.live() else citeste(MOCKS / "tracks.json", [])
        return [TrackListItem.model_validate(r) for r in rows]

    def radar(self) -> list[RadarVideo]:
        if self.live():
            return [RadarVideo.model_validate(r) for r in bucla.api("GET", "/radar")]
        claimed = set(self.decizii()["revendicate"])
        return [RadarVideo.model_validate(r | ({"status": "claimed"} if r["id"] in claimed else {})) for r in citeste(AICI / "demo.json", {})["radar"]]

    def ieri(self, videos: list[RadarVideo]) -> tuple[dict[str, int], str]:
        demo = citeste(AICI / "demo.json", {})["ieri"]
        if not self.live():
            return demo, "vizualizările de ieri din datele demo"
        azi = date.today().isoformat()
        scrie(DATE / "istoric" / f"{azi}.json", {v.youtube_id: v.views for v in videos})
        vechi = sorted(p for p in (DATE / "istoric").glob("*.json") if p.stem < azi)
        if vechi:
            return citeste(vechi[-1], {}), f"instantaneul radarului din {vechi[-1].stem}"
        return demo, "vizualizările de ieri din datele demo (radarul live n-are încă istoric de ieri)"

    def variante(self, track_id: str) -> list[Variant]:
        if self.live():
            return [Variant.model_validate(r) for r in bucla.api("GET", f"/tracks/{track_id}/variants")]
        return [Variant.model_validate(r) for r in citeste(MOCKS / "variants_noapte.json", []) if r["track_id"] == track_id]


D = Date()
EMITERI: dict[str, dict] = {}


def pasapoarte() -> dict[str, tuple[str, bool]]:
    out = {}
    for f in sorted(bucla.OUT.glob("rel_*/psp_*.json"), key=lambda p: p.stat().st_mtime):
        p = citeste(f, {})
        out[p.get("variant_id", "")] = (f.stem, bucla.verifica_fisier(f).ok)
    return out


def emite(track_id: str, token: str) -> None:
    st = EMITERI[track_id]
    try:
        while not (a := bucla.api("GET", f"/approvals/{token}")).get("submitted_at"):
            time.sleep(1)
        message = bucla.mesaj_aprobare(a)
        if not a.get("signature") or not sign.verify(message, base64.b64decode(a["signature"]), a["signer_key_id"]):
            raise bucla.Eroare("Aprobarea nu are o semnătură ML-DSA validă.")
        st.update(pas="Artistul a semnat. Fac pachetul de lansare semnat.")
        bucla.asteapta([bucla.api("POST", f"/tracks/{track_id}/release/export")["id"]])
        release = bucla.api("GET", f"/tracks/{track_id}/release")
        pack = bucla.api("GET", f"/tracks/{track_id}/release/download", raw=True)
        with zipfile.ZipFile(io.BytesIO(pack)) as z:
            manifest = z.read("manifest.json")
        folder = bucla.OUT / release["id"]
        shutil.rmtree(folder, ignore_errors=True)
        (folder / "audio").mkdir(parents=True)
        (folder / "pachet.zip").write_bytes(pack)
        track = bucla.api("GET", f"/tracks/{track_id}")
        signed = {"token": token, "message": base64.b64encode(message).decode(), "signature": a["signature"], "key_id": a["signer_key_id"]}
        n = 0
        for item in release["items"]:
            if item["approval"] != "approved":
                continue
            audio = bucla.api("GET", f"/variants/{item['variant_id']}/audio", raw=True)
            info = {"track_id": track_id, "track_title": track["title"], "variant_id": item["variant_id"], "variant_type": item["variant_type"],
                    "title": item["title_at_distributor"], "isrc": item["isrc"], "release_id": release["id"]}
            p = passport.issue(info, audio, signed, manifest)
            (folder / "audio" / f"{p['id']}.wav").write_bytes(audio)
            (folder / f"{p['id']}.json").write_text(json.dumps(p, ensure_ascii=False, indent=1), encoding="utf-8")
            n += 1
        st.update(pas=f"Gata: {n} pașapoarte emise, semnate ML-DSA-65.", gata=True)
    except bucla.Eroare as ex:
        st.update(eroare=str(ex), gata=True)


def qr(url: str, px: int = 140) -> str:
    return f'<img class="qr" width="{px}" height="{px}" alt="Cod QR" src="/qr.svg?u={urllib.parse.quote(url, safe="")}">'


def chip(text: str, cls: str = "") -> str:
    return f'<span class="chip {cls}">{e(text)}</span>'


def buton(action: str, text: str, cls: str = "", **campuri) -> str:
    inputs = "".join(f'<input type="hidden" name="{k}" value="{e(str(v))}">' for k, v in campuri.items())
    return f'<form method="post" action="{action}">{inputs}<button class="btn {cls}">{e(text)}</button></form>'


def selector(cale: str, piese: list[TrackListItem], activ: str, toate: bool = False) -> str:
    opt = ([("", "Toate piesele")] if toate else []) + [(i.track.id, i.track.title) for i in piese]
    return '<nav class="piese">' + "".join(f'<a class="{"on" if k == activ else ""}" href="{cale}?piesa={k}">{e(t)}</a>' for k, t in opt) + "</nav>"


def layout(titlu: str, cale: str, corp: str, refresh: int | None = None) -> bytes:
    sursa = chip("API live", "live") if D.live() else chip("date demo")
    tabs = "".join(f'<a class="{"on" if h == cale else ""}" href="{h}">{t}</a>' for h, t in TABURI)
    meta = f'<meta http-equiv="refresh" content="{refresh}">' if refresh else ""
    return f"""<!doctype html><html lang="ro"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">{meta}
<title>{e(titlu)} · Multivers</title><link rel="stylesheet" href="/stil/tokens.css"><link rel="stylesheet" href="/stil/idei.css"></head>
<body><header><b>Multivers</b><small>idei de încercat</small>{sursa}<nav class="tabs">{tabs}</nav></header><main>{corp}</main></body></html>""".encode()


def pagina_catalog(q: dict) -> bytes:
    piese, videos = D.piese(), D.radar()
    rows = idei.catalog(piese, videos)
    total = sum(r["aur"] for r in rows)
    top = max((r["aur"] for r in rows), default=1) or 1
    lines = []
    for i, r in enumerate(rows, 1):
        lipsa = "".join(chip(f"{nume(k)} · {nr(n)}", "fara" if k in idei.FARA_CONTRACT else "") for k, n in r["lipsa"]) or '<span class="aprobat">Acoperită: toate variantele cerute sunt oficiale</span>'
        lines.append(f"""<tr><td class="rank">{i}</td><td><b>{e(r['title'])}</b><small>{e(r['artist'])} · {r['videos']} videouri neoficiale</small></td>
<td><div class="bar"><i style="width:{r['aur'] / top * 100:.0f}%"></i></div><b>{nr(r['aur'])}</b><small>din {nr(r['total'])} vizualizări neoficiale · acoperire {r['acoperire_pct']} %</small></td>
<td class="chips">{lipsa}</td><td><a class="btn" href="/studio?piesa={r['track_id']}">Deschide studioul</a></td></tr>""")
    corp = f"""<h1>Tot catalogul, ordonat după aur</h1>
<p class="lead">Aurul unei piese = vizualizările variantelor neoficiale pentru care încă nu există o variantă oficială. Reurcările piesei originale nu intră aici, ci în Content ID.</p>
<div class="kpis"><div><small>Aur în tot catalogul</small><b>{nr(total)}</b></div><div><small>Piese cu aur</small><b>{sum(r['aur'] > 0 for r in rows)} din {len(rows)}</b></div>
<div><small>Videouri găsite de radar</small><b>{len(idei.numarate(videos))}</b></div></div>
<table><thead><tr><th>#</th><th>Piesa</th><th>Aur (vizualizări fără variantă oficială)</th><th>Ce lipsește</th><th></th></tr></thead><tbody>{''.join(lines)}</tbody></table>"""
    return layout("Catalog", "/", corp)


def pagina_studio(q: dict) -> bytes:
    piese = D.piese()
    tid = q.get("piesa") or "trk_noapte"
    item = next((i for i in piese if i.track.id == tid), None)
    if item is None:
        return layout("Studio", "/studio", "<h1>Piesa nu există.</h1>")
    live = D.live()
    vs = {str(v.type): v for v in D.variante(tid)} if live or tid == "trk_noapte" else {}
    brief = {str(v.type): v for v in item.variants}
    psp = pasapoarte()
    bars = dict(idei.cerere([v for v in D.radar() if v.track_id == tid]))
    cards, lucru = [], False
    for t in STUDIO:
        cer = f"<small>cerere neoficială: {nr(bars[t])} vizualizări</small>" if bars.get(t) else "<small>fără cerere în radar</small>"
        if t in idei.FARA_CONTRACT:
            cards.append(f'<div class="card dim"><b>{nume(t)}</b>{cer}{chip("lipsește din contract", "fara")}<small>Tipul nu există încă în VariantType. L-am cerut lui Mihai în hub.</small></div>')
            continue
        v, b = vs.get(t), brief.get(t)
        status = str(v.status if v else b.status) if (v or b) else None
        approval = str(v.approval if v else b.approval) if (v or b) else None
        lucru |= status in ("queued", "processing")
        stare = chip(STARI.get(status, status)) if status else chip("negenerată")
        aprob = f'<span class="{"aprobat" if approval == "approved" else "muted"}">{APROBARI.get(approval, "")}</span>' if approval else ""
        pas = psp.get(v.id) if v else None
        pasap = (f'<a class="psp {"ok" if pas[1] else "nu"}" href="/pasaport/{pas[0]}">{qr(f"{BASE}/pasaport/{pas[0]}", 72)}<span>Pașaport {"valid" if pas[1] else "invalid"}</span></a>'
                 if pas else "<small>fără pașaport încă</small>")
        cards.append(f'<div class="card"><b>{nume(t)}</b>{cer}<div class="row">{stare}{aprob}</div>{pasap}</div>')
    st = EMITERI.get(tid)
    panou = ""
    if st:
        if st.get("eroare"):
            panou = f'<div class="panou eroare"><b>Emiterea s-a oprit</b><p>{e(st["eroare"])}</p></div>'
        elif st.get("gata"):
            panou = f'<div class="panou"><b class="aprobat">{e(st["pas"])}</b><p>Scanează codul de pe fiecare variantă: verificarea se face pe telefon.</p></div>'
        else:
            url = f"{BASE}/aprobare/{st['token']}"
            panou = f'<div class="panou qrpanou">{qr(url, 180)}<div><b>{e(st["pas"])}</b><p>Artistul scanează codul și semnează de pe telefon (ML-DSA-65). Apoi pachetul și pașapoartele ies singure.</p><a href="{e(url)}">{e(url)}</a></div></div>'
    actiuni = (buton("/studio/genereaza", "Generează toate variantele", "main", piesa=tid) + buton("/studio/emite", "Cere aprobarea și emite pașapoartele", piesa=tid)
               if live else '<p class="muted">Pornește API-ul și worker-ul (de exemplu scripts/worker_demo.py) ca să generezi și să emiți pașapoarte. Acum vezi datele demo.</p>')
    corp = f"""<h1>Studio de variante · {e(item.track.title)}</h1>{selector('/studio', piese, tid)}
<p class="lead">Un click face toate variantele oficiale deodată (separarea pistelor pentru Acapella și Instrumental o face worker-ul audio). După aprobarea semnată a artistului, fiecare variantă primește pașaportul ei cu cod QR.</p>
<div class="actiuni">{actiuni}</div>{panou}<div class="grid">{''.join(cards)}</div>"""
    return layout("Studio", "/studio", corp, 2 if lucru or (st and not st.get("gata")) else None)


def pagina_alerte(q: dict) -> bytes:
    piese, videos = D.piese(), D.radar()
    titluri = {i.track.id: i.track.title for i in piese}
    baza, sursa = D.ieri(videos)
    dec = D.decizii()["alerte"]
    cards = []
    for a in idei.alerte(videos, baza):
        k = f"{a['track_id']}:{a['eticheta']}"
        crestere = f"+{a['pct']} %" if a["pct"] is not None else "nou"
        if dec.get(k) == "ignorat":
            continue
        actiune = ('<b class="aprobat">Aprobat · varianta oficială e în lucru</b>' if dec.get(k) == "aprobat" else
                   buton("/alerte/decide", "Aprobă lansarea", "main", cheie=k, decizie="aprobat") + buton("/alerte/decide", "Ignoră alerta", cheie=k, decizie="ignorat"))
        cards.append(f"""<div class="alerta"><small>{e(titluri.get(a['track_id'], a['track_id']))}</small><h2>{nume(a['eticheta'])} {crestere} azi, lansăm?</h2>
<p>{nr(a['acum'])} vizualizări neoficiale acum, {nr(a['inainte'])} ieri (+{nr(a['crestere'])}).</p><div class="actiuni">{actiune}</div></div>""")
    corp = f"""<div class="split"><div><h1>Alerte de trend</h1>
<p class="lead">Când o variantă neoficială crește cu peste 100 % într-o zi (și cu cel puțin 10.000 de vizualizări), artistul primește alerta cu butonul de aprobare. Comparăm cu {e(sursa)}.</p>
{''.join(cards) or '<p>Nicio alertă azi.</p>'}</div><aside class="card">{qr(f"{BASE}/alerte", 180)}<b>Deschide alertele pe telefon</b><small>Același Wi-Fi. Pagina e făcută pentru ecranul telefonului.</small></aside></div>"""
    return layout("Alerte", "/alerte", corp)


def evenimente(tid: str) -> tuple[TrackListItem | None, list[dict]]:
    item = next((i for i in D.piese() if i.track.id == tid), None)
    bars = idei.cerere([v for v in D.radar() if v.track_id == tid])
    return item, idei.calendar(bars, date.today(), clipuri=(item.clips_count or 12) if item else 12)


def pagina_calendar(q: dict) -> bytes:
    piese = D.piese()
    tid = q.get("piesa") or "trk_noapte"
    item, ev = evenimente(tid)
    zile: dict[date, list[dict]] = {}
    for x in ev:
        zile.setdefault(x["cand"].date(), []).append(x)
    rows = "".join(f'<div class="zi"><div class="data"><b>{d.day} {LUNI[d.month - 1]}</b><small>{ZILE[d.weekday()]}</small></div><div>'
                   + "".join(f'<div class="ev {x["ce"]}">{"<b>" + e(x["titlu"]) + "</b><small>toată ziua · vineri e ziua lansărilor</small>" if x["ce"] == "lansare" else "<span>" + x["cand"].strftime("%H:%M") + "</span>" + e(x["titlu"])}</div>' for x in xs)
                   + "</div></div>" for d, xs in zile.items())
    cote = "".join(chip(f"{nume(x['eticheta'])} · {x['cota_pct']} % din cerere") for x in ev if x["ce"] == "lansare")
    corp = f"""<h1>Calendar de lansare · {e(item.track.title if item else tid)}</h1>{selector('/calendar', piese, tid)}
<p class="lead">Ordinea variantelor și câte clipuri primește fiecare vin din cererea găsită de radar. Fiecare variantă iese vinerea, una pe săptămână; clipurile ei urmează zilnic la 19:00 și 21:00, ora României. Orele sunt implicite: radarul nu știe încă la ce oră au fost publicate videourile.</p>
<div class="actiuni"><a class="btn main" href="/calendar.ics?piesa={tid}">Descarcă calendarul (.ics)</a>{cote}</div>
<div class="cal">{rows or '<p>Radarul n-a găsit cerere pentru variante pe care le putem face.</p>'}</div>"""
    return layout("Calendar", "/calendar", corp)


def pagina_content_id(q: dict) -> bytes:
    piese, tid = D.piese(), q.get("piesa", "")
    titluri = {i.track.id: i.track.title for i in piese}
    rows = idei.content_id([v for v in D.radar() if not tid or v.track_id == tid])
    de = [r for r in rows if not r["revendicat"]]
    lines = "".join(f"""<tr><td><a href="{e(r['url'])}" target="_blank" rel="noopener">{e(r['title'])}</a><small>{e(titluri.get(r['track_id'], ''))} · {e(r['channel'])}</small></td>
<td>{chip(nume(r['eticheta']))}</td><td class="num">{nr(r['views'])}</td><td class="num">{r['match_pct']:.0f} %</td>
<td>{'<span class="aprobat">revendicat</span>' if r['revendicat'] else buton('/content-id/revendica', 'Revendică videoul', id=r['id'], piesa=tid)}</td></tr>""" for r in rows)
    corp = f"""<h1>Lista pentru Content ID</h1>{selector('/content-id', piese, tid, toate=True)}
<p class="lead">Videourile găsite de radar cu potrivire de cel puțin 85 %, gata de revendicat, ca veniturile din reclame să meargă la artist. Cele trecute la parteneriat sau ignorate nu apar.</p>
<div class="kpis"><div><small>De revendicat</small><b>{len(de)}</b></div><div><small>Vizualizări de monetizat</small><b>{nr(sum(r['views'] for r in de))}</b></div><div><small>Deja revendicate</small><b>{len(rows) - len(de)}</b></div></div>
<div class="actiuni"><a class="btn main" href="/content-id.csv?piesa={tid}">Descarcă lista (CSV)</a></div>
<table><thead><tr><th>Video</th><th>Tip</th><th>Vizualizări</th><th>Potrivire</th><th></th></tr></thead><tbody>{lines}</tbody></table>"""
    return layout("Content ID", "/content-id", corp)


def post(path: str, f: dict) -> str:
    dec = D.decizii()
    if path == "/studio/genereaza":
        bucla.api("POST", f"/tracks/{f['piesa']}/variants", {"types": CONTRACT, "generate_clips": False})
        EMITERI.pop(f["piesa"], None)
        return f"/studio?piesa={f['piesa']}"
    if path == "/studio/emite":
        token = bucla.api("POST", f"/tracks/{f['piesa']}/approval")["token"]
        EMITERI[f["piesa"]] = {"token": token, "pas": "Aștept aprobarea artistului de pe telefon"}
        threading.Thread(target=emite, args=(f["piesa"], token), daemon=True).start()
        return f"/studio?piesa={f['piesa']}"
    if path == "/alerte/decide":
        tid, et = f["cheie"].split(":", 1)
        if f["decizie"] == "aprobat" and D.live() and et not in idei.FARA_CONTRACT:
            bucla.api("POST", f"/tracks/{tid}/variants", {"types": [et], "generate_clips": False})
        dec["alerte"][f["cheie"]] = f["decizie"]
        scrie(DATE / "decizii.json", dec)
        return "/alerte"
    if path == "/content-id/revendica":
        if D.live():
            bucla.api("POST", f"/radar/{f['id']}/action", {"action": "claim"})
        else:
            dec["revendicate"].append(f["id"])
            scrie(DATE / "decizii.json", dec)
        return f"/content-id?piesa={f.get('piesa', '')}"
    raise KeyError(path)


GET = {"/": pagina_catalog, "/studio": pagina_studio, "/alerte": pagina_alerte, "/calendar": pagina_calendar, "/content-id": pagina_content_id}
BASE = ""


class Idei(bucla.Pagini):
    def do_GET(self):
        u = urllib.parse.urlsplit(self.path)
        q = dict(urllib.parse.parse_qsl(u.query))
        try:
            if u.path in GET:
                return self.send(200, GET[u.path](q))
            if u.path == "/stil/tokens.css":
                return self.send(200, TOKENS.read_bytes(), "text/css; charset=utf-8")
            if u.path == "/stil/idei.css":
                return self.send(200, (AICI / "idei.css").read_bytes(), "text/css; charset=utf-8")
            if u.path == "/qr.svg" and q.get("u", "").startswith(BASE):
                out = io.BytesIO()
                segno.make(q["u"], error="m").save(out, kind="svg", scale=6, border=2)
                return self.send(200, out.getvalue(), "image/svg+xml")
            if u.path == "/calendar.ics":
                item, ev = evenimente(q.get("piesa", "trk_noapte"))
                self.send(200, idei.ics(ev, item.track.title if item else "Multivers").encode(), "text/calendar; charset=utf-8")
                return
            if u.path == "/content-id.csv":
                piese = D.piese()
                rows = idei.content_id([v for v in D.radar() if not q.get("piesa") or v.track_id == q["piesa"]])
                body = "﻿" + idei.csv_content_id(rows, {i.track.id: i.track.isrc or "" for i in piese})
                return self.send(200, body.encode(), "text/csv; charset=utf-8")
        except bucla.Eroare as ex:
            return self.send(502, layout("Eroare", "", f'<div class="panou eroare"><b>API-ul a răspuns cu o eroare</b><p>{e(str(ex))}</p></div>'))
        super().do_GET()

    def do_POST(self):
        if self.path.startswith("/api/"):
            return super().do_POST()
        f = dict(urllib.parse.parse_qsl(self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()))
        try:
            dest = post(self.path, f)
        except (KeyError, bucla.Eroare) as ex:
            return self.send(400, layout("Eroare", "", f'<div class="panou eroare"><b>Acțiunea n-a mers</b><p>{e(str(ex))}</p><a href="javascript:history.back()">Înapoi</a></div>'))
        self.send_response(303)
        self.send_header("Location", dest)
        self.end_headers()


def main() -> int:
    global BASE
    ap = argparse.ArgumentParser(description="Ideile de încercat: catalog după aur, studio de variante, alerte, calendar, Content ID.")
    ap.add_argument("--port", type=int, default=3002)
    ap.add_argument("--api", default=bucla.API)
    ap.add_argument("--sursa", choices=["auto", "api", "demo"], default="auto", help="auto: API-ul dacă răspunde, altfel datele demo")
    a = ap.parse_args()
    bucla.API, D.mod = a.api.rstrip("/"), a.sursa
    BASE = f"http://{bucla.ip_lan()}:{a.port}"
    bucla.Pagini.base = BASE
    srv = bucla.ThreadingHTTPServer(("0.0.0.0", a.port), Idei)
    print(f"Ideile de încercat: {BASE}  (pe laptop: http://localhost:{a.port}) · date: {'API live' if D.live() else 'demo'}")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
