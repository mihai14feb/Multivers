"""Modelele de separare: unde stau pe disc și descărcarea lor, cu reluare dacă pică rețeaua.

Fișierele sunt mari (639 MB cel pentru placa video), iar biblioteca audio-separator le ia de la capăt
la fiecare întrerupere. Aici descărcarea continuă de unde a rămas și verifică fișierul la final (SHA-256).
"""

import hashlib
import os
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from multivers_contracts.storage import repo_root

from . import AudioError

MIRROR = "https://github.com/nomadkaraoke/python-audio-separator/releases/download/model-configs"
UVR = "https://github.com/TRvlvr/model_repo/releases/download/all_public_uvr_models"
UVR_DATA = "https://raw.githubusercontent.com/TRvlvr/application_data/main"


@dataclass(frozen=True)
class ModelFile:
    name: str
    size: int
    sha256: str
    urls: tuple[str, ...]


def _file(name: str, size: int, sha256: str) -> ModelFile:
    return ModelFile(name, size, sha256, (f"{MIRROR}/{name}", f"{UVR}/{name}"))


# BS-RoFormer: cea mai curată voce (SDR 12,98), dar are nevoie de placă video
GPU_MODEL = "model_bs_roformer_ep_317_sdr_12.9755.ckpt"
# MDX-Net Voc FT: de zece ori mai mic, merge pe procesor într-un timp rezonabil
CPU_MODEL = "UVR-MDX-NET-Voc_FT.onnx"

FILES: dict[str, tuple[ModelFile, ...]] = {
    GPU_MODEL: (
        _file(GPU_MODEL, 639331213, "5b84f37e8d444c8cb30c79d77f613a41c05868ff9c9ac6c7049c00aefae115aa"),
        ModelFile("model_bs_roformer_ep_317_sdr_12.9755.yaml", 2273,
                  "2bfdd16c656bd9519aba757cc4f8834b7ede675eb1e00ec4772d74ae1c41af7f",
                  (f"{MIRROR}/model_bs_roformer_ep_317_sdr_12.9755.yaml",
                   f"{UVR}/model_bs_roformer_ep_317_sdr_12.9755.yaml")),
    ),
    CPU_MODEL: (_file(CPU_MODEL, 66762490, "534b2070fcc7df514b13ef660dc8cbb328679c2374d04354a5c42bb14ecce111"),),
}

# liste mici pe care biblioteca le citește la fiecare încărcare de model; fără ele nu pornește fără internet
LISTS = {
    "download_checks.json": f"{UVR_DATA}/filelists/download_checks.json",
    "vr_model_data.json": f"{UVR_DATA}/vr_model_data/model_data_new.json",
    "mdx_model_data.json": f"{UVR_DATA}/mdx_model_data/model_data_new.json",
}


def model_dir() -> Path:
    """`MULTIVERS_MODELE` sau `data/modele` din rădăcina repo-ului (ignorat de git)."""
    custom = os.environ.get("MULTIVERS_MODELE")
    path = Path(custom) if custom else repo_root() / "data" / "modele"
    path.mkdir(parents=True, exist_ok=True)
    return path


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def is_present(model: str, directory: Path | None = None) -> bool:
    """Toate fișierele modelului sunt pe disc, la mărimea corectă (verificarea rapidă, fără SHA-256)."""
    directory = directory or model_dir()
    return all((directory / f.name).is_file() and (directory / f.name).stat().st_size == f.size for f in FILES[model])


def fetch(url: str, target: Path, size: int | None = None, progress: Callable[[int, int], None] | None = None,
          timeout: float = 60.0) -> None:
    """Descarcă `url` în `target`. Dacă există deja `target.part`, continuă de unde a rămas."""
    part = target.with_name(target.name + ".part")
    have = part.stat().st_size if part.exists() else 0
    if size and have > size:
        part.unlink()
        have = 0
    if not (size and have == size):
        request = urllib.request.Request(url, headers={"User-Agent": "multivers-audio", **({"Range": f"bytes={have}-"} if have else {})})
        with urllib.request.urlopen(request, timeout=timeout) as response:
            resumed = response.status == 206
            total = size or (int(response.headers.get("Content-Length") or 0) + (have if resumed else 0))
            with part.open("ab" if resumed else "wb") as out:
                done = have if resumed else 0
                while block := response.read(1 << 20):
                    out.write(block)
                    done += len(block)
                    if progress:
                        progress(done, total)
    os.replace(part, target)


def download(file: ModelFile, directory: Path, progress: Callable[[int, int], None] | None = None,
             attempts: int = 8) -> Path:
    """Aduce un fișier de model, încercând pe rând sursele și reluând după întreruperi."""
    target = directory / file.name
    if target.is_file() and target.stat().st_size == file.size:
        return target
    last: Exception | None = None
    for attempt in range(attempts):
        url = file.urls[attempt % len(file.urls)]
        try:
            fetch(url, target, file.size, progress)
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as exc:
            last = exc
            continue
        if sha256(target) == file.sha256:
            return target
        target.unlink()  # fișier stricat pe drum: îl luăm de la capăt
        last = AudioError(f"{file.name} a ajuns stricat.")
    raise AudioError(f"Modelul {file.name} nu a putut fi descărcat ({last}). Verifică internetul și rulează din nou.")


def ensure(model: str, directory: Path | None = None, progress: Callable[[str, int, int], None] | None = None) -> None:
    """Descarcă tot ce îi trebuie modelului, dacă lipsește. Listele mici sunt aduse o singură dată."""
    directory = directory or model_dir()
    for file in FILES[model]:
        download(file, directory, (lambda done, total, name=file.name: progress(name, done, total)) if progress else None)
    for name, url in LISTS.items():
        if not (directory / name).is_file():
            try:
                fetch(url, directory / name)
            except (urllib.error.URLError, TimeoutError, ConnectionError, OSError):
                pass  # biblioteca le cere și ea la încărcare; dacă nici atunci nu merge, eroarea apare acolo
