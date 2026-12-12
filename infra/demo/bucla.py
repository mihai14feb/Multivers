from __future__ import annotations

import argparse
import base64
import html
import io
import json
import re
import shutil
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
import zipfile
from collections import Counter
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import segno
from multivers_pqcrypto import keys, passport, sign

ROOT = keys.repo_root()
OUT = ROOT / "data" / "lansari"
TYPES = {"sped_up": "Sped Up", "slowed_reverb": "Slowed + Reverb", "bass_boost": "Bass Boost", "acapella": "Acapella",
         "karaoke": "Karaoke", "mashup": "Mashup", "original": "Original"}
API = "http://127.0.0.1:8000"
PAGES = Path(__file__).with_name("pagini")


class Eroare(Exception):
    pass


def api(method: str, path: str, body: dict | None = None, raw: bool = False):
    req = urllib.request.Request(API + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            data = r.read()
    except urllib.error.HTTPError as e:
        try:
            detail = json.loads(e.read()).get("detail") or e.reason
        except ValueError:
            detail = e.reason
        raise Eroare(f"API {method} {path}: {e.code} {detail}") from None
    except OSError as e:
        raise Eroare(f"API-ul nu răspunde la {API} ({e}). Pornește-l întâi.") from None
    return data if raw else json.loads(data)


def pas(n: int, text: str) -> None:
    print(f"\n[{n}/6] {text}", flush=True)


def asteapta(job_ids: list[str], max_sec: int = 600) -> None:
    end = time.time() + max_sec
    for jid in job_ids:
        while True:
            job = api("GET", f"/jobs/{jid}")
            print(f"      {job.get('step') or job['status']} · {job['progress']} %", end="\r", flush=True)
            if job["status"] == "done":
                break
            if job["status"] == "failed":
                raise Eroare(f"Job-ul {jid} a eșuat: {job.get('error')}")
            if time.time() > end:
                raise Eroare(f"Job-ul {jid} nu s-a terminat în {max_sec} s. E pornit un worker pe coada lui?")
            time.sleep(0.5)
    print(" " * 70, end="\r", flush=True)


def ip_lan() -> str:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.168.0.1", 9))
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"


def qr_terminal(url: str) -> None:
    try:
        segno.make(url, error="m").terminal(compact=True)
    except UnicodeEncodeError:
        pass
    print(f"      {url}")


def mesaj_aprobare(a: dict) -> bytes:
    t = a.get("submitted_at")
    data = {"token": a["token"], "track_id": a["track_id"], "items": [{"variant_id": i["variant_id"], "decision": i["decision"]} for i in a["items"]],
            "submitted_at": datetime.fromisoformat(t.replace("Z", "+00:00")).isoformat() if t else None}
    return json.dumps(data, sort_keys=True, separators=(",", ":")).encode()


def cerere(track_id: str) -> str:
    videos = api("GET", f"/radar?track_id={track_id}")
    if not videos:
        raise Eroare("Radarul n-a găsit niciun video pentru piesă.")
    views = Counter()
    for v in videos:
        views[v["variant_type"]] += v["views"]
    for t, n in views.most_common():
        print(f"      {TYPES.get(t, t):<16} {n:>12,} vizualizări neoficiale".replace(",", "."))
    return views.most_common(1)[0][0]


def bucla(track_id: str, base: str, web: str | None = None) -> Path:
    pas(1, "Radarul caută variantele neoficiale")
    asteapta([api("POST", f"/tracks/{track_id}/radar/scan")["id"]])
    vt = cerere(track_id)
    print(f"      → cererea cea mai mare: {TYPES.get(vt, vt)}")

    pas(2, f"Fac varianta oficială {TYPES.get(vt, vt)}")
    var = next((v for v in api("GET", f"/tracks/{track_id}/variants") if v["type"] == vt), None)
    jobs = [api("PATCH", f"/variants/{var['id']}", {"params": var["params"]})["id"]] if var else \
        [j["id"] for j in api("POST", f"/tracks/{track_id}/variants", {"types": [vt], "generate_clips": False})]
    asteapta(jobs)

    pas(3, "Artistul aprobă de pe telefon (semnătură ML-DSA-65)")
    token = api("POST", f"/tracks/{track_id}/approval")["token"]
    qr_terminal(f"{web or base}/aprobare/{token}")
    while not (approval := api("GET", f"/approvals/{token}")).get("submitted_at"):
        time.sleep(1)
    message = mesaj_aprobare(approval)
    if not approval.get("signature") or not sign.verify(message, base64.b64decode(approval["signature"]), approval["signer_key_id"]):
        raise Eroare("Aprobarea nu are o semnătură ML-DSA validă. API-ul rulează cu packages/pqcrypto instalat și cu aceeași cheie?")
    print(f"      aprobare semnată, cheia {approval['signer_key_id']}")

    pas(4, "Pachetul de lansare, cu manifestul semnat")
    asteapta([api("POST", f"/tracks/{track_id}/release/export")["id"]])
    release = api("GET", f"/tracks/{track_id}/release")
    pack = api("GET", f"/tracks/{track_id}/release/download", raw=True)
    with zipfile.ZipFile(io.BytesIO(pack)) as z:
        manifest, msig = z.read("manifest.json"), z.read("manifest.sig")
    if not sign.verify(manifest, base64.b64decode(msig), approval["signer_key_id"]):
        raise Eroare("Semnătura manifestului din pachet nu se verifică.")
    print(f"      {release['id']}: {len(release['items'])} variante, manifest semnat ML-DSA-65")

    pas(5, "Pașapoartele variantelor oficiale")
    folder = OUT / release["id"]
    shutil.rmtree(folder, ignore_errors=True)
    (folder / "audio").mkdir(parents=True)
    (folder / "pachet.zip").write_bytes(pack)
    track = api("GET", f"/tracks/{track_id}")
    signed = {"token": token, "message": base64.b64encode(message).decode(), "signature": approval["signature"], "key_id": approval["signer_key_id"]}
    issued = []
    for item in release["items"]:
        if item["approval"] != "approved":
            continue
        try:
            audio = api("GET", f"/variants/{item['variant_id']}/audio", raw=True)
        except Eroare:
            print(f"      {item['title_at_distributor']}: fișierul audio lipsește, sar peste")
            continue
        info = {"track_id": track_id, "track_title": track["title"], "variant_id": item["variant_id"], "variant_type": item["variant_type"],
                "title": item["title_at_distributor"], "isrc": item["isrc"], "release_id": release["id"]}
        p = passport.issue(info, audio, signed, manifest)
        (folder / "audio" / f"{p['id']}.wav").write_bytes(audio)
        (folder / f"{p['id']}.json").write_text(json.dumps(p, ensure_ascii=False, indent=1), encoding="utf-8")
        issued.append(p)
        print(f"      {p['id']}  {p['title']}  {p['isrc']}")

    pas(6, "Scanează un cod QR: pașaportul se verifică pe telefon")
    print(f"      toate codurile: {base}/")
    for p in issued:
        qr_terminal(f"{base}/pasaport/{p['id']}")
    return folder


def gaseste(pid: str) -> Path | None:
    if not re.fullmatch(r"psp_[0-9a-f]{16}", pid):
        return None
    return next(OUT.glob(f"rel_*/{pid}.json"), None)


def verifica_fisier(path: Path) -> passport.Verdict:
    p = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    audio = path.parent / "audio" / f"{path.stem}.wav"
    return passport.verify(p, audio.read_bytes() if audio.is_file() else b"")


def pagina(name: str, **values) -> bytes:
    text = (PAGES / name).read_text(encoding="utf-8")
    for k, v in values.items():
        text = text.replace("{{" + k + "}}", v)
    return text.encode()


def pagina_pasaport(path: Path) -> bytes:
    p = json.loads(path.read_text(encoding="utf-8"))
    v = verifica_fisier(path)
    rows = "".join(f'<li class="{"ok" if ok else "nu"}"><span>{"✓" if ok else "✗"}</span><b>{html.escape(label)}</b><small>{html.escape(str(d))}</small></li>'
                   for label, ok, d in v.checks)
    return pagina("pasaport.html", stare="ok" if v.ok else "nu",
                  verdict="Variantă oficială, aprobată de artist" if v.ok else "Verificarea a eșuat: pașaportul sau fișierul au fost modificate",
                  titlu=html.escape(str(p.get("title", "?"))), piesa=html.escape(str(p.get("track_title", "?"))),
                  isrc=html.escape(str(p.get("isrc", "?"))), id=html.escape(path.stem), verificari=rows,
                  emis=html.escape(str(p.get("issued_at", "?"))), cheie=html.escape(str(p.get("key_id", "?"))))


def pagina_lista() -> bytes:
    cards = "".join(f'<a class="card" href="/pasaport/{f.stem}"><img src="/pasaport/{f.stem}.svg" alt="Cod QR"><b>{html.escape(json.loads(f.read_text(encoding="utf-8")).get("title", f.stem))}</b><small>{f.stem}</small></a>'
                    for f in sorted(OUT.glob("rel_*/psp_*.json")))
    return pagina("lista.html", carduri=cards or "<p>Încă nu există pașapoarte. Rulează bucla.</p>")


class Pagini(BaseHTTPRequestHandler):
    base = ""

    def log_message(self, *args):
        pass

    def send(self, code: int, body: bytes, ctype: str = "text/html; charset=utf-8"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def proxy(self, method: str):
        m = re.fullmatch(r"/api/approvals/(apv_[0-9a-f]{32})", self.path)
        if not m:
            return self.send(404, b'{"detail":"Nu exist\\u0103."}', "application/json")
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"null") if method == "POST" else None
        try:
            self.send(200, json.dumps(api(method, f"/approvals/{m[1]}", body)).encode(), "application/json")
        except Eroare as e:
            self.send(502, json.dumps({"detail": str(e)}).encode(), "application/json")

    def do_POST(self):
        self.proxy("POST")

    def do_GET(self):
        path = self.path.split("?")[0]
        if path.startswith("/api/"):
            return self.proxy("GET")
        if re.fullmatch(r"/aprobare/apv_[0-9a-f]{32}", path):
            return self.send(200, pagina("aprobare.html"))
        if m := re.fullmatch(r"/pasaport/(psp_[0-9a-f]{16})(\.svg)?", path):
            f = gaseste(m[1])
            if f is None:
                return self.send(404, pagina("lipsa.html"))
            if m[2]:
                out = io.BytesIO()
                segno.make(f"{self.base}/pasaport/{m[1]}", error="m").save(out, kind="svg", scale=6, border=2)
                return self.send(200, out.getvalue(), "image/svg+xml")
            return self.send(200, pagina_pasaport(f))
        if path == "/":
            return self.send(200, pagina_lista())
        self.send(404, pagina("lipsa.html"))


def server(port: int, base: str) -> ThreadingHTTPServer:
    Pagini.base = base
    srv = ThreadingHTTPServer(("0.0.0.0", port), Pagini)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def strica(pid: str, ce: str) -> None:
    f = gaseste(pid)
    if f is None:
        raise Eroare(f"Nu găsesc pașaportul {pid}.")
    target = f if ce == "pasaport" else f.parent / "audio" / f"{pid}.wav"
    backup = target.with_name(target.name + ".orig")
    if not backup.exists():
        shutil.copy2(target, backup)
    if ce == "pasaport":
        p = json.loads(target.read_text(encoding="utf-8"))
        p["title"] = p["title"].replace(")", " Remix)") if ")" in p["title"] else p["title"] + " (Remix)"
        target.write_text(json.dumps(p, ensure_ascii=False, indent=1), encoding="utf-8")
    else:
        data = bytearray(target.read_bytes())
        data[len(data) // 2] ^= 0xFF
        target.write_bytes(bytes(data))
    print(f"Am modificat {target.name}. Reîncarcă pagina pașaportului: verificarea trebuie să pice.")


def repara(pid: str) -> None:
    f = gaseste(pid)
    if f is None:
        raise Eroare(f"Nu găsesc pașaportul {pid}.")
    for backup in [f.with_name(f.name + ".orig"), f.parent / "audio" / f"{pid}.wav.orig"]:
        if backup.exists():
            backup.replace(backup.with_suffix(""))
    print(f"Am pus la loc originalele pentru {pid}.")


def main() -> int:
    global API
    ap = argparse.ArgumentParser(description="Bucla demo: radar → variantă → aprobare semnată → pachet → pașapoarte cu QR.")
    ap.add_argument("comanda", nargs="?", default="ruleaza", choices=["ruleaza", "server", "verifica", "strica", "repara"])
    ap.add_argument("tinta", nargs="?", help="pentru verifica: fișierul .json; pentru strica/repara: id-ul psp_…")
    ap.add_argument("--piesa", default="trk_noapte")
    ap.add_argument("--api", default=API)
    ap.add_argument("--port", type=int, default=3001)
    ap.add_argument("--web", help="adresa interfeței (de exemplu http://192.168.1.5:3000): aprobarea se face pe pagina ei")
    ap.add_argument("--ce", choices=["pasaport", "audio"], default="pasaport")
    a = ap.parse_args()
    API = a.api.rstrip("/")
    try:
        if a.comanda == "verifica":
            v = verifica_fisier(Path(a.tinta or ""))
            for label, ok, d in v.checks:
                print(f"{'OK' if ok else 'NU'}  {label}  {d}")
            print("Variantă oficială, aprobată de artist." if v.ok else "Pașaportul NU e valid.")
            return 0 if v.ok else 1
        if a.comanda in ("strica", "repara"):
            strica(a.tinta or "", a.ce) if a.comanda == "strica" else repara(a.tinta or "")
            return 0
        base = f"http://{ip_lan()}:{a.port}"
        srv = server(a.port, base)
        print(f"Paginile pentru telefon: {base}  (același Wi-Fi)")
        if a.comanda == "ruleaza":
            start = time.time()
            bucla(a.piesa, base, a.web.rstrip("/") if a.web else None)
            print(f"\nBucla completă în {time.time() - start:.0f} s. Serverul rămâne pornit pentru scanare; Ctrl+C oprește.")
        while True:
            time.sleep(3600)
    except Eroare as e:
        print(f"\nEROARE: {e}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 0
    finally:
        if "srv" in locals():
            srv.shutdown()


if __name__ == "__main__":
    sys.exit(main())
