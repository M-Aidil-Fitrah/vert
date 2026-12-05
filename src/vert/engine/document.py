"""LibreOffice, poppler and img2pdf command lines."""
from pathlib import Path

from vert import config
from vert.presets import Preset

IMG2PDF_SUFFIXES = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".jp2"}


def build_office(src: Path, tmpdir: Path, fmt: str = "pdf",
                 import_filter: str = "") -> list[str]:
    profile = config.cache_dir() / "lo-profile"
    args = ["soffice", f"-env:UserInstallation=file://{profile}", "--headless"]
    if import_filter:
        args.append(f"--infilter={import_filter}")
    return args + ["--convert-to", fmt, "--outdir", str(tmpdir), str(src)]


def build_pandoc(preset: Preset, src: Path, out: Path) -> list[str]:
    """Markdown to HTML (standalone page) or DOCX."""
    # Images are looked up next to the Markdown file, not in Nautilus's folder.
    args = ["pandoc", str(src), "--from", "markdown", f"--resource-path={src.parent}"]
    if out.suffix.lower() == ".html":
        args += ["--standalone", "--metadata", f"pagetitle={src.stem}"]
    return args + ["-o", str(out)]


def build_markdown_pdf(preset: Preset, src: Path, tmpdir: Path) -> tuple[list[str], list[list[str]]]:
    """Two steps: pandoc writes HTML into tmpdir, LibreOffice prints it to PDF."""
    html = tmpdir / f"{src.stem}.html"
    first = build_pandoc(preset, src, html)
    # The HTML sits in a temp folder, so pictures must travel inside it.
    first[-2:-2] = ["--embed-resources"]
    second = build_office(html, tmpdir, "pdf:writer_web_pdf_Export")
    return first, [second]


def build_pdf_to_png(preset: Preset, src: Path, tmpdir: Path) -> list[str]:
    dpi = preset.options.get("dpi", 150)
    return ["pdftoppm", "-png", "-r", str(dpi), str(src), str(tmpdir / src.stem)]


def build_images_to_pdf(srcs: list[Path], tmp: Path, img2pdf_available: bool) -> list[str]:
    if img2pdf_available and all(s.suffix.lower() in IMG2PDF_SUFFIXES for s in srcs):
        return ["img2pdf", *map(str, srcs), "-o", str(tmp)]
    return ["magick", *map(str, srcs), "-auto-orient", str(tmp)]
