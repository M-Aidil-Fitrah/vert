"""What happens to the original file after a successful conversion."""
import shutil
from pathlib import Path

from vert.naming import unique_path
from vert.presets import AfterAction


def _trash(path: Path) -> None:
    from gi.repository import Gio
    Gio.File.new_for_path(str(path)).trash(None)


def apply(after: AfterAction, inputs: list[Path]) -> None:
    if after.action == "keep":
        return
    if after.action == "trash":
        for path in inputs:
            _trash(path)
        return
    if after.action == "move":
        dest = Path(after.move_to).expanduser()
        dest.mkdir(parents=True, exist_ok=True)
        for path in inputs:
            shutil.move(str(path), str(unique_path(dest, path.name)))
