"""Map files to the broad categories presets are matched against."""
import mimetypes
from pathlib import Path
from typing import Literal, Optional

Category = Literal["audio", "video", "image", "office", "pdf", "markdown", "text", "archive",
                   "csv", "folder", "other"]
CATEGORIES: tuple[Category, ...] = ("audio", "video", "image", "office", "pdf", "markdown",
                                    "text", "archive", "csv", "folder", "other")

# Multi-part suffixes first so "x.tar.gz" is an archive named "x".
ARCHIVE_SUFFIXES = (".tar.gz", ".tar.xz", ".tar.bz2", ".tar.zst", ".tgz", ".tbz2", ".txz",
                    ".tar", ".zip", ".7z", ".rar")

_OFFICE_EXACT = {
    "application/msword",
    "application/rtf",
    "application/vnd.ms-excel",
    "application/vnd.ms-powerpoint",
    "application/vnd.oasis.opendocument.text",
    "application/vnd.oasis.opendocument.spreadsheet",
    "application/vnd.oasis.opendocument.presentation",
}
_OFFICE_PREFIX = "application/vnd.openxmlformats-officedocument."

# Types the stdlib table may not know on every system.
_EXTRA = {
    ".heic": "image/heic",
    ".heif": "image/heif",
    ".avif": "image/avif",
    ".webp": "image/webp",
    ".opus": "audio/ogg",
    ".m4a": "audio/mp4",
    ".flac": "audio/flac",
    ".mkv": "video/x-matroska",
    ".webm": "video/webm",
    ".md": "text/markdown",
    ".markdown": "text/markdown",
    ".txt": "text/plain",
    ".csv": "text/csv",
    ".svg": "image/svg+xml",
}


def category_for_mime(mime: str) -> Optional[Category]:
    mime = mime.lower()
    if mime in _OFFICE_EXACT or mime.startswith(_OFFICE_PREFIX):
        return "office"
    if mime == "application/pdf":
        return "pdf"
    if mime in ("text/markdown", "text/x-markdown"):
        return "markdown"
    if mime == "text/plain":
        return "text"
    if mime == "text/csv":
        return "csv"
    major = mime.split("/", 1)[0]
    if major in ("audio", "video", "image"):
        return major  # type: ignore[return-value]
    return None


def mime_for_path(path: Path) -> Optional[str]:
    suffix = path.suffix.lower()
    if suffix in _EXTRA:
        return _EXTRA[suffix]
    guessed, _ = mimetypes.guess_type(path.name)
    return guessed


def _archive_suffix(path: Path) -> Optional[str]:
    name = path.name.lower()
    return next((s for s in ARCHIVE_SUFFIXES if name.endswith(s) and len(name) > len(s)), None)


def archive_stem(path: Path) -> str:
    suffix = _archive_suffix(path)
    return path.name[:-len(suffix)] if suffix else path.stem


def category_for_path(path: Path) -> Optional[Category]:
    if path.is_dir():
        return "folder"
    if _archive_suffix(path):
        return "archive"
    mime = mime_for_path(path)
    return category_for_mime(mime) if mime else None


def selection_category(path: Path) -> Category:
    """Category used for matching a selection; unknown files count as "other"."""
    return category_for_path(path) or "other"
