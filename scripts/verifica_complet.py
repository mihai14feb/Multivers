"""Verificare cap-coadă: tot drumul demo, pe o copie izolată, fără să atingă catalogul.

Pornește un API de test (alt port, bază de date și fișiere temporare, Redis baza 15) și un
worker simulat, apoi parcurge: încărcare → analiză, piste, radar → variante → clipuri cu
texte de la Claude → editare → aprobare → pachetul de lansare. La final oprește și șterge tot.

Folosește cheia Claude din .env (un singur apel, câțiva bani). Nu atinge API-ul care rulează
deja pe portul 8000 și nici datele lui.

    python scripts/verifica_complet.py
    python scripts/verifica_complet.py --reale video,radar   # worker-ele reale pe aceste cozi
    python scripts/verifica_complet.py --reale toate         # toate worker-ele reale instalate
Pe Windows: dublu-click pe scripts\\windows\\verifica-complet.cmd.
Cu --reale, worker-ele reale trebuie să fie instalate în .venv (vezi README-ul fiecăruia);
restul cozilor le servește worker-ul simulat.
Rezultatul rămâne și în data/verificare.txt.
"""

from __future__ import annotations

import argparse
import importlib.util
import io
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "apps" / "api"))

LINII: list[str] = []
ESECURI = 0


def scrie(text: str) -> None:
    LINII.append(text)
    print(text, flush=True)


def ok(text: str) -> None:
    scrie(f"OK  {text}")


def nu(text: str) -> None:
    global ESECURI
    ESECURI += 1
    scrie(f"NU  {text}")


def info(text: str) -> None:
    scrie(f"--  {text}")


def port_liber() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def citeste_env() -> dict[str, str]:
    """Valorile din .env-ul din rădăcină. Variabilele deja setate în proces au întâietate."""
    out: dict[str, str] = {}
    path = ROOT / ".env"
    if path.is_file():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                if v.strip():
                    out[k.strip()] = v.strip()
    return out


def redis_url_de_test() -> str:
    """Același server Redis ca în .env, dar baza 15, ca să nu se amestece cu job-urile adevărate."""
    url = os.environ.get("REDIS_URL", "")
    env = ROOT / ".env"
    if not url and env.is_file():
        for line in env.read_text(encoding="utf-8-sig").splitlines():
            if line.strip().startswith("REDIS_URL="):
                url = line.split("=", 1)[1].strip()
    url = (url or "redis://127.0.0.1:6379/0").replace("//localhost", "//127.0.0.1")
    base = url.rsplit("/", 1)[0] if url.count("/") >= 3 else url
    return f"{base}/15"


COZI = ("gpu", "audio", "video", "radar")
MODUL_REAL = {"gpu": "multivers_audio", "audio": "multivers_audio", "video": "multivers_render", "radar": "multivers_radar"}
WORKER_REAL = """
import logging, sys
logging.basicConfig(level=logging.INFO, format="%(name)s: %(message)s")
from redis import Redis
from rq import Queue, SimpleWorker
r = Redis.from_url(sys.argv[1])
SimpleWorker([Queue(q, connection=r) for q in sys.argv[2:]], connection=r).work(logging_level="WARNING")
"""


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="Verificare cap-coadă a drumului demo, pe o copie izolată.")
    ap.add_argument("--reale", default="", help="Cozile servite de worker-ele reale, cu virgulă: video,radar,gpu,audio. „toate” = toate cele instalate. Restul, de cel simulat.")
    args = ap.parse_args()
    reale = [q.strip() for q in args.reale.split(",") if q.strip()]
    if reale == ["toate"]:  # toate worker-ele reale instalate; ce lipsește rămâne la cel simulat
        reale = [q for q in COZI if importlib.util.find_spec(MODUL_REAL[q]) is not None]
    necunoscute = [q for q in reale if q not in COZI]
    if necunoscute:
        nu(f"Cozi necunoscute: {', '.join(necunoscute)}. Există: {', '.join(COZI)}.")
        return 1
    lipsa = sorted({MODUL_REAL[q] for q in reale if importlib.util.find_spec(MODUL_REAL[q]) is None})
    if lipsa:
        nu(f"Worker-ul real nu e instalat în .venv: {', '.join(lipsa)}. Instalează-l după README-ul lui.")
        return 1
    simulate = [q for q in COZI if q not in reale]
    info("Worker-e reale: " + (", ".join(reale) if reale else "niciunul") + " · simulat: " + (", ".join(simulate) or "niciunul"))
    import httpx
    import redis

    from worker_demo import wav_sintetic

    tmp = Path(tempfile.mkdtemp(prefix="multivers-verificare-"))
    rurl = redis_url_de_test()
    r = redis.Redis.from_url(rurl)
    try:
        r.ping()
        versiune = r.info("server").get("redis_version", "?")
        if tuple(int(x) for x in versiune.split(".")[:2]) >= (6, 2):
            ok(f"Redis {versiune}")
        else:
            nu(f"Redis {versiune} e prea vechi pentru cozi (trebuie 6.2+). Rulează scripts\\windows\\porneste.cmd.")
    except Exception as exc:
        nu(f"Redis nu răspunde ({exc}). Pornește-l cu scripts\\windows\\porneste.cmd.")
        return 1
    r.flushdb()

    port = port_liber()
    api = f"http://127.0.0.1:{port}"
    # cheile din .env (Claude, YouTube) ajung și la worker-ele reale, care nu citesc .env singure
    env = {**citeste_env(), **os.environ, "REDIS_URL": rurl, "DATABASE_URL": f"sqlite:///{(tmp / 'test.db').as_posix()}",
           "MULTIVERS_STORAGE": "local", "MULTIVERS_STORAGE_DIR": str(tmp / "obiecte"), "PYTHONIOENCODING": "utf-8",
           "PYTHONUTF8": "1"}
    api_log = open(tmp / "api.log", "w", encoding="utf-8")
    worker_log = open(tmp / "worker.log", "w", encoding="utf-8")
    procese = [
        subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(port), "--log-level", "warning"],
                         cwd=ROOT / "apps" / "api", env=env, stdout=api_log, stderr=subprocess.STDOUT),
    ]
    try:
        c = httpx.Client(base_url=api, timeout=60)
        sanatate = None
        for _ in range(80):
            try:
                sanatate = c.get("/health").json()
                break
            except Exception:
                time.sleep(0.5)
        if not sanatate:
            nu("API-ul de test nu a pornit. Ultimele linii din jurnalul lui:")
            api_log.flush()
            for line in (tmp / "api.log").read_text(encoding="utf-8", errors="replace").splitlines()[-8:]:
                scrie(f"      {line}")
            return 1
        ok("API-ul de test a pornit")
        are_cheie = bool(sanatate.get("claude"))
        if simulate:
            procese.append(subprocess.Popen([sys.executable, str(ROOT / "scripts" / "worker_demo.py"), "--pauza", "0.1",
                                             "--cozi", ",".join(simulate)],
                                            cwd=ROOT, env=env, stdout=worker_log, stderr=subprocess.STDOUT))
        if reale:
            procese.append(subprocess.Popen([sys.executable, "-c", WORKER_REAL, rurl, *reale],
                                            cwd=ROOT, env=env, stdout=worker_log, stderr=subprocess.STDOUT))

        # o randare Remotion durează 1–2 minute pe clip; separarea cu model, pe procesor, de câteva ori cât piesa
        limita = 900 if {"video", "gpu"} & set(reale) else 150

        def asteapta(track_id: str, minim: int, secunde: int | None = None) -> list[dict]:
            secunde = secunde or limita
            jobs: list[dict] = []
            for _ in range(secunde * 2):
                jobs = c.get(f"/tracks/{track_id}/jobs").json()
                if len(jobs) >= minim and all(j["status"] in ("done", "failed") for j in jobs):
                    break
                time.sleep(0.5)
            return jobs

        def rezumat(jobs: list[dict], ce: str) -> bool:
            rele = [j for j in jobs if j["status"] != "done" and j["kind"] != "radar_scan"]
            if not rele:
                ok(ce)
                return True
            for j in rele[:3]:
                nu(f"{ce}: job-ul „{j['kind']}” a rămas „{j['status']}” ({j.get('error') or j.get('step')})")
            return False

        # 1. încărcare
        master = wav_sintetic(24.0)
        rsp = c.post("/tracks", data={"title": "Noapte pe A2", "artist": "Artist Demo", "isrc": "ro-a12-26-00900"},
                     files={"master": ("master.wav", master, "audio/wav")})
        if rsp.status_code != 201:
            nu(f"Încărcarea masterului a răspuns {rsp.status_code}: {rsp.text[:200]}")
            return 1
        track = rsp.json()
        tid = track["id"]
        ok("Masterul s-a încărcat")
        rsp = c.post("/tracks", data={"title": "x", "artist": "y", "isrc": "greșit"}, files={"master": ("m.wav", master[:200], "audio/wav")})
        (ok if rsp.status_code == 422 else nu)(f"ISRC greșit e refuzat cu mesaj ({rsp.status_code})")

        # 2. analiză, piste, radar (radarul eșuat nu oprește restul: are verificarea lui)
        primele = asteapta(tid, 3)
        if not rezumat([j for j in primele if j["kind"] != "radar_scan"], "Analiza și separarea pistelor s-au terminat"):
            return 1
        radar_job = next((j for j in primele if j["kind"] == "radar_scan"), None)
        if radar_job and radar_job["status"] != "done":
            nu(f"Radarul pe piesa nou încărcată: „{radar_job['status']}” ({radar_job.get('error') or radar_job.get('step')})")
        t = c.get(f"/tracks/{tid}").json()
        (ok if t["bpm"] and t["key"] and abs((t["duration_sec"] or 0) - 24.0) < 0.5 else nu)(
            f"Piesa are tempo, tonalitate și durată: {t['bpm']} BPM, {t['key']}, {t['duration_sec']} s")
        radar = [v for v in c.get("/radar", params={"track_id": tid}).json()]
        if radar_job and radar_job["status"] == "done":
            (ok if radar else nu)(f"Radarul a găsit {len(radar)} variante neoficiale")

        # 3. variante și clipuri
        rsp = c.post(f"/tracks/{tid}/variants", json={"types": ["sped_up", "slowed_reverb"], "hook_langs": ["ro", "en"]})
        if rsp.status_code != 202:
            nu(f"Pornirea variantelor a răspuns {rsp.status_code}: {rsp.text[:200]}")
            return 1
        time.sleep(1)
        if not rezumat(asteapta(tid, 7), "Două variante și două clipuri s-au randat"):
            return 1
        variante = c.get(f"/tracks/{tid}/variants").json()
        durate = {v["type"]: v["duration_sec"] for v in variante}
        (ok if durate.get("sped_up", 0) < 24 < durate.get("slowed_reverb", 0) else nu)(
            f"Sped up e mai scurtă și slowed mai lungă decât originalul: {durate}")
        v0 = variante[0]
        intreg = c.get(f"/variants/{v0['id']}/audio")
        bucata = c.get(f"/variants/{v0['id']}/audio", headers={"Range": "bytes=0-99"})
        (ok if intreg.status_code == 200 and bucata.status_code == 206 and len(bucata.content) == 100 else nu)(
            f"Audio-ul se descarcă întreg și pe bucăți (pentru playerul de pe telefon): {intreg.status_code}, {bucata.status_code}")

        from demo_media import CLIP_MP4

        clipuri = c.get(f"/tracks/{tid}/clips").json()
        video = c.get(f"/clips/{clipuri[0]['id']}/video")
        thumb = c.get(f"/clips/{clipuri[0]['id']}/thumb")
        (ok if video.status_code == 200 and thumb.status_code == 200 and video.content[4:8] == b"ftyp" else nu)(
            f"Clipul și miniatura se descarcă ({len(video.content) // 1024} KB)")
        if "video" in reale:
            (ok if video.content != CLIP_MP4 else nu)("Clipul e randat de worker-ul video real (Remotion)")
        elif video.content == CLIP_MP4:
            info("Clipul e cel de rezervă, fără sunet: ffmpeg nu e instalat încă.")
        else:
            ok("Clipul e randat cu ffmpeg, cu hook-ul pe ecran și sunetul variantei")

        # 4. textele de la Claude
        from app.services.claude import fallback_copy

        de_rezerva = {h["text"] for vt in ("sped_up", "slowed_reverb") for h in fallback_copy(vt, ["ro", "en"]).model_dump()["hooks"]}
        hookuri = [h["text"] for cl in clipuri for h in cl["hooks"] if h["lang"] == "ro"]
        scrise_de_claude = any(h["text"] not in de_rezerva for cl in clipuri for h in cl["hooks"])
        if not are_cheie:
            info("Fără cheie Claude în .env: hook-urile sunt textele de rezervă.")
        elif scrise_de_claude:
            ok(f"Claude a scris hook-urile: „{hookuri[0]}”")
        else:
            api_log.flush()
            motiv = [ln for ln in (tmp / "api.log").read_text(encoding="utf-8", errors="replace").splitlines() if "Claude" in ln]
            nu("Cheia Claude e în .env, dar hook-urile sunt cele de rezervă. " + (motiv[-1][:300] if motiv else "Fără mesaj în jurnal."))
        (ok if all(len(h["text"]) <= 60 for cl in clipuri for h in cl["hooks"]) else nu)("Hook-urile au cel mult 60 de caractere")

        # 5. editarea unui clip: textul rămâne după randare
        cid = clipuri[0]["id"]
        rsp = c.patch(f"/clips/{cid}", json={"caption_cta": "text schimbat de om"})
        time.sleep(0.5)
        rezumat(asteapta(tid, 8), "Clipul editat s-a randat din nou")
        cl = c.get(f"/clips/{cid}").json()
        (ok if cl["status"] == "ready" and cl["caption_cta"] == "text schimbat de om" else nu)(
            f"Textul editat a rămas după randare (stare: {cl['status']})")

        # 6. regenerarea nu dublează clipurile
        c.post(f"/tracks/{tid}/variants", json={"types": ["sped_up"], "hook_langs": ["ro", "en"]})
        time.sleep(0.5)
        rezumat(asteapta(tid, 10), "Varianta regenerată și clipul ei s-au randat")
        (ok if len(c.get(f"/tracks/{tid}/clips").json()) == 2 else nu)("Regenerarea unei variante nu dublează clipurile")

        # 7. aprobarea artistului
        rsp = c.post(f"/tracks/{tid}/release/export")
        (ok if rsp.status_code == 409 else nu)(f"Pachetul e refuzat înainte de aprobare ({rsp.status_code})")
        aprobare = c.post(f"/tracks/{tid}/approval").json()
        variante = c.get(f"/tracks/{tid}/variants").json()
        rsp = c.post(f"/approvals/{aprobare['token']}", json={"decisions": [{"variant_id": v["id"], "decision": "approved"} for v in variante]})
        (ok if rsp.status_code == 200 and rsp.json()["submitted_at"] else nu)(f"Artistul a aprobat variantele ({rsp.status_code})")
        semnat = rsp.json() if rsp.status_code == 200 else {}
        if semnat.get("signature"):
            try:
                import base64

                from multivers_contracts import Approval
                from multivers_pqcrypto import sign as pq_sign

                from app.domain import approval_message

                mesaj = approval_message(Approval.model_validate(semnat))
                bun = pq_sign.verify(mesaj, base64.b64decode(semnat["signature"]), semnat["signer_key_id"])
                (ok if bun else nu)(f"Aprobarea e semnată ML-DSA, iar semnătura se verifică ({semnat['signer_key_id']})")
                fals = mesaj.replace(b'"approved"', b'"rejected"', 1)
                (ok if not pq_sign.verify(fals, base64.b64decode(semnat["signature"]), semnat["signer_key_id"]) else nu)(
                    "O aprobare modificată după semnare e respinsă")
            except Exception as exc:
                nu(f"Semnătura aprobării nu s-a putut verifica: {exc}")
        else:
            info("Aprobarea nu e semnată încă: lipsește packages/pqcrypto.")
        rsp2 = c.post(f"/approvals/{aprobare['token']}", json={"decisions": [{"variant_id": variante[0]["id"], "decision": "rejected"}]})
        (ok if rsp2.status_code == 409 else nu)(f"O aprobare trimisă nu mai poate fi schimbată ({rsp2.status_code})")

        # 8. pachetul de lansare
        rsp = c.post(f"/tracks/{tid}/release/export")
        if rsp.status_code != 202:
            nu(f"Exportul pachetului a răspuns {rsp.status_code}: {rsp.text[:200]}")
        else:
            time.sleep(0.5)
            rezumat(asteapta(tid, 11), "Pachetul de lansare s-a exportat")
            arhiva = c.get(f"/tracks/{tid}/release/download")
            if arhiva.status_code == 200:
                nume = zipfile.ZipFile(io.BytesIO(arhiva.content)).namelist()
                complet = "manifest.json" in nume and sum(n.startswith("audio/") for n in nume) == 2 and sum(n.startswith("clipuri/") for n in nume) == 2
                (ok if complet else nu)(f"ZIP-ul are manifestul, 2 fișiere audio și 2 clipuri: {nume}")
                if semnat.get("signature"):
                    z = zipfile.ZipFile(io.BytesIO(arhiva.content))
                    if "manifest.sig" not in nume:
                        nu("ZIP-ul nu are manifest.sig, deși aprobarea e semnată")
                    else:
                        try:
                            import base64

                            from multivers_pqcrypto import sign as pq_sign

                            bun = pq_sign.verify(z.read("manifest.json"), base64.b64decode(z.read("manifest.sig")), semnat["signer_key_id"])
                            (ok if bun else nu)("Manifestul din ZIP e semnat ML-DSA, iar semnătura se verifică")
                        except Exception as exc:
                            nu(f"Semnătura manifestului nu s-a putut verifica: {exc}")
            else:
                nu(f"Descărcarea pachetului a răspuns {arhiva.status_code}")

        # criptarea în plic, pe disc
        meta = sorted((tmp / "obiecte").rglob("master.wav.meta.json"))
        if meta:
            import json as _json

            criptat = _json.loads(meta[0].read_text(encoding="utf-8")).get("metadata", {}).get("mv-enc") == "pq1"
            brut = (meta[0].parent / "master.wav").read_bytes()
            if criptat and brut[:4] != b"RIFF":
                ok("Fișierele sunt criptate pe disc (ML-KEM-768 + X25519)")
            elif criptat:
                nu("Masterul e marcat criptat, dar pe disc pare WAV în clar")
            else:
                info("Fișierele sunt necriptate pe disc: lipsește packages/pqcrypto.")

        # 9. restul ecranelor
        for cale, ce in (("/tracks", "Catalogul"), ("/goldmine", "Mina de aur"), ("/radar", "Radarul"),
                         (f"/mashups/fits?track_a_id={tid}", "Potrivirile pentru mashup"), (f"/tracks/{tid}/release", "Pagina de lansare")):
            rsp = c.get(cale)
            (ok if rsp.status_code == 200 else nu)(f"{ce} răspunde ({rsp.status_code})")
    finally:
        for p in procese:
            p.terminate()
        for p in procese:
            try:
                p.wait(timeout=10)
            except Exception:
                p.kill()
        api_log.close()
        worker_log.close()
        if ESECURI:
            for nume in ("api.log", "worker.log"):
                text = (tmp / nume).read_text(encoding="utf-8", errors="replace").strip().splitlines()
                if text:
                    scrie(f"\n--- ultimele linii din {nume}:")
                    for line in text[-12:]:
                        scrie(f"    {line}")
        try:
            r.flushdb()
        except Exception:
            pass
        shutil.rmtree(tmp, ignore_errors=True)
        scrie("")
        scrie("Totul merge." if not ESECURI else f"{ESECURI} verificări au picat. Vezi liniile cu NU.")
        try:
            (ROOT / "data").mkdir(exist_ok=True)
            (ROOT / "data" / "verificare.txt").write_text("\n".join(LINII) + "\n", encoding="utf-8")
        except Exception:
            pass
    return 1 if ESECURI else 0


if __name__ == "__main__":
    sys.exit(main())
