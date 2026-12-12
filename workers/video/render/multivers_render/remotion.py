"""Pornește randarea Remotion (node/render.mjs) și urmărește progresul."""

import json
import os
import subprocess
from collections.abc import Callable
from pathlib import Path

from multivers_contracts.enums import TemplateStyle
from multivers_contracts.storage import repo_root

# Șabloanele gata. Stilurile fără șablon folosesc deocamdată „Hook mare”.
COMPOSITIONS: dict[TemplateStyle, str] = {TemplateStyle.hook_mare: "HookMare"}
DEFAULT_COMPOSITION = "HookMare"

SCRIPT = Path(__file__).resolve().parent.parent / "node" / "render.mjs"


def composition_for(style: TemplateStyle | str) -> str:
    return COMPOSITIONS.get(TemplateStyle(style), DEFAULT_COMPOSITION)


def remotion_dir() -> Path:
    """Folderul proiectului Remotion: MULTIVERS_REMOTION_DIR sau workers/video/remotion din repo."""
    env = os.environ.get("MULTIVERS_REMOTION_DIR")
    path = Path(env) if env else repo_root(Path(__file__).parent) / "workers" / "video" / "remotion"
    if not (path / "node_modules").is_dir():
        raise RuntimeError(f"Remotion nu e instalat. Rulează „npm install” în {path}.")
    return path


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
    proc = subprocess.Popen(["node", str(SCRIPT), str(remotion_dir()), str(job_file)],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")
    error = None
    assert proc.stdout is not None
    for line in proc.stdout:
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if "progress" in event:
            on_progress(int(event["progress"]))
        elif "error" in event:
            error = event["error"]
    stderr = proc.stderr.read() if proc.stderr else ""
    if proc.wait() != 0 or not output.is_file():
        raise RuntimeError(error or stderr.strip()[-400:] or "Randarea Remotion s-a oprit fără mesaj.")
