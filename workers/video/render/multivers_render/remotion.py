"""Pornește randarea Remotion (node/render.mjs) și urmărește progresul."""

import json
import os
import shutil
import subprocess
import threading
from collections.abc import Callable
from pathlib import Path

from multivers_contracts.enums import TemplateStyle
from multivers_contracts.storage import repo_root

# Compoziția Remotion a fiecărui stil din contract.
COMPOSITIONS: dict[TemplateStyle, str] = {
    TemplateStyle.hook_mare: "HookMare",
    TemplateStyle.versuri_pe_ecran: "VersuriPeEcran",
    TemplateStyle.inainte_dupa: "InainteDupa",
    TemplateStyle.reactie: "Reactie",
}
DEFAULT_COMPOSITION = "HookMare"

class ToolMissing(RuntimeError):
    """Lipsește un program de pe calculator. Mesajul spune ce să instalezi."""


TOOLS = {
    "node": "Node.js nu e instalat sau nu e în PATH. Instalează Node 22 și repornește worker-ul.",
    "ffmpeg": "ffmpeg nu e instalat sau nu e în PATH. Instalează ffmpeg și repornește worker-ul.",
    "ffprobe": "ffprobe nu e în PATH. Vine împreună cu ffmpeg; verifică instalarea și repornește worker-ul.",
}


def require_tools() -> None:
    for tool, message in TOOLS.items():
        if shutil.which(tool) is None:
            raise ToolMissing(message)


def render_timeout() -> float:
    """Cât poate dura o randare, în secunde (MULTIVERS_RENDER_TIMEOUT, implicit 10 minute)."""
    return float(os.environ.get("MULTIVERS_RENDER_TIMEOUT") or 600)


SCRIPT = Path(__file__).resolve().parent.parent / "node" / "render.mjs"


def composition_for(style: TemplateStyle | str) -> str:
    return COMPOSITIONS.get(TemplateStyle(style), DEFAULT_COMPOSITION)


def remotion_dir() -> Path:
    """Folderul proiectului Remotion: MULTIVERS_REMOTION_DIR sau workers/video/remotion din repo."""
    env = os.environ.get("MULTIVERS_REMOTION_DIR")
    path = Path(env) if env else repo_root(Path(__file__).parent) / "workers" / "video" / "remotion"
    if not (path / "node_modules").is_dir():
        raise ToolMissing(f"Remotion nu e instalat. Rulează „npm install” în {path} și repornește worker-ul.")
    return path


def browser_dirs() -> tuple[Path, Path]:
    """Cele două locuri în care poate sta browserul Remotion: în proiectul Remotion și în rădăcina repo-ului."""
    project = remotion_dir()
    return project / "node_modules" / ".remotion", repo_root(Path(__file__).parent) / ".remotion"


def node_cwd() -> Path:
    """Folderul din care pornește node.

    Remotion își caută browserul pornind de la folderul curent: în `node_modules/.remotion` al primului folder
    cu `package.json` sau, dacă nu găsește niciunul, în `.remotion` din folderul curent. Pornind mereu din proiectul
    Remotion, browserul stă în `workers/video/remotion/node_modules/.remotion`, oriunde ar fi pornit worker-ul,
    și vine odată cu `node_modules` când e copiat de pe alt calculator. Un browser descărcat mai demult în
    rădăcina repo-ului (`.remotion`) e folosit în continuare.
    """
    in_project, in_root = browser_dirs()
    if not in_project.is_dir() and in_root.is_dir():
        return in_root.parent
    return in_project.parent.parent


def render(
    composition_id: str,
    props: dict,
    media_dir: Path,
    output: Path,
    on_progress: Callable[[int], None] = lambda _pct: None,
) -> None:
    """Randează compoziția în `output`. `props.audioUrl` și `props.videoUrl` sunt nume de fișiere din `media_dir`."""
    job_file = media_dir / "render-job.json"
    job_file.write_text(json.dumps({"compositionId": composition_id, "output": str(output),
                                    "mediaDir": str(media_dir), "props": props}), encoding="utf-8")
    events, code, timed_out, stderr = _run_node([str(job_file)], on_progress)
    if timed_out:
        raise RuntimeError(f"Randarea a depășit {render_timeout():.0f} de secunde și a fost oprită.")
    if code != 0 or not output.is_file():
        error = next((e["error"] for e in events if "error" in e), None)
        raise RuntimeError(error or stderr.strip()[-400:] or "Randarea Remotion s-a oprit fără mesaj.")


def prepare() -> dict:
    """Pregătește pachetul web al șabloanelor și browserul, ca primul clip să nu aștepte. Întoarce ce a găsit."""
    events, code, timed_out, stderr = _run_node(["--prepare"])
    done = next((e for e in events if e.get("prepared")), None)
    if timed_out or code != 0 or done is None:
        error = next((e["error"] for e in events if "error" in e), None)
        raise RuntimeError(error or stderr.strip()[-400:] or "Pregătirea Remotion s-a oprit fără mesaj.")
    return done


def _run_node(args: list[str], on_progress: Callable[[int], None] = lambda _pct: None) -> tuple[list[dict], int, bool, str]:
    """Rulează node/render.mjs. Întoarce evenimentele, codul de ieșire, dacă a fost oprit pe timp și stderr."""
    proc = subprocess.Popen(["node", str(SCRIPT), str(remotion_dir()), *args], cwd=str(node_cwd()),
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")
    timed_out = threading.Event()

    def stop() -> None:
        timed_out.set()
        proc.kill()

    timer = threading.Timer(render_timeout(), stop)
    timer.start()
    errors: list[str] = []
    reader = threading.Thread(target=lambda: errors.append(proc.stderr.read() if proc.stderr else ""), daemon=True)
    reader.start()
    events: list[dict] = []
    try:
        assert proc.stdout is not None
        for line in proc.stdout:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            events.append(event)
            if "progress" in event:
                on_progress(int(event["progress"]))
        code = proc.wait()
    finally:
        timer.cancel()
    reader.join(timeout=5)
    return events, code, timed_out.is_set(), errors[0] if errors else ""
