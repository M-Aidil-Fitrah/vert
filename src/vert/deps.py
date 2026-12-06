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
            "gs", "pandoc", "zip", "7z", "tar", "qpdf", "pdfseparate", "unar", "exiftool")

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
    "unar": "unar",
    "exiftool": "perl-Image-ExifTool",
}


@dataclass
class DepStatus:
    binaries: dict[str, bool]
    h264_encoder: Optional[str]
    img2pdf: bool
    image_formats: Optional[list] = None  # ImageMagick formats; None = not checked
    rar_7z: bool = True                    # 7z can read RAR (Fedora's 7zip cannot)


def _encoder_list() -> str:
    try:
        out = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True,
                             text=True, timeout=10)
        return out.stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def _has_img2pdf() -> bool:
    return shutil.which("img2pdf") is not None


def _encoder_works(encoder: str) -> bool:
    """Listed is not enough: Fedora can ship a stub openh264 that fails to encode."""
    try:
        out = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin",
                              "-f", "lavfi", "-i", "color=s=64x64:d=0.1", "-frames:v", "1",
                              "-c:v", encoder, "-f", "null", "-"], capture_output=True,
                             timeout=20)
        return out.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _probe_h264() -> Optional[str]:
    encoders = _encoder_list().split()
    for candidate in ("libx264", "libopenh264"):
        if candidate in encoders and _encoder_works(candidate):
            return candidate
    return None


def _rar_with_7z() -> bool:
    try:
        out = subprocess.run(["7z", "i"], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return False
    return any(line.split()[-1:] and " Rar" in line for line in out.splitlines())


def files_supported(preset: Preset, files: list, st: DepStatus) -> tuple[bool, Optional[str]]:
    """Checks that depend on the exact files, beyond preset_available."""
    if preset.backend == "archive" and preset.output == "extract":
        if any(str(f).lower().endswith(".rar") for f in files):
            if not st.rar_7z and not st.binaries.get("unar"):
                return False, _("RAR needs unar")
    return True, None


def check() -> DepStatus:
    binaries = {name: shutil.which(name) is not None for name in BINARIES}
    h264 = _probe_h264() if binaries["ffmpeg"] else None
    formats = _image_formats() if binaries.get("magick") else None
    rar = _rar_with_7z() if binaries.get("7z") else False
    return DepStatus(binaries=binaries, h264_encoder=h264, img2pdf=_has_img2pdf(),
                     image_formats=formats, rar_7z=rar)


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


def cached(max_age_s: int = 86400, quick: bool = False) -> DepStatus:
    """Installed tools, looked up fresh each time (cheap). The slow probes (an
    ffmpeg test encode, ImageMagick formats, 7z codecs) are cached, keyed on the
    ffmpeg binary. quick=True (inside Nautilus) never runs them: it uses the
    cache if any, else assumes the tools work; `vert convert` re-checks fully."""
    binaries = {name: shutil.which(name) is not None for name in BINARIES}
    stamp = _ffmpeg_stamp()
    path = _cache_file()
    data: dict = {}
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        data = {}
    fresh = (data.get("ffmpeg") == stamp and max_age_s > 0
             and time.time() - data.get("checked_at", 0) < max_age_s)
    if quick and not fresh:
        if data.get("ffmpeg") == stamp:
            fresh = True  # stale but same ffmpeg: good enough for showing a menu
        else:
            return DepStatus(binaries=binaries,
                             h264_encoder="libx264" if binaries["ffmpeg"] else None,
                             img2pdf=_has_img2pdf(), image_formats=None, rar_7z=True)
    if fresh:
        return DepStatus(binaries=binaries, h264_encoder=data.get("h264_encoder"),
                         img2pdf=_has_img2pdf(), image_formats=data.get("image_formats"),
                         rar_7z=bool(data.get("rar_7z", True)))
    h264 = _probe_h264() if binaries["ffmpeg"] else None
    formats = _image_formats() if binaries.get("magick") else None
    rar = _rar_with_7z() if binaries.get("7z") else False
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"checked_at": time.time(), "ffmpeg": stamp,
                                    "h264_encoder": h264, "image_formats": formats,
                                    "rar_7z": rar}))
    except OSError:
        pass
    return DepStatus(binaries=binaries, h264_encoder=h264, img2pdf=_has_img2pdf(),
                     image_formats=formats, rar_7z=rar)


def preset_available(preset: Preset, st: DepStatus) -> tuple[bool, Optional[str]]:
    b = st.binaries
    if preset.backend == "ffmpeg":
        if not (b.get("ffmpeg") and b.get("ffprobe")):
            return False, _("Needs ffmpeg")
        if preset.output == "mp4" and st.h264_encoder is None:
            return False, _("Needs ffmpeg from RPM Fusion for H.264 video")
        return True, None
    if preset.backend == "image":
        if not b.get("magick"):
            return False, _("Needs ImageMagick")
        fmt = image_format_needed(preset)
        if fmt and st.image_formats is not None and fmt not in st.image_formats:
            return False, _("Needs ImageMagick with {fmt} support").format(fmt=fmt)
        return True, None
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
        missing = [x for x in needed_binaries(preset) if not b.get(x)]
        if missing:
            return False, _("Needs {tools}").format(tools=", ".join(packages_for(missing)))
        return True, None
    if preset.backend == "pdfmerge":
        return (True, None) if b.get("pdfunite") else (False, _("Needs poppler-utils"))
    if preset.backend in ("archive", "metadata"):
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
        action = preset.options.get("action", "text" if out == "txt" else "compress")
        return {"text": ["pdftotext"], "compress": ["gs"], "split": ["pdfseparate"],
                "rotate": ["qpdf"], "protect": ["qpdf"]}[action]
    if backend == "pdfmerge":
        return ["pdfunite"]
    if backend == "archive":
        return ["zip"] if out == "zip" else ["7z", "tar"]
    if backend == "metadata":
        return {"image": ["exiftool"], "pdf": ["exiftool", "qpdf"],
                "office": []}[preset.options.get("kind", "image")]
    return []


def packages_for(binaries: list[str]) -> list[str]:
    out: list[str] = []
    for b in binaries:
        for pkg in INSTALL_HINT.get(b, b).split():
            if pkg not in out:
                out.append(pkg)
    return out


def image_format_needed(preset: Preset) -> Optional[str]:
    """ImageMagick coder a preset depends on beyond the basics."""
    exts = set(preset.extensions)
    if preset.output == "avif":
        return "AVIF"
    if exts & {".heic", ".heif"}:
        return "HEIC"
    if ".svg" in exts:
        return "SVG"
    return None


def _image_formats() -> Optional[list]:
    try:
        out = subprocess.run(["magick", "-list", "format"], capture_output=True, text=True,
                             timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    names = []
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 3 and parts[0].rstrip("*").isupper() and "r" in parts[2]:
            names.append(parts[0].rstrip("*"))
    return names


def missing_packages(preset: Preset, st: DepStatus) -> list[str]:
    if preset.backend == "img2pdf" and (st.img2pdf or st.binaries.get("magick")):
        return []
    packages = packages_for([b for b in needed_binaries(preset) if not st.binaries.get(b)])
    fmt = image_format_needed(preset) if preset.backend == "image" else None
    if (fmt in ("AVIF", "HEIC") and st.image_formats is not None
            and fmt not in st.image_formats and st.binaries.get("magick")):
        packages.append("ImageMagick-heic")
    return packages


def needs_rpmfusion(preset: Preset, st: DepStatus) -> bool:
    return (preset.backend == "ffmpeg" and preset.output == "mp4"
            and bool(st.binaries.get("ffmpeg")) and st.h264_encoder is None)


def install_command(packages: list[str]) -> str:
    return "sudo dnf install " + " ".join(sorted(set(packages)))
