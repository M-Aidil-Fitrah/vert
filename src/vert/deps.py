"""Detect which conversion tools are installed."""
import json
import os
import shutil
import subprocess
import time
from dataclasses import asdict, dataclass
from typing import Optional

from vert import config
from vert.i18n import _
from vert.presets import Preset

BINARIES = ("ffmpeg", "ffprobe", "magick", "soffice", "pdftoppm", "pdftotext", "pdfunite",
            "gs", "pandoc", "zip", "7z", "tar", "qpdf", "pdfseparate")

INSTALL_HINT = {
    "ffmpeg": "ffmpeg-free",
    "ffprobe": "ffmpeg-free",
    "magick": "ImageMagick",
    "soffice": "libreoffice-writer libreoffice-calc libreoffice-impress",
    "pdftoppm": "poppler-utils",
    "pdftotext": "poppler-utils",
    "pdfunite": "poppler-utils",
    "gs": "ghostscript",
    "pandoc": "pandoc-cli",
    "zip": "zip",
    "7z": "7zip",
    "tar": "tar",
    "qpdf": "qpdf",
    "pdfseparate": "poppler-utils",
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


def _probe_h264() -> Optional[str]:
    encoders = _encoder_list().split()
    for candidate in ("libx264", "libopenh264"):
        if candidate in encoders:
            return candidate
    return None


def check() -> DepStatus:
    binaries = {name: shutil.which(name) is not None for name in BINARIES}
    h264 = _probe_h264() if binaries["ffmpeg"] else None
    return DepStatus(binaries=binaries, h264_encoder=h264, img2pdf=_has_img2pdf())


def _cache_file():
    return config.cache_dir() / "deps.json"


def _ffmpeg_stamp() -> str:
    path = shutil.which("ffmpeg")
    if not path:
        return ""
    try:
        st = os.stat(path)
    except OSError:
        return ""
    return f"{path}:{st.st_mtime_ns}:{st.st_size}"


def cached(max_age_s: int = 86400) -> DepStatus:
    """Installed tools, looked up fresh each time (cheap); only the slow
    `ffmpeg -encoders` probe is cached, keyed on the ffmpeg binary."""
    binaries = {name: shutil.which(name) is not None for name in BINARIES}
    stamp = _ffmpeg_stamp()
    path = _cache_file()
    h264 = None
    probed = False
    try:
        data = json.loads(path.read_text())
        if (data.get("ffmpeg") == stamp and max_age_s > 0
                and time.time() - data["checked_at"] < max_age_s):
            h264, probed = data.get("h264_encoder"), True
    except (OSError, ValueError, KeyError, TypeError):
        pass
    if not probed:
        h264 = _probe_h264() if binaries["ffmpeg"] else None
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({"checked_at": time.time(), "ffmpeg": stamp,
                                        "h264_encoder": h264}))
        except OSError:
            pass
    return DepStatus(binaries=binaries, h264_encoder=h264, img2pdf=_has_img2pdf())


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
    if preset.backend == "archive":
        missing = [x for x in needed_binaries(preset) if not b.get(x)]
        if missing:
            return False, _("Needs {tools}").format(tools=", ".join(missing))
        return True, None
    return False, _("Unknown converter")


RPMFUSION_COMMAND = (
    "sudo dnf install https://mirrors.rpmfusion.org/free/fedora/"
    "rpmfusion-free-release-$(rpm -E %fedora).noarch.rpm && "
    "sudo dnf swap ffmpeg-free ffmpeg --allowerasing"
)


def needed_binaries(preset: Preset) -> list[str]:
    backend, out = preset.backend, preset.output
    if backend == "ffmpeg":
        return ["ffmpeg", "ffprobe"]
    if backend in ("image", "img2pdf"):
        return ["magick"]
    if backend == "document":
        return ["soffice"]
    if backend == "pdf":
        return ["pdftoppm"]
    if backend == "pandoc":
        return ["pandoc", "soffice"] if out == "pdf" else ["pandoc"]
    if backend == "pdftool":
        return ["pdftotext"] if out == "txt" else ["gs"]
    if backend == "pdfmerge":
        return ["pdfunite"]
    if backend == "archive":
        return ["zip"] if out == "zip" else ["7z", "tar"]
    return []


def packages_for(binaries: list[str]) -> list[str]:
    out: list[str] = []
    for b in binaries:
        for pkg in INSTALL_HINT.get(b, b).split():
            if pkg not in out:
                out.append(pkg)
    return out


def missing_packages(preset: Preset, st: DepStatus) -> list[str]:
    if preset.backend == "img2pdf" and (st.img2pdf or st.binaries.get("magick")):
        return []
    return packages_for([b for b in needed_binaries(preset) if not st.binaries.get(b)])


def needs_rpmfusion(preset: Preset, st: DepStatus) -> bool:
    return (preset.backend == "ffmpeg" and preset.output == "mp4"
            and bool(st.binaries.get("ffmpeg")) and st.h264_encoder is None)


def install_command(packages: list[str]) -> str:
    return "sudo dnf install " + " ".join(sorted(set(packages)))
