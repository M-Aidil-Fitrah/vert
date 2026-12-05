"""The last conversions, so they can be opened again or undone."""
import fcntl
import json
import os
import tempfile
import threading
import uuid
from contextlib import contextmanager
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
    stamps: list = field(default_factory=list)  # [size, mtime_ns] per output when recorded
    sizes: list = field(default_factory=list)   # [bytes before, bytes after]


@dataclass
class UndoResult:
    moved: list[Path] = field(default_factory=list)
    failed: list[Path] = field(default_factory=list)
    changed: list[Path] = field(default_factory=list)  # edited since: left alone


_thread_lock = threading.Lock()


@contextmanager
def _locked():
    """Serialise read-modify-write across threads and Vert processes."""
    path = history_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with _thread_lock, open(path.with_name("history.lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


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
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".history-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump({"entries": [asdict(e) for e in entries]}, fh, indent=1,
                      ensure_ascii=False)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def _stamp(path: Path) -> list:
    try:
        st = path.stat()
    except OSError:
        return []
    return [st.st_size, st.st_mtime_ns]


def record(preset: Preset, inputs: list[Path], outputs: list[Path],
           sizes: Optional[tuple] = None) -> Optional[str]:
    entry = Entry(id=uuid.uuid4().hex, time=datetime.now().isoformat(timespec="seconds"),
                  preset_id=preset.id, preset_name=preset.name,
                  inputs=[str(p) for p in inputs], outputs=[str(p) for p in outputs],
                  stamps=[_stamp(Path(p)) for p in outputs],
                  sizes=list(sizes) if sizes else [])
    try:
        with _locked():
            _save(([entry] + load())[:LIMIT])
    except OSError:
        return None  # history is a convenience; never fail a conversion over it
    return entry.id


def undo(entry_id: str, trash: Optional[Callable[[Path], None]] = None) -> UndoResult:
    """Move an entry's results to Trash, skipping any file changed since it was made."""
    if trash is None:
        from vert.engine.actions import _safe_trash as trash
    result = UndoResult()
    with _locked():
        entries = load()
        entry = next((e for e in entries if e.id == entry_id), None)
        if entry is None or entry.undone:
            return result
        for i, out in enumerate(map(Path, entry.outputs)):
            if not out.exists():
                continue
            recorded = entry.stamps[i] if i < len(entry.stamps) else []
            if recorded and not out.is_dir() and _stamp(out) != recorded:
                result.changed.append(out)
                continue
            try:
                trash(out)
                result.moved.append(out)
            except OSError:
                result.failed.append(out)
        entry.undone = True
        _save(entries)
    return result


def last_preset_id() -> Optional[str]:
    """Preset of the most recent conversion that was not undone."""
    return next((e.preset_id for e in load() if not e.undone), None)


def clear() -> None:
    with _locked():
        _save([])
