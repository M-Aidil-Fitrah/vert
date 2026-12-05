"""What happens to the original file after a successful conversion."""
import shutil
from pathlib import Path

from vert.naming import move_no_clobber, unique_path
from vert.presets import AfterAction


def _trash(path: Path) -> None:
    from gi.repository import Gio
    Gio.File.new_for_path(str(path)).trash(None)


def _safe_trash(path: Path) -> None:
    """Trash a file; any failure (GLib errors included) becomes OSError."""
    try:
        _trash(path)
    except OSError:
        raise
    except Exception as exc:
        raise OSError(getattr(exc, "message", None) or str(exc)) from exc


def apply(after: AfterAction, inputs: list[Path]) -> None:
    if after.action == "keep":
        return
    if after.action == "trash":
        for path in inputs:
            _safe_trash(path)
        return
    if after.action == "move":
        dest = Path(after.move_to).expanduser()
        dest.mkdir(parents=True, exist_ok=True)
        for path in inputs:
            move_no_clobber(path, unique_path(dest, path.name))
