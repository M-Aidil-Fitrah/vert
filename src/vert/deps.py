"""Detect which conversion tools are installed."""
import json
import shutil
import subprocess
import time
from dataclasses import asdict, dataclass
from typing import Optional

from vert import config
from vert.i18n import _
from vert.presets import Preset

BINARIES = ("ffmpeg", "ffprobe", "magick", "soffice", "pdftoppm", "pdftotext", "pdfunite",
            "gs", "pandoc")

INSTALL_HINT = {
    "ffmpeg": "ffmpeg-free",
    "ffprobe": "ffmpeg-free",
    "magick": "ImageMagick",
    "soffice": "libreoffice-writer libreoffice-calc libreoffice-impress",
    "pdftoppm": "poppler-utils",
    "pdftotext": "poppler-utils",
    "pdfunite": "poppler-utils",
    "gs": "ghostscript",
    "pandoc": "pandoc",
}


@dataclass
class DepStatus:
    binaries: dict[str, bool]
    h264_encoder: Optional[str]
    img2pdf: bool


def _encoder_list() -> str:
    try:
        out = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True,
                             text=True, timeout=10)
        return out.stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def _has_img2pdf() -> bool:
    return shutil.which("img2pdf") is not None


def check() -> DepStatus:
    binaries = {name: shutil.which(name) is not None for name in BINARIES}
    h264 = None
    if binaries["ffmpeg"]:
        encoders = _encoder_list().split()
        for candidate in ("libx264", "libopenh264"):
            if candidate in encoders:
                h264 = candidate
                break
    return DepStatus(binaries=binaries, h264_encoder=h264, img2pdf=_has_img2pdf())


def _cache_file():
    return config.cache_dir() / "deps.json"


def cached(max_age_s: int = 86400) -> DepStatus:
    path = _cache_file()
    try:
        data = json.loads(path.read_text())
        if time.time() - data["checked_at"] < max_age_s:
            return DepStatus(**data["status"])
    except (OSError, ValueError, KeyError, TypeError):
        pass
    status = check()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"checked_at": time.time(), "status": asdict(status)}))
    except OSError:
        pass
    return status


def preset_available(preset: Preset, st: DepStatus) -> tuple[bool, Optional[str]]:
    b = st.binaries
    if preset.backend == "ffmpeg":
        if not (b.get("ffmpeg") and b.get("ffprobe")):
            return False, _("Needs ffmpeg")
        if preset.output == "mp4" and st.h264_encoder is None:
            return False, _("Needs ffmpeg from RPM Fusion for H.264 video")
        return True, None
    if preset.backend == "image":
        return (True, None) if b.get("magick") else (False, _("Needs ImageMagick"))
    if preset.backend == "img2pdf":
        if st.img2pdf or b.get("magick"):
            return True, None
        return False, _("Needs img2pdf or ImageMagick")
    if preset.backend == "document":
        return (True, None) if b.get("soffice") else (False, _("Needs LibreOffice"))
    if preset.backend == "pdf":
        return (True, None) if b.get("pdftoppm") else (False, _("Needs poppler-utils"))
    if preset.backend == "pandoc":
        if not b.get("pandoc"):
            return False, _("Needs pandoc")
        if preset.output == "pdf" and not b.get("soffice"):
            return False, _("Needs LibreOffice")
        return True, None
    if preset.backend == "pdftool":
        if preset.output == "txt":
            return (True, None) if b.get("pdftotext") else (False, _("Needs poppler-utils"))
        return (True, None) if b.get("gs") else (False, _("Needs Ghostscript"))
    if preset.backend == "pdfmerge":
        return (True, None) if b.get("pdfunite") else (False, _("Needs poppler-utils"))
    return False, _("Unknown converter")
