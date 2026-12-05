import shutil
import subprocess
from datetime import date
from pathlib import Path

import pytest

from conftest import h264_args, make_wav, needs_ffmpeg, needs_magick, working_h264
from vert import deps, engine, presets
from vert.engine import document, ffmpeg, pdftools
from vert.engine.runner import Runner

TODAY = date(2026, 12, 5)


def _p(**kw):
    base = {"id": "t", "name": "T", "inputs": ["pdf"], "backend": "pdftool", "output": "pdf"}
    base.update(kw)
    return presets.parse({"version": 1, "settings": {}, "presets": [base]}).presets[0]


def _status():
    return deps.DepStatus(binaries={b: True for b in deps.BINARIES}, h264_encoder=working_h264(),
                          img2pdf=True)


def _run(jobs):
    r = Runner(jobs, 2, lambda i, s: None)
    r.start()
    return r.wait()


def _which(tool):
    return pytest.mark.skipif(shutil.which(tool) is None, reason=f"{tool} missing")


def _pdf(path: Path, pages: int = 1) -> Path:
    imgs = []
    for i in range(pages):
        img = path.parent / f".page{i}.png"
        subprocess.run(["magick", "-size", "60x80", "xc:white", str(img)], check=True)
        imgs.append(str(img))
    subprocess.run(["magick", *imgs, str(path)], check=True)
    for i in imgs:
        Path(i).unlink()
    return path


def _pages(pdf: Path) -> int:
    out = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True, check=True)
    return int(next(l.split()[-1] for l in out.stdout.splitlines() if l.startswith("Pages:")))


# ---- argv -------------------------------------------------------------------
def test_pandoc_html_argv():
    p = _p(inputs=["markdown"], backend="pandoc", output="html")
    argv = document.build_pandoc(p, Path("/d/notes.md"), Path("/d/.t.html"))
    assert argv[:2] == ["pandoc", "/d/notes.md"] and "--standalone" in argv
    assert argv[-2:] == ["-o", "/d/.t.html"]


def test_markdown_pdf_is_two_steps(tmp_path):
    p = _p(inputs=["markdown"], backend="pandoc", output="pdf")
    [job] = engine.plan_jobs(p, [tmp_path / "notes.md"], _status(), TODAY)
    assert job.kind == "document"
    assert job.argv[0] == "pandoc" and job.argv[-1] == str(job.tmp / "notes.html")
    assert job.then[0][0] == "soffice" and "pdf:writer_web_pdf_Export" in job.then[0]


def test_text_to_docx_argv(tmp_path):
    p = _p(inputs=["text"], backend="document", output="docx")
    [job] = engine.plan_jobs(p, [tmp_path / "a.txt"], _status(), TODAY)
    assert job.argv[job.argv.index("--convert-to") + 1] == "docx"
    assert job.final == tmp_path / "a.docx"


def test_compress_argv():
    argv = pdftools.build_compress(Path("/d/a.pdf"), Path("/d/.t.pdf"))
    assert argv[0] == "gs" and "-dPDFSETTINGS=/ebook" in argv and "-sOutputFile=/d/.t.pdf" in argv


def test_pdf_to_text_argv():
    assert pdftools.build_text(Path("/d/a.pdf"), Path("/d/.t.txt")) == \
        ["pdftotext", "-layout", "/d/a.pdf", "/d/.t.txt"]


def test_merge_is_one_job(tmp_path):
    p = _p(backend="pdfmerge", min_files=2)
    files = [tmp_path / "b.pdf", tmp_path / "a.pdf"]
    [job] = engine.plan_jobs(p, files, _status(), TODAY)
    assert job.inputs == files and job.final == tmp_path / "b.pdf"
    assert job.argv[0] == "pdfunite" and job.argv[1:3] == [str(f) for f in files]


def test_whatsapp_bitrate():
    # 60 s into ~15 MB with 128k audio
    assert ffmpeg.whatsapp_video_bitrate(60.0, 15) == 1864
    assert ffmpeg.whatsapp_video_bitrate(36000.0, 15) == 200  # floor


def test_remove_audio_argv():
    p = _p(inputs=["video"], backend="ffmpeg", output="same", options={"remove_audio": True})
    argv = ffmpeg.build(p, Path("/v/a.mkv"), Path("/v/.t.mkv"), "libx264")
    assert "-an" in argv and argv[argv.index("-c:v") + 1] == "copy"


def test_loudnorm_argv_for_audio_and_video():
    p = _p(inputs=["audio", "video"], backend="ffmpeg", output="same", options={"loudnorm": True})
    a = ffmpeg.build(p, Path("/a/x.mp3"), Path("/a/.t.mp3"), None)
    assert "loudnorm=I=-16:TP=-1.5:LRA=11" in a and a[a.index("-c:a") + 1] == "libmp3lame"
    v = ffmpeg.build(p, Path("/a/x.webm"), Path("/a/.t.webm"), None)
    assert v[v.index("-c:v") + 1] == "copy" and v[v.index("-c:a") + 1] == "libopus"


# ---- real conversions ---------------------------------------------------------
@needs_magick
@_which("gs")
@_which("pdfinfo")
def test_compress_real(tmp_path):
    src = _pdf(tmp_path / "a.pdf", 2)
    [job] = engine.plan_jobs(_p(), [src], _status(), TODAY)
    [st] = _run([job])
    assert st.status == "done" and _pages(st.outputs[0]) == 2


@needs_magick
@_which("pdfunite")
@_which("pdfinfo")
def test_merge_real(tmp_path):
    a, b = _pdf(tmp_path / "a.pdf", 1), _pdf(tmp_path / "b.pdf", 2)
    [job] = engine.plan_jobs(_p(backend="pdfmerge", min_files=2), [a, b], _status(), TODAY)
    [st] = _run([job])
    assert st.status == "done" and _pages(st.outputs[0]) == 3
    assert st.outputs[0] == tmp_path / "a (1).pdf"


@_which("pdftotext")
@needs_magick
def test_pdf_to_text_real(tmp_path):
    src = tmp_path / "a.pdf"
    subprocess.run(["magick", "-size", "300x80", "xc:white", "-pointsize", "20",
                    "-annotate", "+10+40", "Halo Vert", str(src)], check=True)
    [job] = engine.plan_jobs(_p(backend="pdftool", output="txt"), [src], _status(), TODAY)
    [st] = _run([job])
    assert st.status == "done" and st.outputs[0].suffix == ".txt"


@_which("soffice")
def test_text_to_pdf_real(tmp_path):
    src = tmp_path / "catatan.txt"
    src.write_text("Halo dari Vert\n")
    [job] = engine.plan_jobs(_p(inputs=["text"], backend="document", output="pdf"), [src],
                             _status(), TODAY)
    [st] = _run([job])
    assert st.status == "done" and st.outputs == [tmp_path / "catatan.pdf"]


@_which("pandoc")
@_which("soffice")
def test_markdown_to_pdf_real(tmp_path):
    src = tmp_path / "notes.md"
    src.write_text("# Judul\n\nHalo **Vert**.\n")
    [job] = engine.plan_jobs(_p(inputs=["markdown"], backend="pandoc", output="pdf"), [src],
                             _status(), TODAY)
    [st] = _run([job])
    assert st.status == "done", st.log
    assert st.outputs == [tmp_path / "notes.pdf"]


@needs_ffmpeg
def test_remove_audio_real(tmp_path):
    src = tmp_path / "v.mp4"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-nostdin", "-y", "-f", "lavfi", "-i",
                    "testsrc=duration=1:size=160x120:rate=10", "-f", "lavfi", "-i", "sine=d=1",
                    "-shortest", *h264_args(), str(src)], check=True)
    p = _p(inputs=["video"], backend="ffmpeg", output="same", options={"remove_audio": True})
    [st] = _run(engine.plan_jobs(p, [src], _status(), TODAY))
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type",
                          "-of", "csv=p=0", str(st.outputs[0])], capture_output=True, text=True)
    assert out.stdout.split() == ["video"]


@needs_ffmpeg
def test_loudnorm_real(tmp_path):
    src = make_wav(tmp_path / "a.wav", 1.0)
    p = _p(inputs=["audio"], backend="ffmpeg", output="same", options={"loudnorm": True})
    [st] = _run(engine.plan_jobs(p, [src], _status(), TODAY))
    assert st.status == "done" and st.outputs == [tmp_path / "a (1).wav"]


@needs_ffmpeg
def test_whatsapp_real(tmp_path):
    src = tmp_path / "v.mkv"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-nostdin", "-y", "-f", "lavfi", "-i",
                    "testsrc=duration=2:size=1920x1080:rate=25", "-f", "lavfi", "-i",
                    "sine=d=2", "-shortest", str(src)], check=True)
    p = _p(inputs=["video"], backend="ffmpeg", output="mp4", options={"target_mb": 15})
    [st] = _run(engine.plan_jobs(p, [src], _status(), TODAY))
    assert st.status == "done", st.log
    out = st.outputs[0]
    assert out.stat().st_size < 16 * 1024 * 1024
    h = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=height", "-of", "csv=p=0", str(out)], capture_output=True,
                       text=True).stdout.strip()
    assert int(h) == 720
