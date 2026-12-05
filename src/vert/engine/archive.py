"""zip, 7z and tar command lines."""
from pathlib import Path

from vert.mime import ARCHIVE_SUFFIXES

TAR_SUFFIXES = tuple(s for s in ARCHIVE_SUFFIXES if ".t" in s and s not in (".7z",))


def build_zip(items: list[Path], tmp: Path) -> list[str]:
    """Run in the items' parent folder so the archive holds relative names."""
    return ["zip", "-r", "-q", "-X", str(tmp), "--", *(p.name for p in items)]


def build_extract(src: Path, tmpdir: Path) -> list[str]:
    name = src.name.lower()
    if name.endswith(TAR_SUFFIXES):
        # GNU tar strips leading "/" and skips members containing "..".
        return ["tar", "-xf", str(src), "-C", str(tmpdir)]
    return ["7z", "x", "-y", "-bso0", "-bsp0", f"-o{tmpdir}", "--", str(src)]
