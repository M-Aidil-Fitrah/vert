"""The last conversions, so they can be opened again or undone."""
import json
import os
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

from vert.presets import Preset

LIMIT = 50


@dataclass
class Entry:
    id: str
    time: str
    preset_id: str
    preset_name: str
    inputs: list[str] = field(default_factory=list)
    outputs: list[str] = field(default_factory=list)
    undone: bool = False


def history_path() -> Path:
    base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(base) / "vert" / "history.json"


def load() -> list[Entry]:
    try:
        data = json.loads(history_path().read_text(encoding="utf-8"))
        return [Entry(**e) for e in data["entries"]]
    except (OSError, ValueError, KeyError, TypeError):
        return []


def _save(entries: list[Entry]) -> None:
    path = history_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps({"entries": [asdict(e) for e in entries]}, indent=1,
                              ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def record(preset: Preset, inputs: list[Path], outputs: list[Path]) -> None:
    entry = Entry(id=uuid.uuid4().hex, time=datetime.now().isoformat(timespec="seconds"),
                  preset_id=preset.id, preset_name=preset.name,
                  inputs=[str(p) for p in inputs], outputs=[str(p) for p in outputs])
    try:
        _save(([entry] + load())[:LIMIT])
    except OSError:
        pass  # history is a convenience; never fail a conversion over it


def undo(entry_id: str, trash: Optional[Callable[[Path], None]] = None) -> list[Path]:
    """Move an entry's results to Trash. Returns what was moved."""
    if trash is None:
        from vert.engine.actions import _safe_trash as trash
    entries = load()
    entry = next((e for e in entries if e.id == entry_id), None)
    if entry is None or entry.undone:
        return []
    moved = []
    for out in map(Path, entry.outputs):
        if out.exists():
            trash(out)
            moved.append(out)
    entry.undone = True
    _save(entries)
    return moved


def clear() -> None:
    _save([])
