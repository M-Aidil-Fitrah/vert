"""Deferred minor findings, fixed in 0.4.1."""
import os
import subprocess
import time
from datetime import date
from pathlib import Path

import pytest

from conftest import needs_ffmpeg, preset_by_id
from vert import config, deps, updater
from vert.engine import actions, ffmpeg
from vert.presets import AfterAction


def _ratio(a, b):
    def lum(h):
        c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
        return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
    la, lb = sorted([lum(a), lum(b)], reverse=True)
    return (la + 0.05) / (lb + 0.05)


def _color(name, palette):
    import re
    text = (config.DATADIR / palette).read_text()
    return re.search(rf"@define-color {name} (#[0-9a-f]{{6}})", text).group(1)


# faint text readable in both styles (WCAG AA 4.5:1 on the window background)
@pytest.mark.parametrize("palette", ["colors-dark.css", "colors-light.css"])
def test_faint_text_contrast(palette):
    assert _ratio(_color("vert_faint", palette), _color("vert_bg", palette)) >= 4.5


# Nautilus never runs the slow encoder probe
def test_quick_status_never_runs_ffmpeg(monkeypatch):
    calls = []
    monkeypatch.setattr(deps, "_encoder_list", lambda: calls.append("list") or "libx264")
    monkeypatch.setattr(deps, "_encoder_works", lambda e: calls.append("encode") or True)
    st = deps.cached(quick=True)
    assert calls == []
    assert st.h264_encoder is not None or not st.binaries["ffmpeg"]


def test_nautilus_path_uses_quick_status(monkeypatch, tmp_path):
    from vert import nautilus_logic, pick
    seen = []
    real = deps.cached
    monkeypatch.setattr(deps, "cached", lambda *a, **k: seen.append(k.get("quick")) or real(
        quick=True))
    f = tmp_path / "a.jpg"
    f.write_bytes(b"x")
    nautilus_logic.should_show([f])
    assert seen and all(seen)


# after-action "move" never replaces a file that appears at the same moment
def test_move_after_action_never_overwrites(tmp_path, monkeypatch):
    src = tmp_path / "a.txt"
    src.write_text("mine")
    dest = tmp_path / "done"
    dest.mkdir()
    real_unique = actions.unique_path

    def racing_unique(directory, name, reserved=None):
        target = real_unique(directory, name, reserved)
        target.write_text("someone else")  # appears between choosing and moving
        return target

    monkeypatch.setattr(actions, "unique_path", racing_unique)
    actions.apply(AfterAction("move", str(dest)), [src])
    assert (dest / "a.txt").read_text() == "someone else"
    assert "mine" in [p.read_text() for p in dest.iterdir()]


# WhatsApp size even when the container has no duration
@needs_ffmpeg
def test_duration_found_without_container_metadata(tmp_path):
    # A live recording (e.g. OBS) written without a duration element.
    live = tmp_path / "rekaman.mkv"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-nostdin", "-y", "-f", "lavfi", "-i",
                    "testsrc=duration=3:size=160x120:rate=10", "-f", "matroska", "-live", "1",
                    str(live)], check=True)
    assert ffmpeg.probe_duration(live) == pytest.approx(3.0, abs=0.5)


@needs_ffmpeg
def test_duration_of_raw_stream_from_frame_count(tmp_path):
    raw = tmp_path / "clip.h264"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-nostdin", "-y", "-f", "lavfi", "-i",
                    "testsrc=duration=3:size=160x120:rate=25", "-f", "h264", str(raw)],
                   check=True)
    assert ffmpeg.probe_duration(raw) == pytest.approx(3.0, abs=0.5)


# loudnorm on AIFF uses an AIFF-friendly codec
def test_aiff_loudnorm_codec():
    p = preset_by_id("normalize-audio")
    argv = ffmpeg.build(p, Path("/a/x.aiff"), Path("/a/.t.aiff"), None, sample_rate=44100)
    assert argv[argv.index("-c:a") + 1] == "pcm_s16be"


# an update removes modules the new version no longer ships, and a failed
# install restores the previous files
def _fake_prefix(tmp_path):
    pkg = tmp_path / "prefix" / "share" / "vert" / "vert"
    pkg.mkdir(parents=True)
    (pkg / "obsolete.py").write_text("# old")
    (pkg / "main.py").write_text("# old main")
    return tmp_path / "prefix", pkg


def test_install_swaps_package_folder(tmp_path, monkeypatch):
    prefix, pkg = _fake_prefix(tmp_path)

    def fake_meson_install(work, log):
        pkg.mkdir(parents=True, exist_ok=True)
        (pkg / "main.py").write_text("# new main")

    monkeypatch.setattr(updater, "_meson_install", fake_meson_install)
    updater._install_into(prefix, tmp_path / "work", lambda line: None)
    assert (pkg / "main.py").read_text() == "# new main"
    assert not (pkg / "obsolete.py").exists()
    assert not list(pkg.parent.glob("vert.old-*"))


def test_failed_install_restores_previous_files(tmp_path, monkeypatch):
    prefix, pkg = _fake_prefix(tmp_path)

    def broken(work, log):
        pkg.mkdir(parents=True, exist_ok=True)
        (pkg / "half.py").write_text("# half")
        raise updater.UpdateError("meson install failed", changed=True)

    monkeypatch.setattr(updater, "_meson_install", broken)
    with pytest.raises(updater.UpdateError):
        updater._install_into(prefix, tmp_path / "work", lambda line: None)
    assert (pkg / "main.py").read_text() == "# old main"
    assert (pkg / "obsolete.py").exists() and not (pkg / "half.py").exists()
