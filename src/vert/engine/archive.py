"""zip, 7z and tar command lines."""
import os
from pathlib import Path

from vert.mime import ARCHIVE_SUFFIXES

TAR_SUFFIXES = tuple(s for s in ARCHIVE_SUFFIXES if ".t" in s and s not in (".7z",))


def zip_root(items: list[Path]) -> Path:
    """Folder the zip runs in: the items' common parent, so names stay relative."""
    return Path(os.path.commonpath([str(p.parent) for p in items]))


def build_zip(items: list[Path], tmp: Path) -> list[str]:
    """-y stores symlinks as links instead of following them (loops, links to /)."""
    root = zip_root(items)
    return ["zip", "-r", "-q", "-X", "-y", str(tmp), "--",
            *(os.path.relpath(p, root) for p in items)]


def build_extract(src: Path, tmpdir: Path, rar_with_7z: bool = True) -> list[str]:
    name = src.name.lower()
    if name.endswith(TAR_SUFFIXES):
        # GNU tar strips leading "/" and skips members containing "..".
        return ["tar", "-xf", str(src), "-C", str(tmpdir)]
    if name.endswith(".rar") and not rar_with_7z:
        # Fedora's 7zip has no RAR codec; unar (The Unarchiver) does.
        return ["unar", "-q", "-D", "-o", str(tmpdir), "--", str(src)]
    return ["7z", "x", "-y", "-bso0", "-bsp0", f"-o{tmpdir}", "--", str(src)]
