import shutil
import subprocess
from datetime import date
from pathlib import Path

import pytest

from conftest import needs_magick, preset_by_id
from vert import deps, engine
from vert.engine import document, image

TODAY = date(2026, 12, 5)
needs_pdftoppm = pytest.mark.skipif(shutil.which("pdftoppm") is None, reason="no poppler")
needs_img2pdf = pytest.mark.skipif(shutil.which("img2pdf") is None, reason="no img2pdf")


def _status(img2pdf=True):
    return deps.DepStatus(binaries={b: True for b in deps.BINARIES}, h264_encoder="libx264",
                          img2pdf=img2pdf)


def _png(path: Path, size="64x48") -> Path:
    subprocess.run(["magick", "-size", size, "xc:#2e9a70", str(path)], check=True)
    return path


def _identify(path: Path) -> str:
    return subprocess.run(["magick", "identify", "-format", "%m %wx%h\n", str(path)],
                          capture_output=True, text=True, check=True).stdout.splitlines()[0]


def test_jpg_argv():
    argv = image.build(preset_by_id("to-jpg"), Path("/p/a.png"), Path("/p/.a.vert-tmp.jpg"))
    assert argv == ["magick", "/p/a.png", "-auto-orient", "-quality", "85", "/p/.a.vert-tmp.jpg"]


def test_ico_argv_has_auto_resize():
    argv = image.build(preset_by_id("to-ico"), Path("/p/a.png"), Path("/p/t.ico"))
    assert "icon:auto-resize=256,128,64,48,32,16" in argv


def test_first_frame_used_when_format_changes():
    argv = image.build(preset_by_id("to-png"), Path("/p/anim.gif"), Path("/p/t.png"))
    assert argv[1] == "/p/anim.gif[0]"


def test_animation_kept_when_format_same():
    argv = image.build(preset_by_id("shrink-50"), Path("/p/anim.gif"), Path("/p/t.gif"))
    assert argv[1] == "/p/anim.gif"
    assert argv[argv.index("-resize") + 1] == "50%"


def test_office_argv(xdg):
    argv = document.build_office(Path("/d/surat.docx"), Path("/d/.surat.vert-tmp.pdf"))
    assert argv[0] == "soffice"
    assert argv[1].startswith("-env:UserInstallation=file://")
    assert argv[2:] == ["--headless", "--convert-to", "pdf", "--outdir",
                        "/d/.surat.vert-tmp.pdf", "/d/surat.docx"]


def test_pdf_to_png_argv():
    argv = document.build_pdf_to_png(preset_by_id("pdf-to-png"), Path("/d/buku.pdf"),
                                     Path("/d/tmpdir"))
    assert argv == ["pdftoppm", "-png", "-r", "150", "/d/buku.pdf", "/d/tmpdir/buku"]


def test_images_to_pdf_prefers_img2pdf():
    argv = document.build_images_to_pdf([Path("/i/a.jpg"), Path("/i/b.png")], Path("/i/t.pdf"),
                                        True)
    assert argv == ["img2pdf", "/i/a.jpg", "/i/b.png", "-o", "/i/t.pdf"]


def test_images_to_pdf_falls_back_to_magick_for_webp():
    argv = document.build_images_to_pdf([Path("/i/a.webp")], Path("/i/t.pdf"), True)
    assert argv[0] == "magick"


def test_plan_combine_makes_one_job(tmp_path):
    preset = preset_by_id("images-to-pdf")
    preset.options["combine"] = True
    files = [tmp_path / "a.jpg", tmp_path / "b.jpg"]
    [job] = engine.plan_jobs(preset, files, _status(), TODAY)
    assert job.inputs == files and job.final == tmp_path / "a.pdf" and job.kind == "img2pdf"


def test_plan_document_uses_temp_dir(tmp_path):
    [job] = engine.plan_jobs(preset_by_id("office-to-pdf"), [tmp_path / "s.odt"], _status(),
                             TODAY)
    assert job.kind == "document" and job.final == tmp_path / "s.pdf"
    assert job.tmp.parent == tmp_path and job.tmp.name.startswith(".s.vert-tmp")


@needs_magick
def test_png_to_jpg_real(tmp_path):
    src = _png(tmp_path / "a.png")
    [job] = engine.plan_jobs(preset_by_id("to-jpg"), [src], _status(), TODAY)
    subprocess.run(job.argv, check=True)
    assert _identify(job.tmp) == "JPEG 64x48"


@needs_magick
def test_shrink_real(tmp_path):
    src = _png(tmp_path / "a.png")
    [job] = engine.plan_jobs(preset_by_id("shrink-50"), [src], _status(), TODAY)
    assert job.final == tmp_path / "a (1).png"
    subprocess.run(job.argv, check=True)
    assert _identify(job.tmp) == "PNG 32x24"


@needs_magick
@needs_pdftoppm
@needs_img2pdf
def test_pdf_to_png_real(tmp_path):
    pages = [_png(tmp_path / "p1.png"), _png(tmp_path / "p2.png")]
    pdf = tmp_path / "buku.pdf"
    subprocess.run(document.build_images_to_pdf(pages, pdf, True), check=True)
    [job] = engine.plan_jobs(preset_by_id("pdf-to-png"), [pdf], _status(), TODAY)
    job.tmp.mkdir()
    subprocess.run(job.argv, check=True)
    assert len(list(job.tmp.glob("*.png"))) == 2
