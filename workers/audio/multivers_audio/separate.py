"""Separarea vocii de instrumental.

Trei motoare, de la cel mai bun la cel care merge oriunde:

- `gpu`: BS-RoFormer pe placa video (CUDA). Precizia și lungimea ferestrei se aleg la pornire, după o probă
  pe placa din calculator: cea mai bună treaptă care încape în memoria video și merge repede;
- `cpu`: MDX-Net Voc FT pe procesor;
- `simplu`: fără model, din ce e pe centrul imaginii stereo. Se aude clar că nu e o separare adevărată;
  există ca drumul să nu se oprească atunci când modelul nu poate fi încărcat.

`MULTIVERS_SEPARARE` alege motorul: `auto` (implicit: cel mai bun care pornește), `gpu`, `cpu` sau `simplu`.
Modelul se încarcă o singură dată pe proces și rămâne în memorie între job-uri.
"""

import json
import logging
import os
import shutil
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from scipy.signal import butter, sosfiltfilt

from . import SR, AudioError, models, synth

log = logging.getLogger("multivers_audio.separate")

Progress = Callable[[float], None]
MODES = ("auto", "gpu", "cpu", "simplu")
# câte ferestre suprapuse acoperă fiecare moment: 2 e de două ori mai rapid decât 4 și diferența nu se aude într-un clip
GPU_OVERLAP = 2
# sub viteza asta (× timpul real) placa video aproape sigur nu mai are memorie și driverul a mutat modelul pe RAM:
# atunci totul merge de zeci de ori mai încet, nu cu puțin. O placă slabă, dar sănătoasă, trece ușor de prag.
MIN_GPU_SPEED = 1.5
# peste atât din memoria plăcii, pe Windows driverul începe să mute pe RAM, fără eroare, și totul se târăște
MEMORY_LIMIT = 0.93


@dataclass(frozen=True)
class Rung:
    """O treaptă de lucru pe placa video: precizia calculului și lungimea ferestrei modelului."""

    precision: str  # fp16 (jumătate de precizie, jumătate din memorie), autocast sau fp32
    segment: int | None = None  # None = fereastra de 8 s a modelului; 401 = 4 s; 256 = 2,5 s

    @property
    def text(self) -> str:
        seconds = {None: "8 s", 401: "4 s", 256: "2,5 s"}.get(self.segment, f"{self.segment} cadre")
        return f"{self.precision}, ferestre de {seconds}"


# de la cea mai bună calitate la cea mai puțină memorie
LADDER = tuple(Rung(precision, segment) for segment in (None, 401, 256) for precision in ("fp16", "autocast", "fp32"))


class MemoryProblem(AudioError):
    """Treapta nu încape în memoria plăcii video."""
WARMUP_SEC = 12.0  # peste 10 s, ca proba să treacă prin aceleași ferestre de 8 s ca o piesă adevărată


@dataclass(frozen=True)
class Stems:
    vocals: np.ndarray
    instrumental: np.ndarray
    engine: str  # numele motorului care a lucrat, pentru jurnal și pentru cheia din cache
    seconds: float


# --------------------------------------------------------------------------- motorul simplu (fără model)


def simple(audio: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Vocea aproximată din centrul imaginii stereo, între 150 Hz și 7 kHz. Instrumentalul e restul."""
    mid = audio.mean(axis=0)
    band = butter(4, [150.0, 7000.0], btype="bandpass", fs=SR, output="sos")
    voice = sosfiltfilt(band, mid).astype(np.float32)
    vocals = np.stack([voice, voice])
    return vocals, (audio - vocals).astype(np.float32)


# --------------------------------------------------------------------------- progresul


class _Hook:
    """Biblioteca arată progresul doar cu tqdm, în consolă. Îl prindem de acolo, ca să ajungă în interfață."""

    lock = threading.Lock()
    callback: Progress | None = None
    installed = False

    @classmethod
    def tqdm(cls, iterable=None, *args, **kwargs):
        items = list(iterable) if iterable is not None else []
        total = len(items)
        for index, item in enumerate(items):
            yield item
            callback = cls.callback
            if callback and total:
                try:
                    callback((index + 1) / total)
                except Exception:  # progresul nu are voie să oprească separarea
                    log.debug("raportarea progresului a eșuat", exc_info=True)

    @classmethod
    def install(cls) -> None:
        if cls.installed:
            return
        from audio_separator.separator.architectures import mdx_separator, mdxc_separator

        for module in (mdx_separator, mdxc_separator):
            if hasattr(module, "tqdm"):
                module.tqdm = cls.tqdm
        cls.installed = True


# --------------------------------------------------------------------------- motorul cu model


def cuda_problem() -> str | None:
    """None dacă placa video poate rula modelul; altfel, motivul, pe înțeles."""
    try:
        import torch
    except ImportError:
        return "PyTorch nu e instalat."
    if not torch.cuda.is_available():
        built = getattr(torch.version, "cuda", None)
        return ("PyTorch e instalat fără CUDA (varianta pentru procesor)." if not built
                else "PyTorch are CUDA, dar nu vede nicio placă NVIDIA (driver vechi sau placă lipsă).")
    try:  # o placă prea nouă pentru acest PyTorch apare ca disponibilă, dar pică la primul calcul
        x = torch.randn(1, 2, 4096, device="cuda")
        y = torch.stft(x[0], 1024, window=torch.hann_window(1024, device="cuda"), return_complex=True)
        z = torch.nn.functional.conv1d(x, torch.randn(2, 2, 9, device="cuda"))
        if not (bool(torch.isfinite(y.abs()).all()) and bool(torch.isfinite(z).all())):
            return "Placa video a întors valori greșite la calculul de probă."
    except Exception as exc:
        return f"Placa video nu poate rula acest PyTorch: {exc}"
    return None


def tune_cuda() -> None:
    """Setările care fac inferența mai rapidă fără să schimbe rezultatul auzit."""
    import torch

    torch.backends.cudnn.benchmark = True  # ferestrele au mereu aceeași mărime: cuDNN alege o dată cel mai rapid algoritm
    torch.backends.cuda.matmul.allow_tf32 = True
    torch.backends.cudnn.allow_tf32 = True
    torch.set_float32_matmul_precision("high")


class ModelEngine:
    """Un model încărcat, gata de separări repetate."""

    def __init__(self, model: str, device: str, precision: str = "fp32", overlap: int | None = None,
                 segment: int | None = None) -> None:
        """`segment` scurtează fereastra modelului (801 = 8 s, cât a fost antrenat): mai puțină memorie video."""
        if not shutil.which("ffmpeg"):
            raise AudioError("ffmpeg lipsește din PATH; biblioteca de separare nu pornește fără el.")
        try:
            from audio_separator.separator import Separator
        except ImportError as exc:
            raise AudioError(f"Biblioteca de separare nu e instalată ({exc}). Vezi workers/audio/README.md.") from exc
        _Hook.install()
        self.model, self.device, self.precision, self.segment = model, device, precision, segment
        mdxc = {"segment_size": segment or 256, "override_model_segment_size": segment is not None, "batch_size": 1,
                "overlap": overlap, "pitch_shift": 0}
        sep = Separator(log_level=logging.WARNING, model_file_dir=str(models.model_dir()),
                        normalization_threshold=1.0,  # nu schimba volumul: vocea + instrumentalul trebuie să dea piesa
                        use_native_fp16=precision == "fp16", use_autocast=precision == "autocast", mdxc_params=mdxc)
        if device == "cpu":
            sep.torch_device = sep.torch_device_cpu
            sep.onnx_execution_provider = ["CPUExecutionProvider"]
        elif str(sep.torch_device) != "cuda":
            raise AudioError("Biblioteca de separare nu a găsit placa video.")
        try:
            sep.load_model(model_filename=model)
        except SystemExit as exc:  # biblioteca oprește tot procesul când modelul nu se încarcă
            raise AudioError(f"Modelul {model} nu s-a încărcat (cod {exc.code}).") from exc
        self.sep = sep
        self.effective = str(getattr(sep, "effective_precision", precision))

    @property
    def label(self) -> str:
        """Pentru interfață: „placa video” sau „procesor”."""
        return "placa video" if self.device == "cuda" else "procesor"

    @property
    def name(self) -> str:
        window = f":{self.segment}" if self.segment else ""
        return f"{'gpu' if self.device == 'cuda' else 'cpu'}:{self.model.rsplit('.', 1)[0]}:{self.effective}{window}"

    def run(self, audio: np.ndarray, progress: Progress | None = None) -> tuple[np.ndarray, np.ndarray]:
        peak = float(np.abs(audio).max())
        scale = peak if peak > 1.0 else 1.0  # peste 1.0 biblioteca ar coborî singură volumul
        with _Hook.lock:
            _Hook.callback = progress
            try:
                out = self.sep.separate_numpy(np.ascontiguousarray((audio / scale).T), SR)
            except SystemExit as exc:
                raise AudioError(f"Separarea s-a oprit (cod {exc.code}).") from exc
            finally:
                _Hook.callback = None
        vocals = _fit(out.get("Vocals"), audio.shape[-1]) * scale
        if not np.isfinite(vocals).all():
            raise AudioError("Modelul a întors valori greșite (NaN).")
        return vocals.astype(np.float32), (audio - vocals).astype(np.float32)  # restul piesei, exact


def _fit(stem: np.ndarray | None, length: int) -> np.ndarray:
    """(n, 2) de la bibliotecă → (2, length)."""
    if stem is None:
        raise AudioError("Modelul nu a întors pista de voce.")
    stem = np.asarray(stem, dtype=np.float32).T[:, :length]
    if stem.shape[-1] < length:
        stem = np.pad(stem, ((0, 0), (0, length - stem.shape[-1])))
    return stem


def warm_up(engine: ModelEngine) -> float:
    """Două separări scurte: prima plătește costurile de pornire, a doua dă viteza reală (× timpul real)."""
    clip = synth.song(128, WARMUP_SEC)
    engine.run(clip)  # aruncă eroare dacă modelul pică sau întoarce NaN
    start = time.perf_counter()
    engine.run(clip)
    return WARMUP_SEC / (time.perf_counter() - start)


def gpu_probe(engine: ModelEngine) -> float:
    """Proba de încălzire pe placa video, cu memoria măsurată. Întoarce viteza."""
    import torch

    torch.cuda.reset_peak_memory_stats()
    speed = warm_up(engine)
    used, total = torch.cuda.max_memory_allocated(), torch.cuda.get_device_properties(0).total_memory
    if used > MEMORY_LIMIT * total:
        raise MemoryProblem(f"are nevoie de {used / 2**30:.1f} GB din {total / 2**30:.1f} GB de memorie video")
    return speed


def is_memory_error(exc: BaseException) -> bool:
    return isinstance(exc, MemoryProblem) or type(exc).__name__ == "OutOfMemoryError" or "out of memory" in str(exc).lower()


def climb(ladder, build: Callable[[Rung], "ModelEngine"], probe: Callable[["ModelEngine"], float],
          min_speed: float = MIN_GPU_SPEED, release: Callable[[], None] = lambda: None):
    """Încearcă treptele pe rând și o întoarce pe prima care merge repede: (motor, treaptă, viteză, ce n-a mers).

    O treaptă care nu încape în memorie (sau merge suspect de încet) le scoate din joc pe toate cu aceeași fereastră:
    următoarea încercare e cu o fereastră mai scurtă. Dacă niciuna nu atinge `min_speed`, rămâne cea mai rapidă
    care a mers măcar în timp real.
    """
    errors: list[str] = []
    too_big: set[int | None] = set()
    slow: tuple[Rung, float] | None = None
    for rung in ladder:
        if rung.segment in too_big:
            continue
        engine = None
        try:
            engine = build(rung)
            speed = probe(engine)
        except Exception as exc:
            errors.append(f"{rung.text}: {exc}")
            if is_memory_error(exc):
                too_big.add(rung.segment)
            engine = None
            release()
            continue
        if speed >= min_speed:
            return engine, rung, speed, errors
        errors.append(f"{rung.text}: doar de {speed:.1f} ori timpul real")
        if slow is None or speed > slow[1]:
            slow = (rung, speed)
        too_big.add(rung.segment)
        engine = None
        release()
    if slow and slow[1] >= 1.0:
        return build(slow[0]), slow[0], slow[1], errors
    raise AudioError("Modelul nu a pornit pe placa video. " + " | ".join(errors))


# --------------------------------------------------------------------------- alegerea motorului


def mode() -> str:
    value = os.environ.get("MULTIVERS_SEPARARE", "auto").strip().lower()
    if value not in MODES:
        raise AudioError(f"MULTIVERS_SEPARARE={value!r} nu există. Alege dintre: {', '.join(MODES)}.")
    return value


def overlap() -> int:
    try:
        return min(8, max(2, int(os.environ.get("MULTIVERS_SEPARARE_OVERLAP", GPU_OVERLAP))))
    except ValueError:
        return GPU_OVERLAP


def _build_gpu(rung: Rung) -> ModelEngine:
    engine = ModelEngine(models.GPU_MODEL, "cuda", rung.precision, overlap(), rung.segment)
    if rung.precision != "fp32" and engine.effective == "fp32":
        raise AudioError("biblioteca a refuzat această precizie pentru model")
    return engine


def _gpu_id() -> dict:
    import torch

    props = torch.cuda.get_device_properties(0)
    return {"gpu": props.name, "memory": props.total_memory, "torch": torch.__version__, "overlap": overlap()}


def _memo_path():
    return models.model_dir() / "treapta.json"


def remembered_rung() -> Rung | None:
    """Treapta aleasă data trecută pe aceeași placă, ca repornirea worker-ului să nu mai urce toată scara."""
    try:
        saved = json.loads(_memo_path().read_text(encoding="utf-8"))
        if {k: saved.get(k) for k in ("gpu", "memory", "torch", "overlap")} == _gpu_id():
            return Rung(saved["precision"], saved["segment"])
    except Exception:
        pass
    return None


def forced_rung() -> Rung | None:
    """`MULTIVERS_SEPARARE_TREAPTA=fp16:401` sare peste probă și fixează treapta (pentru depanare)."""
    value = os.environ.get("MULTIVERS_SEPARARE_TREAPTA", "").strip().lower()
    if not value:
        return None
    precision, _, segment = value.partition(":")
    if precision not in ("fp16", "autocast", "fp32") or (segment and not segment.isdigit()):
        raise AudioError("MULTIVERS_SEPARARE_TREAPTA se scrie ca fp16, autocast:401 sau fp32:256.")
    return Rung(precision, int(segment) if segment else None)


def _gpu_engine(below: Rung | None = None) -> ModelEngine:
    """BS-RoFormer pe placa video, pe cea mai bună treaptă care trece proba. `below`: doar ferestre mai scurte decât ea."""
    problem = cuda_problem()
    if problem:
        raise AudioError(problem)
    models.ensure(models.GPU_MODEL)
    tune_cuda()
    forced = forced_rung()
    if forced and below is None:
        engine = _build_gpu(forced)
        log.info("Separare pe placa video, treaptă fixată: %s.", forced.text)
        return engine
    ladder = list(LADDER)
    if below is not None:
        ladder = [r for r in ladder if (r.segment or 801) < (below.segment or 801)]
    elif (known := remembered_rung()) in ladder:
        ladder.remove(known)
        ladder.insert(0, known)
    engine, rung, speed, errors = climb(ladder, _build_gpu, gpu_probe, release=_free_cuda)
    for error in errors:
        log.warning("Placa video · %s", error)
    log.info("Separare pe placa video (%s): de %.0f ori mai repede decât timpul real.", rung.text, speed)
    try:
        _memo_path().write_text(json.dumps({**_gpu_id(), "precision": rung.precision, "segment": rung.segment}), encoding="utf-8")
    except Exception:
        pass
    return engine


def _cpu_engine() -> ModelEngine:
    models.ensure(models.CPU_MODEL)
    engine = ModelEngine(models.CPU_MODEL, "cpu")  # fără probă de încălzire: pe procesor ar costa cât o jumătate de piesă
    log.info("Separare pe procesor, cu modelul %s.", models.CPU_MODEL)
    return engine


def _free_cuda() -> None:
    try:
        import gc

        import torch

        gc.collect()
        torch.cuda.empty_cache()
    except Exception:
        pass


def _replace_engine(failed: ModelEngine) -> ModelEngine:
    """Motorul de după cel care a cedat: aceeași placă cu ferestre mai scurte; dacă nu se poate, procesorul."""
    global _engine
    with _engine_lock:
        _engine = None
    del failed.sep  # eliberează modelul din memoria video înainte să încărcăm altul
    _free_cuda()
    try:
        replacement = _gpu_engine(below=Rung(failed.precision, failed.segment))
    except Exception as exc:
        if mode() == "gpu":
            raise AudioError(f"Separarea pe placa video nu a mers nici cu ferestre mai scurte: {exc}") from exc
        log.warning("Nici cu ferestre mai scurte: %s. Trec pe procesor.", exc)
        _free_cuda()
        replacement = _cpu_engine()
    with _engine_lock:
        _engine = replacement
    return replacement


_engine: ModelEngine | None = None
_engine_mode: str | None = None
_engine_lock = threading.Lock()
_notes: list[str] = []


def engine() -> ModelEngine | None:
    """Motorul cu model pentru modul curent, încărcat o singură dată. None înseamnă motorul simplu."""
    global _engine, _engine_mode
    wanted = mode()
    with _engine_lock:
        if _engine_mode == wanted:
            return _engine
        _notes.clear()
        chosen: ModelEngine | None = None
        if wanted in ("auto", "gpu"):
            try:
                chosen = _gpu_engine()
            except Exception as exc:
                if wanted == "gpu":
                    raise AudioError(f"Separarea pe placa video nu a pornit: {exc}") from exc
                _notes.append(f"placa video: {exc}")
        if chosen is None and wanted in ("auto", "cpu"):
            try:
                chosen = _cpu_engine()
            except Exception as exc:
                if wanted == "cpu":
                    raise AudioError(f"Separarea pe procesor nu a pornit: {exc}") from exc
                _notes.append(f"procesor: {exc}")
        if chosen is None and wanted == "auto":
            log.warning("Niciun model de separare nu a pornit (%s). Folosesc separarea simplă, fără model.",
                        "; ".join(_notes))
        _engine, _engine_mode = chosen, wanted
        return chosen


def notes() -> list[str]:
    """De ce nu au pornit motoarele mai bune, dacă a fost cazul."""
    return list(_notes)


def engine_name() -> str:
    current = engine()
    return current.name if current else "simplu"


def reset() -> None:
    """Uită motorul încărcat (pentru teste și după schimbarea variabilelor de mediu)."""
    global _engine, _engine_mode
    with _engine_lock:
        _engine, _engine_mode = None, None
        _notes.clear()
    _free_cuda()


def separate(audio: np.ndarray, progress: Progress | None = None) -> Stems:
    """Stereo (2, n) → voce și instrumental, la aceeași lungime. Vocea plus instrumentalul dau exact piesa."""
    current = engine()
    start = time.perf_counter()
    if current is None:
        vocals, instrumental = simple(audio)
        return Stems(vocals, instrumental, "simplu", time.perf_counter() - start)
    try:
        vocals, instrumental = current.run(audio, progress)
    except Exception as exc:
        if current.device != "cuda":
            raise
        # placa video a cedat la o piesă adevărată (de obicei memorie): nu pierdem job-ul
        log.warning("Separarea pe placa video a eșuat (%s). Încerc cu mai puțină memorie.", exc)
        current = _replace_engine(current)
        vocals, instrumental = current.run(audio, progress)
    return Stems(vocals, instrumental, current.name, time.perf_counter() - start)
