import os
import shutil
import stat
import subprocess
from datetime import date
from pathlib import Path

import pytest

from conftest import preset_by_id
from vert import deps, engine
from vert.engine import pdftools
from vert.engine.runner import Runner

TODAY = date(2026, 12, 6)


def _which(tool):
    return pytest.mark.skipif(shutil.which(tool) is None, reason=f"{tool} missing")


def _status(**caps):
    st = deps.DepStatus(binaries={b: True for b in deps.BINARIES}, h264_encoder="libx264",
                        img2pdf=True)
    st.image_formats = caps.get("formats", ["AVIF", "HEIC", "SVG"])
    return st


def _run(jobs):
    r = Runner(jobs, 2, lambda i, s: None)
    r.start()
    return r.wait()


def _pdf(path: Path, pages: int) -> Path:
    imgs = []
    for i in range(pages):
        img = path.parent / f".p{i}.png"
        subprocess.run(["magick", "-size", "60x80", "xc:white", str(img)], check=True)
        imgs.append(str(img))
    subprocess.run(["magick", *imgs, str(path)], check=True)
    for i in imgs:
        os.unlink(i)
    return path


# ---- PDF ------------------------------------------------------------------------
def test_split_argv_escapes_percent(tmp_path):
    argv = pdftools.build_split(Path("/d/100% done.pdf"), Path("/d/tmp"))
    assert argv == ["pdfseparate", "/d/100% done.pdf", "/d/tmp/100%% done-%d.pdf"]


@_which("pdfseparate")
@_which("magick")
def test_split_real(tmp_path):
    src = _pdf(tmp_path / "buku.pdf", 3)
    [st] = _run(engine.plan_jobs(preset_by_id("split-pdf"), [src], _status(), TODAY))
    assert st.status == "done", st.log
    assert sorted(p.name for p in st.outputs) == ["buku-1.pdf", "buku-2.pdf", "buku-3.pdf"]


def test_rotate_argv():
    assert pdftools.build_rotate(Path("/d/a.pdf"), Path("/d/t.pdf")) == \
        ["qpdf", "--rotate=+90", "--", "/d/a.pdf", "/d/t.pdf"]


def test_protect_password_is_not_in_argv(tmp_path):
    [job] = engine.plan_jobs(preset_by_id("protect-pdf"), [tmp_path / "a.pdf"], _status(), TODAY,
                             secret="rahasia 123")
    assert not any("rahasia" in a for a in job.argv)
    [(argfile, content)] = job.secret_files.items()
    assert job.argv == ["qpdf", f"@{argfile}"]
    assert "--user-password=rahasia 123" in content and "--bits=256" in content


def test_protect_without_password_refuses(tmp_path):
    with pytest.raises(ValueError):
        engine.plan_jobs(preset_by_id("protect-pdf"), [tmp_path / "a.pdf"], _status(), TODAY)


@_which("qpdf")
@_which("magick")
def test_protect_real_and_secret_file_removed(tmp_path):
    src = _pdf(tmp_path / "a.pdf", 1)
    [job] = engine.plan_jobs(preset_by_id("protect-pdf"), [src], _status(), TODAY,
                             secret="rahasia")
    [argfile] = job.secret_files
    [st] = _run([job])
    assert st.status == "done", st.log
    assert not Path(argfile).exists()
    check = subprocess.run(["qpdf", "--requires-password", str(st.outputs[0])])
    assert check.returncode == 0  # 0 = password required


@_which("qpdf")
@_which("magick")
def test_rotate_real(tmp_path):
    src = _pdf(tmp_path / "a.pdf", 1)
    [st] = _run(engine.plan_jobs(preset_by_id("rotate-pdf"), [src], _status(), TODAY))
    assert st.status == "done", st.log
    out = subprocess.run(["qpdf", "--show-pages", str(st.outputs[0])], capture_output=True,
                         text=True).stdout
    assert st.outputs[0].exists() and out


@_which("soffice")
@_which("pdftotext")
def test_pdf_to_word_real(tmp_path):
    txt = tmp_path / "surat.txt"
    txt.write_text("Halo dari Vert\n")
    subprocess.run(["soffice", f"-env:UserInstallation=file://{tmp_path}/lo", "--headless",
                    "--convert-to", "pdf", "--outdir", str(tmp_path), str(txt)], check=True,
                   capture_output=True)
    [st] = _run(engine.plan_jobs(preset_by_id("pdf-to-word"), [tmp_path / "surat.pdf"],
                                 _status(), TODAY))
    assert st.status == "done", st.log
    assert st.outputs == [tmp_path / "surat.docx"]


# ---- images ------------------------------------------------------------------------
def test_image_capability_gates_avif():
    ok, reason = deps.preset_available(preset_by_id("to-avif"), _status(formats=["SVG"]))
    assert not ok and "AVIF" in reason
    assert deps.missing_packages(preset_by_id("to-avif"), _status(formats=["SVG"])) == \
        ["ImageMagick-heic"]


@_which("magick")
def test_svg_to_png_real(tmp_path):
    svg = tmp_path / "ikon.svg"
    svg.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="40" height="30">'
                   '<rect width="40" height="30" fill="#2e9a70"/></svg>')
    [st] = _run(engine.plan_jobs(preset_by_id("svg-to-png"), [svg], _status(), TODAY))
    assert st.status == "done", st.log
    ident = subprocess.run(["magick", "identify", "-format", "%m", str(st.outputs[0])],
                           capture_output=True, text=True).stdout
    assert ident == "PNG"


# ---- spreadsheets --------------------------------------------------------------------
@_which("soffice")
def test_csv_to_xlsx_and_back_real(tmp_path):
    csv = tmp_path / "data.csv"
    csv.write_text("nama,nilai\nVert,1\n")
    [st] = _run(engine.plan_jobs(preset_by_id("csv-to-xlsx"), [csv], _status(), TODAY))
    assert st.status == "done", st.log
    xlsx = st.outputs[0]
    assert xlsx == tmp_path / "data.xlsx"
    csv.unlink()
    [st2] = _run(engine.plan_jobs(preset_by_id("xlsx-to-csv"), [xlsx], _status(), TODAY))
    assert st2.status == "done", st2.log
    assert st2.outputs[0].read_text().splitlines()[1] == "Vert,1"
