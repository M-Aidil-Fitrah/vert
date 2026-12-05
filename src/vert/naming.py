"""Output file names: templates, collisions and temporary files."""
import string
import uuid
from datetime import date
from pathlib import Path
from typing import Optional

from vert.i18n import _
from vert.presets import PresetError

TOKENS = ("name", "ext", "preset", "date")


def render_name(template: str, src: Path, ext: str, preset_id: str, today: date) -> str:
    for _text, token, _spec, _conv in string.Formatter().parse(template):
        if token is not None and token not in TOKENS:
            raise PresetError(_("Unknown name part {{{token}}}").format(token=token))
    name = template.format(name=src.stem, ext=ext, preset=preset_id, date=today.isoformat())
    if "/" in name or name in ("", ".", ".."):
        raise PresetError(_("The file name template must produce a plain file name"))
    return name


def unique_path(directory: Path, filename: str, reserved: Optional[set] = None) -> Path:
    reserved = reserved or set()
    candidate = directory / filename
    stem, suffix = Path(filename).stem, Path(filename).suffix
    n = 1
    while candidate.exists() or candidate.is_symlink() or candidate in reserved:
        candidate = directory / f"{stem} ({n}){suffix}"
        n += 1
    return candidate


def temp_path(final: Path) -> Path:
    """Hidden temporary name next to the final file.

    It never contains the user's file name: ImageMagick reads sequences such
    as "%d" in output names, and two runs on one file must not collide.
    """
    return final.parent / f".vert-tmp-{uuid.uuid4().hex[:12]}{final.suffix}"
