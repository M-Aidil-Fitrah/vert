"""Decisions the Nautilus extension makes, kept free of Nautilus imports."""
import logging
from pathlib import Path
from typing import Optional

from vert import config, pick

log = logging.getLogger("vert.nautilus")


def should_show(paths: list[Optional[Path]]) -> bool:
    """True when every selected item is a local file with at least one preset."""
    try:
        if not paths or any(p is None or not (p.is_file() or p.is_dir()) for p in paths):
            return False
        return bool(pick.candidates(paths, quick=True))
    except Exception:  # never let an error reach Nautilus
        log.exception("could not decide whether to show the Vert item")
        return False


def repeat_preset(paths: list[Optional[Path]]):
    """The last used preset, if it fits this selection (for "Convert again")."""
    try:
        if not paths or any(p is None for p in paths):
            return None
        from vert import history
        last = history.last_preset_id()
        if last is None:
            return None
        return next((p for p in pick.candidates(paths, quick=True) if p.id == last), None)
    except Exception:
        log.exception("could not work out the repeat preset")
        return None


def repeat_command(preset_id: str, paths: list[Path]) -> list[str]:
    return config.vert_command() + ["convert", "--preset", preset_id, "--", *map(str, paths)]


def pick_command(paths: list[Path]) -> list[str]:
    from vert.main import pick_command as command
    return command(paths)
