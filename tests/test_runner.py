import os
import threading
import time
from datetime import date
from pathlib import Path

import pytest

from conftest import make_wav, needs_ffmpeg, needs_magick, preset_by_id
from vert import deps, engine
from vert.engine import actions
from vert.engine.job import Job
from vert.engine.runner import Runner
from vert.presets import AfterAction

TODAY = date(2026, 12, 5)


def _status():
    return deps.DepStatus(binaries={b: True for b in deps.BINARIES}, h264_encoder="libx264",
                          img2pdf=True)


def _run(jobs, max_jobs=2):
    updates = []
    runner = Runner(jobs, max_jobs, lambda i, st: updates.append((i, st.status)))
    runner.start()
    return runner.wait(), updates


def _leftovers(folder: Path):
    return [p for p in folder.rglob("*") if ".vert-tmp" in p.name]


@needs_ffmpeg
def test_runs_all_and_reports_done(tmp_path):
    files = [make_wav(tmp_path / f"s{i}.wav", 0.3) for i in range(3)]
    states, updates = _run(engine.plan_jobs(preset_by_id("to-mp3"), files, _status(), TODAY))
    assert [s.status for s in states] == ["done"] * 3
    for i, s in enumerate(states):
        assert s.outputs == [tmp_path / f"s{i}.mp3"] and s.outputs[0].exists()
        assert s.progress == 1.0
    assert not _leftovers(tmp_path)
    assert (0, "running") in updates and (0, "done") in updates


@needs_ffmpeg
def test_one_failure_does_not_stop_others(tmp_path):
    good = make_wav(tmp_path / "good.wav", 0.3)
    bad = tmp_path / "bad.wav"
    bad.write_text("not audio")
    states, _ = _run(engine.plan_jobs(preset_by_id("to-mp3"), [bad, good], _status(), TODAY))
    assert states[0].status == "failed" and states[0].error and states[0].log
    assert states[1].status == "done"
    assert bad.read_text() == "not audio"
    assert not _leftovers(tmp_path)


@needs_ffmpeg
@pytest.mark.skipif(os.geteuid() == 0, reason="root can write to read-only folders (CI)")
def test_unwritable_destination_fails_cleanly(tmp_path):
    src = make_wav(tmp_path / "a.wav", 0.3)
    locked = tmp_path / "locked"
    locked.mkdir()
    preset = preset_by_id("to-mp3")
    preset.output_dir = str(locked)
    jobs = engine.plan_jobs(preset, [src], _status(), TODAY)
    locked.chmod(0o555)
    try:
        states, _ = _run(jobs)
    finally:
        locked.chmod(0o755)
    assert states[0].status == "failed"
    assert "permission" in states[0].error.lower()
    assert not _leftovers(tmp_path)


@needs_ffmpeg
def test_cancel_kills_and_cleans(tmp_path):
    tmp = tmp_path / ".long.vert-tmp.mp3"
    job = Job(preset_by_id("to-mp3"), [tmp_path / "long.wav"], tmp_path / "long.mp3",
              ["ffmpeg", "-hide_banner", "-nostdin", "-y", "-re", "-f", "lavfi", "-i",
               "sine=duration=30", "-progress", "pipe:1", "-nostats", str(tmp)],
              tmp, "ffmpeg", 30.0)
    runner = Runner([job], 1, lambda i, st: None)
    runner.start()
    deadline = time.monotonic() + 5
    while not tmp.exists() and time.monotonic() < deadline:
        time.sleep(0.05)
    runner.cancel()
    states = runner.wait()
    assert states[0].status == "cancelled"
    assert not tmp.exists() and not (tmp_path / "long.mp3").exists()


@needs_magick
def test_same_name_output_gets_suffix(tmp_path):
    import subprocess
    src = tmp_path / "a.png"
    subprocess.run(["magick", "-size", "40x40", "xc:red", str(src)], check=True)
    before = src.read_bytes()
    states, _ = _run(engine.plan_jobs(preset_by_id("shrink-50"), [src], _status(), TODAY))
    assert states[0].outputs == [tmp_path / "a (1).png"]
    assert src.read_bytes() == before


@needs_magick
def test_existing_file_created_after_planning_is_not_overwritten(tmp_path):
    import subprocess
    src = tmp_path / "a.png"
    subprocess.run(["magick", "-size", "8x8", "xc:red", str(src)], check=True)
    jobs = engine.plan_jobs(preset_by_id("to-jpg"), [src], _status(), TODAY)
    (tmp_path / "a.jpg").write_text("mine")
    states, _ = _run(jobs)
    assert (tmp_path / "a.jpg").read_text() == "mine"
    assert states[0].outputs == [tmp_path / "a (1).jpg"]


@needs_magick
def test_after_action_trash(tmp_path, monkeypatch):
    import subprocess
    trashed = []
    monkeypatch.setattr(actions, "_trash", trashed.append)
    src = tmp_path / "a.png"
    subprocess.run(["magick", "-size", "8x8", "xc:red", str(src)], check=True)
    preset = preset_by_id("to-jpg")
    preset.after = AfterAction("trash")
    states, _ = _run(engine.plan_jobs(preset, [src], _status(), TODAY))
    assert states[0].status == "done"
    assert trashed == [src]


def test_after_action_keep_leaves_file(tmp_path):
    f = tmp_path / "a.txt"
    f.write_text("x")
    actions.apply(AfterAction("keep"), [f])
    assert f.exists()


def test_after_action_move(tmp_path):
    f = tmp_path / "a.txt"
    f.write_text("x")
    dest = tmp_path / "done"
    (dest).mkdir()
    (dest / "a.txt").write_text("old")
    actions.apply(AfterAction("move", str(dest)), [f])
    assert not f.exists()
    assert (dest / "a (1).txt").read_text() == "x"
    assert (dest / "a.txt").read_text() == "old"


@needs_ffmpeg
def test_shutdown_cancels_waits_and_cleans(tmp_path):
    tmp = tmp_path / ".x.vert-tmp.mp3"
    job = Job(preset_by_id("to-mp3"), [tmp_path / "x.wav"], tmp_path / "x.mp3",
              ["ffmpeg", "-hide_banner", "-nostdin", "-y", "-re", "-f", "lavfi", "-i",
               "sine=duration=30", "-progress", "pipe:1", "-nostats", str(tmp)],
              tmp, "ffmpeg", 30.0)
    runner = Runner([job], 1, lambda i, st: None)
    runner.start()
    deadline = time.monotonic() + 5
    while not tmp.exists() and time.monotonic() < deadline:
        time.sleep(0.05)
    started = time.monotonic()
    runner.shutdown()
    assert time.monotonic() - started < 5
    assert runner.states[0].status == "cancelled"
    assert not _leftovers(tmp_path)


@needs_magick
def test_trash_failure_keeps_conversion_done(tmp_path, monkeypatch):
    import subprocess
    from gi.repository import GLib

    def refuse(path):
        raise GLib.Error("Trashing on system internal mounts is not supported")

    monkeypatch.setattr(actions, "_trash", refuse)
    src = tmp_path / "a.png"
    subprocess.run(["magick", "-size", "8x8", "xc:red", str(src)], check=True)
    preset = preset_by_id("to-jpg")
    preset.after = AfterAction("trash")
    states, _ = _run(engine.plan_jobs(preset, [src], _status(), TODAY))
    assert states[0].status == "done"
    assert "not supported" in states[0].error
    assert src.exists()


@needs_magick
def test_percent_d_in_name_converts(tmp_path):
    import subprocess
    plain = tmp_path / "plain.png"
    subprocess.run(["magick", "-size", "8x8", "xc:red", str(plain)], check=True)
    src = plain.rename(tmp_path / "sale 50%d.png")
    states, _ = _run(engine.plan_jobs(preset_by_id("to-jpg"), [src], _status(), TODAY))
    assert states[0].status == "done"
    assert states[0].outputs == [tmp_path / "sale 50%d.jpg"]
    assert not _leftovers(tmp_path)


def test_then_steps_run_in_order(tmp_path):
    src = tmp_path / "a.txt"
    src.write_text("one\n")
    tmp = tmp_path / ".vert-tmp-x.txt"
    job = Job(preset_by_id("to-mp3"), [src], tmp_path / "b.txt",
              ["cp", str(src), str(tmp)], tmp, "tool",
              then=[["sh", "-c", f"echo two >> '{tmp}'"]])
    states, _ = _run([job])
    assert states[0].status == "done"
    assert (tmp_path / "b.txt").read_text() == "one\ntwo\n"


def test_failing_then_step_fails_job_and_cleans(tmp_path):
    src = tmp_path / "a.txt"
    src.write_text("one\n")
    tmp = tmp_path / ".vert-tmp-y.txt"
    job = Job(preset_by_id("to-mp3"), [src], tmp_path / "b.txt",
              ["cp", str(src), str(tmp)], tmp, "tool", then=[["false"]])
    states, _ = _run([job])
    assert states[0].status == "failed"
    assert not tmp.exists() and not (tmp_path / "b.txt").exists()
