"""Comenzile worker-ului audio. Din rădăcina repo-ului, cu .venv-ul activ:

    python -m multivers_audio verifica            ce placă video vede, ce motor de separare va folosi, cât de repede
    python -m multivers_audio modele              descarcă modelele de separare (reia dacă pică rețeaua)
    python -m multivers_audio worker              pornește worker-ul pe cozile gpu și audio
    python -m multivers_audio separa piesa.wav    separă un fișier de pe disc, fără API (pentru ascultat rezultatul)
"""

import argparse
import logging
import os
import shutil
import sys
import time
from pathlib import Path

from multivers_contracts.storage import repo_root

from . import SR, AudioError, models, synth
from . import separate as separation
from .audio_io import decode, duration_sec, encode_wav

QUEUES = ("gpu", "audio")


def load_env() -> None:
    """Citește .env din rădăcina repo-ului, fără să suprascrie variabilele deja setate."""
    path = repo_root() / ".env"
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())


def gpu_lines() -> list[str]:
    """Ce vede PyTorch: versiunea, placa și memoria ei."""
    try:
        import torch
    except ImportError:
        return ["PyTorch: nu e instalat"]
    lines = [f"PyTorch {torch.__version__} (CUDA din pachet: {getattr(torch.version, 'cuda', None) or 'fără'})"]
    if torch.cuda.is_available():
        props = torch.cuda.get_device_properties(0)
        lines.append(f"Placa video: {props.name}, {props.total_memory / 2**30:.1f} GB")
    return lines


def show_progress(name: str, done: int, total: int) -> None:
    percent = 100 * done // total if total else 0
    print(f"\r  {name}: {done / 2**20:.0f} din {total / 2**20:.0f} MB ({percent} %)   ", end="", flush=True)


def cmd_verifica(args: argparse.Namespace) -> int:
    for line in gpu_lines():
        print(line)
    problem = separation.cuda_problem()
    print("Placa video: gata de lucru" if problem is None else f"Placa video: nu. {problem}")
    print(f"ffmpeg: {shutil.which('ffmpeg') or 'lipsește din PATH (separarea cu model nu pornește fără el)'}")
    print(f"Modele în: {models.model_dir()}")
    for label, model in (("placa video", models.GPU_MODEL), ("procesor", models.CPU_MODEL)):
        print(f"  {label}: {model} · {'pe disc' if models.is_present(model) else 'lipsește (se descarcă la prima pornire)'}")
    if args.rapid:
        return 0
    print(f"Încarc motorul de separare (MULTIVERS_SEPARARE={separation.mode()})...")
    started = time.perf_counter()
    try:
        name = separation.engine_name()
    except AudioError as exc:
        print(f"Nu a pornit: {exc}")
        return 1
    print(f"Motor: {name} (pornit în {time.perf_counter() - started:.1f} s)")
    for note in separation.notes():
        print(f"  n-a mers · {note}")
    if name == "simplu":
        print("ATENȚIE: fără model, acapella și karaoke nu sunt separări adevărate.")
        return 1
    clip = synth.song(128, args.secunde)
    stems = separation.separate(clip)
    speed = args.secunde / stems.seconds
    print(f"Viteză: {args.secunde:.0f} s de muzică în {stems.seconds:.1f} s (de {speed:.1f} ori timpul real). "
          f"O piesă de 3 minute: cam {180 / speed:.0f} s.")
    return 0


def cmd_modele(args: argparse.Namespace) -> int:
    wanted = [models.GPU_MODEL, models.CPU_MODEL] if args.toate else (
        [models.CPU_MODEL] if args.cpu else [models.GPU_MODEL] if args.gpu else
        [models.GPU_MODEL if separation.cuda_problem() is None else models.CPU_MODEL])
    for model in wanted:
        print(f"{model}:")
        try:
            models.ensure(model, progress=show_progress)
        except AudioError as exc:
            print(f"\n{exc}")
            return 1
        print("\n  pe disc, verificat")
    return 0


def cmd_separa(args: argparse.Namespace) -> int:
    source = Path(args.fisier)
    audio = decode(source.read_bytes())
    if args.secunde:
        audio = audio[:, : int(args.secunde * SR)]
    out = Path(args.out) if args.out else source.parent
    out.mkdir(parents=True, exist_ok=True)
    print(f"Motor: {separation.engine_name()}")
    stems = separation.separate(audio, lambda f: print(f"\r  {100 * f:.0f} %  ", end="", flush=True))
    print(f"\r{duration_sec(audio):.0f} s de muzică în {stems.seconds:.1f} s "
          f"(de {duration_sec(audio) / stems.seconds:.1f} ori timpul real), motor {stems.engine}")
    for name, stem in (("voce", stems.vocals), ("instrumental", stems.instrumental)):
        target = out / f"{source.stem} ({name}).wav"
        target.write_bytes(encode_wav(stem, "FLOAT"))
        print(f"  {target}")
    return 0


def cmd_worker(args: argparse.Namespace) -> int:
    import redis
    from rq import Queue, SimpleWorker

    queues = [q.strip() for q in args.cozi.split(",") if q.strip()]
    unknown = [q for q in queues if q not in QUEUES]
    if unknown:
        print(f"Cozi necunoscute: {', '.join(unknown)}. Worker-ul audio ascultă: {', '.join(QUEUES)}.")
        return 2
    url = (os.environ.get("REDIS_URL") or "redis://127.0.0.1:6379/0").replace("//localhost", "//127.0.0.1")
    connection = redis.Redis.from_url(url)
    connection.ping()
    if "gpu" in queues and not args.fara_incalzire:
        print("Încarc modelul de separare, ca primul job să nu aștepte...", flush=True)
        try:
            print(f"Motor de separare: {separation.engine_name()}", flush=True)
        except AudioError as exc:
            print(f"Modelul nu a pornit: {exc}", flush=True)
            return 1
        for note in separation.notes():
            print(f"  n-a mers · {note}", flush=True)
    print(f"Worker audio pe cozile: {', '.join(queues)}. Oprește-l cu Ctrl+C.", flush=True)
    # SimpleWorker: job-urile rulează în acest proces, deci modelul rămâne încărcat între ele
    # (și merge pe Windows, unde RQ nu poate porni un proces nou pentru fiecare job)
    worker = SimpleWorker([Queue(q, connection=connection) for q in queues], connection=connection)
    worker.work(burst=args.burst, logging_level="WARNING")
    return 0


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    except Exception:
        pass
    parser = argparse.ArgumentParser(prog="python -m multivers_audio", description="Worker-ul audio Multivers.")
    sub = parser.add_subparsers(dest="comanda", required=True)
    p = sub.add_parser("verifica", help="Placa video, modelele și viteza separării.")
    p.add_argument("--rapid", action="store_true", help="Doar ce e instalat, fără să încarce modelul.")
    p.add_argument("--secunde", type=float, default=30.0, help="Lungimea probei de viteză. Implicit 30.")
    p.set_defaults(run=cmd_verifica)
    p = sub.add_parser("modele", help="Descarcă modelele de separare.")
    p.add_argument("--gpu", action="store_true", help="Modelul pentru placa video (639 MB).")
    p.add_argument("--cpu", action="store_true", help="Modelul pentru procesor (64 MB).")
    p.add_argument("--toate", action="store_true", help="Amândouă.")
    p.set_defaults(run=cmd_modele)
    p = sub.add_parser("separa", help="Separă un WAV sau FLAC de pe disc.")
    p.add_argument("fisier")
    p.add_argument("--out", help="Folderul pentru piste. Implicit: lângă fișier.")
    p.add_argument("--secunde", type=float, help="Doar primele N secunde.")
    p.set_defaults(run=cmd_separa)
    p = sub.add_parser("worker", help="Pornește worker-ul RQ.")
    p.add_argument("--cozi", default=",".join(QUEUES), help="Cozile ascultate, cu virgulă. Implicit: gpu,audio.")
    p.add_argument("--burst", action="store_true", help="Se oprește când cozile sunt goale (pentru teste).")
    p.add_argument("--fara-incalzire", action="store_true", help="Nu încărca modelul înainte de primul job.")
    p.set_defaults(run=cmd_worker)
    args = parser.parse_args(argv)
    load_env()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    for noisy in ("numba", "audio_separator", "rq.worker"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    try:
        return args.run(args)
    except AudioError as exc:
        print(str(exc))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
