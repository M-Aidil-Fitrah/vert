"""LibreOffice, poppler and img2pdf command lines."""
from pathlib import Path

from vert import config
from vert.presets import Preset

IMG2PDF_SUFFIXES = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".jp2"}


def build_office(src: Path, tmpdir: Path) -> list[str]:
    profile = config.cache_dir() / "lo-profile"
    return ["soffice", f"-env:UserInstallation=file://{profile}", "--headless",
            "--convert-to", "pdf", "--outdir", str(tmpdir), str(src)]


def build_pdf_to_png(preset: Preset, src: Path, tmpdir: Path) -> list[str]:
    dpi = preset.options.get("dpi", 150)
    return ["pdftoppm", "-png", "-r", str(dpi), str(src), str(tmpdir / src.stem)]


def build_images_to_pdf(srcs: list[Path], tmp: Path, img2pdf_available: bool) -> list[str]:
    if img2pdf_available and all(s.suffix.lower() in IMG2PDF_SUFFIXES for s in srcs):
        return ["img2pdf", *map(str, srcs), "-o", str(tmp)]
    return ["magick", *map(str, srcs), "-auto-orient", str(tmp)]
