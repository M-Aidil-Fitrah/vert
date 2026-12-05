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


def move_no_clobber(src: Path, target: Path) -> Path:
    """Move a file or folder to target (or "target (n)") without ever replacing
    anything that exists there, also across filesystems."""
    import errno
    import os
    import shutil
    while True:
        if src.is_dir() and not src.is_symlink():
            try:
                target.mkdir()  # claim the name
            except FileExistsError:
                target = unique_path(target.parent, target.name)
                continue
            try:
                os.rename(src, target)  # replaces only our own empty folder
            except OSError as exc:
                if exc.errno != errno.EXDEV:
                    target.rmdir()
                    raise
                shutil.copytree(src, target, symlinks=True, dirs_exist_ok=True)
                shutil.rmtree(src)
            return target
        try:
            os.link(src, target)
        except FileExistsError:
            target = unique_path(target.parent, target.name)
            continue
        except OSError as exc:
            if exc.errno == errno.EXDEV:
                staged = target.parent / f".vert-move-{os.getpid()}-{target.name}"
                shutil.copy2(src, staged)
                try:
                    return move_no_clobber(staged, target)
                finally:
                    src.unlink(missing_ok=True)
            # Filesystems without hard links (FAT, some network mounts).
            if target.exists() or target.is_symlink():
                target = unique_path(target.parent, target.name)
                continue
            os.replace(src, target)
            return target
        src.unlink()
        return target
