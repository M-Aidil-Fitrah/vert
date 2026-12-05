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
        return bool(pick.candidates(paths))
    except Exception:  # never let an error reach Nautilus
        log.exception("could not decide whether to show the Vert item")
        return False


def pick_command(paths: list[Path]) -> list[str]:
    from vert.main import pick_command as command
    return command(paths)
