"""Ghostscript and poppler command lines for PDF tools."""
from pathlib import Path


def build_compress(src: Path, tmp: Path) -> list[str]:
    return ["gs", "-sDEVICE=pdfwrite", "-dCompatibilityLevel=1.5", "-dPDFSETTINGS=/ebook",
            "-dNOPAUSE", "-dBATCH", "-dQUIET", "-dSAFER", "-sOutputFile=" + str(tmp).replace("%", "%%"), str(src)]


def build_text(src: Path, tmp: Path) -> list[str]:
    return ["pdftotext", "-layout", str(src), str(tmp)]


def build_merge(srcs: list[Path], tmp: Path) -> list[str]:
    return ["pdfunite", *map(str, srcs), str(tmp)]
