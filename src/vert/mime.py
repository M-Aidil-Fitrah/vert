"""Map files to the broad categories presets are matched against."""
import mimetypes
from pathlib import Path
from typing import Literal, Optional

Category = Literal["audio", "video", "image", "office", "pdf", "markdown", "text"]
CATEGORIES: tuple[Category, ...] = ("audio", "video", "image", "office", "pdf", "markdown",
                                    "text")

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


def category_for_path(path: Path) -> Optional[Category]:
    mime = mime_for_path(path)
    return category_for_mime(mime) if mime else None
