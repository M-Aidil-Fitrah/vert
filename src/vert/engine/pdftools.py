"""Ghostscript and poppler command lines for PDF tools."""
from pathlib import Path


def build_compress(src: Path, tmp: Path) -> list[str]:
    return ["gs", "-sDEVICE=pdfwrite", "-dCompatibilityLevel=1.5", "-dPDFSETTINGS=/ebook",
            "-dNOPAUSE", "-dBATCH", "-dQUIET", "-dSAFER", "-sOutputFile=" + str(tmp).replace("%", "%%"), str(src)]


def build_text(src: Path, tmp: Path) -> list[str]:
    return ["pdftotext", "-layout", str(src), str(tmp)]


def build_split(src: Path, tmpdir: Path) -> list[str]:
    """One PDF per page; pdfseparate expands %d, so a % in the name is doubled."""
    pattern = f"{tmpdir}/{src.stem.replace('%', '%%')}-%d.pdf"
    return ["pdfseparate", str(src), pattern]


def build_rotate(src: Path, tmp: Path) -> list[str]:
    return ["qpdf", "--rotate=+90", "--", str(src), str(tmp)]


def protect_arguments(src: Path, tmp: Path, password: str) -> str:
    """qpdf arguments, one per line, read from a private file instead of argv."""
    lines = ["--encrypt", f"--user-password={password}", f"--owner-password={password}",
             "--bits=256", "--", str(src), str(tmp)]
    return "\n".join(lines) + "\n"


def build_merge(srcs: list[Path], tmp: Path) -> list[str]:
    return ["pdfunite", *map(str, srcs), str(tmp)]
