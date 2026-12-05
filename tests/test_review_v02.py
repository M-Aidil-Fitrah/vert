"""Regression tests for the v0.2 review findings."""
import shutil
import subprocess
from datetime import date
from pathlib import Path

import pytest

from conftest import make_wav, needs_ffmpeg, preset_by_id, working_h264
from vert import deps, engine, presets
from vert.engine import document, ffmpeg, pdftools
from vert.engine.runner import Runner

TODAY = date(2026, 12, 5)


def _p(**kw):
    base = {"id": "custom", "name": "C", "inputs": ["image"], "backend": "image", "output": "jpg"}
    base.update(kw)
    return presets.parse({"version": 1, "settings": {}, "presets": [base]}).presets[0]


def _status():
    return deps.DepStatus(binaries={b: True for b in deps.BINARIES}, h264_encoder=working_h264(),
                          img2pdf=True)


def _run(jobs):
    r = Runner(jobs, 2, lambda i, s: None)
    r.start()
    return r.wait()


# I1 markdown resources ---------------------------------------------------------
def test_pandoc_resolves_images_next_to_the_markdown():
    argv = document.build_pandoc(_p(inputs=["markdown"], backend="pandoc", output="docx"),
                                 Path("/notes/a.md"), Path("/notes/.t.docx"))
    assert "--resource-path=/notes" in argv


def test_markdown_pdf_embeds_images_in_the_html_step():
    first, _rest = document.build_markdown_pdf(
        _p(inputs=["markdown"], backend="pandoc", output="pdf"), Path("/notes/a.md"),
        Path("/notes/.tmpdir"))
    assert "--embed-resources" in first and "--resource-path=/notes" in first


# I2/I3 loudnorm keeps video and sample rate ------------------------------------
def test_loudnorm_keeps_video_for_any_container():
    p = _p(inputs=["audio", "video"], backend="ffmpeg", output="same", options={"loudnorm": True})
    argv = ffmpeg.build(p, Path("/v/clip.mts"), Path("/v/.t.mts"), None)
    assert "-vn" not in argv and argv[argv.index("-c:v") + 1] == "copy"


def test_loudnorm_keeps_source_sample_rate():
    p = _p(inputs=["audio"], backend="ffmpeg", output="same", options={"loudnorm": True})
    argv = ffmpeg.build(p, Path("/a/x.wav"), Path("/a/.t.wav"), None, sample_rate=44100)
    assert argv[argv.index("-ar") + 1] == "44100"


@needs_ffmpeg
def test_loudnorm_real_sample_rate(tmp_path):
    src = make_wav(tmp_path / "a.wav", 1.0)  # lavfi sine = 44100 Hz
    p = _p(inputs=["audio"], backend="ffmpeg", output="same", options={"loudnorm": True})
    [st] = _run(engine.plan_jobs(p, [src], _status(), TODAY))
    rate = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=sample_rate",
                           "-of", "csv=p=0", str(st.outputs[0])], capture_output=True,
                          text=True).stdout.strip()
    assert rate == "44100"


# I4 WhatsApp size promise --------------------------------------------------------
@needs_ffmpeg
def test_target_size_overshoot_is_reported(tmp_path):
    src = tmp_path / "v.mkv"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-nostdin", "-y", "-f", "lavfi", "-i",
                    "testsrc=duration=2:size=320x240:rate=10", str(src)], check=True)
    p = _p(inputs=["video"], backend="ffmpeg", output="mp4",
           options={"target_mb": 0.001})  # impossible target
    [st] = _run(engine.plan_jobs(p, [src], _status(), TODAY))
    assert st.status == "done" and st.error and "MB" in st.error


# I5 installs outside Vert show up at once ---------------------------------------
def test_cached_sees_new_binary_immediately(xdg, monkeypatch):
    present = {"ffmpeg": True, "pandoc": False}
    monkeypatch.setattr(deps.shutil, "which",
                        lambda b: f"/usr/bin/{b}" if present.get(b) else None)
    probes = []
    monkeypatch.setattr(deps, "_encoder_list", lambda: probes.append(1) or "libx264")
    monkeypatch.setattr(deps, "_ffmpeg_stamp", lambda: "same")
    assert deps.cached().binaries["pandoc"] is False
    present["pandoc"] = True
    assert deps.cached().binaries["pandoc"] is True
    assert len(probes) == 1  # encoder probe reused while ffmpeg is unchanged


# I6 hiding rules only touch built-in presets ---------------------------------------
def test_custom_preset_survives_twin_and_same_format_rules():
    cfg = presets.load_defaults()
    mine = _p(id="thumb", name="Thumbnail", options={"resize": "25%"})
    cfg.presets.append(mine)
    webp = [p.id for p in presets.matching_presets(cfg, {"image"}, suffixes={".webp"})]
    assert "thumb" in webp and "to-jpg" not in webp
    jpg = [p.id for p in presets.matching_presets(cfg, {"image"}, suffixes={".jpg"})]
    assert "thumb" in jpg and "to-jpg" not in jpg


# minors ---------------------------------------------------------------------------
def test_gs_output_escapes_percent():
    argv = pdftools.build_compress(Path("/d/100% done/a.pdf"), Path("/d/100% done/.t.pdf"))
    assert "-sOutputFile=/d/100%% done/.t.pdf" in argv


@pytest.mark.skipif(shutil.which("soffice") is None, reason="no soffice")
def test_office_template_without_ext(tmp_path):
    src = tmp_path / "a.txt"
    src.write_text("x\n")
    p = _p(inputs=["text"], backend="document", output="pdf", filename="{name}-printed")
    [st] = _run(engine.plan_jobs(p, [src], _status(), TODAY))
    assert st.status == "done", st.error
    assert st.outputs == [tmp_path / "a-printed"]
