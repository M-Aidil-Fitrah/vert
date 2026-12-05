"""Regression tests for the v0.3 review findings."""
import os
import subprocess
import threading
import time
import zipfile
from datetime import date
from pathlib import Path

import pytest

from conftest import preset_by_id
from vert import config, deps, engine, history, main, preset_ops as ops, presets
from vert.engine import archive
from vert.engine.runner import Runner

TODAY = date(2026, 12, 6)


def _status(**kw):
    st = deps.DepStatus(binaries={b: True for b in deps.BINARIES}, h264_encoder="libx264",
                        img2pdf=True)
    for k, v in kw.items():
        setattr(st, k, v)
    return st


def _run(jobs):
    r = Runner(jobs, 2, lambda i, s: None)
    r.start()
    return r.wait()


# C1 notifications use the installed app id --------------------------------------
def test_notification_app_uses_real_app_id():
    app = main.notification_app()
    assert app.get_application_id() == config.APP_ID


def test_no_secondary_app_ids_in_code():
    src = (Path(main.__file__).parent / "main.py").read_text()
    for suffix in ('".Quiet"', '".Error"', '".Picker"', '".Converter"', '".Password"'):
        assert suffix not in src


# I2 history is safe under concurrency -----------------------------------------------
def test_history_parallel_records_all_kept(tmp_path):
    def worker(n):
        for i in range(5):
            history.record(preset_by_id("to-mp3"), [tmp_path / f"{n}-{i}.wav"], [])
    threads = [threading.Thread(target=worker, args=(n,)) for n in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(history.load()) == 40


# I3 zip from several folders ------------------------------------------------------------
def test_zip_items_from_different_folders(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "b" / "deep").mkdir(parents=True)
    f1, f2 = tmp_path / "a" / "satu.txt", tmp_path / "b" / "deep" / "dua.txt"
    f1.write_text("1")
    f2.write_text("2")
    [st] = _run(engine.plan_jobs(preset_by_id("compress-zip"), [f1, f2], _status(), TODAY))
    assert st.status == "done", st.log
    names = set(zipfile.ZipFile(st.outputs[0]).namelist())
    assert {"a/satu.txt", "b/deep/dua.txt"} <= names


# I4 zip keeps symlinks as links ---------------------------------------------------------------
def test_zip_does_not_follow_symlinks(tmp_path):
    album = tmp_path / "album"
    album.mkdir()
    (album / "a.txt").write_text("a")
    os.symlink("..", album / "loop")
    [st] = _run(engine.plan_jobs(preset_by_id("compress-zip"), [album], _status(), TODAY))
    assert st.status == "done", st.log
    names = zipfile.ZipFile(st.outputs[0]).namelist()
    assert len(names) <= 4 and "-y" in archive.build_zip([album], Path("/t.zip"))


# I5 RAR needs a working tool -------------------------------------------------------------------
def test_rar_uses_unar_when_7z_lacks_rar(tmp_path):
    argv = archive.build_extract(tmp_path / "x.rar", tmp_path / "t", rar_with_7z=False)
    assert argv[0] == "unar" and "-o" in argv


def test_rar_hidden_without_any_rar_tool(tmp_path):
    st = _status(rar_7z=False)
    st.binaries["unar"] = False
    ok, reason = deps.files_supported(preset_by_id("extract-here"), [tmp_path / "x.rar"], st)
    assert not ok and "unar" in reason
    assert deps.files_supported(preset_by_id("extract-here"), [tmp_path / "x.zip"], st)[0]


# I6 new preset from the Files group ----------------------------------------------------------------
def test_new_preset_in_files_group():
    cfg = presets.load_defaults()
    p = ops.new_preset(cfg, "files")
    assert ops.group_of(p) == "files"


# I7 + M8 undo reports failures and spares changed files ---------------------------------------------
def test_undo_reports_failures_and_still_marks(tmp_path):
    a, b = tmp_path / "a.mp3", tmp_path / "b.mp3"
    a.write_text("a")
    b.write_text("b")
    history.record(preset_by_id("to-mp3"), [], [a, b])

    def trash(p):
        if p == b:
            raise OSError("no trash here")
    entry = history.load()[0]
    result = history.undo(entry.id, trash=trash)
    assert result.moved == [a] and result.failed == [b]
    assert history.load()[0].undone


def test_undo_skips_files_changed_since(tmp_path):
    out = tmp_path / "a.mp3"
    out.write_text("first")
    history.record(preset_by_id("to-mp3"), [], [out])
    time.sleep(0.01)
    out.write_text("edited by the user afterwards")
    trashed = []
    result = history.undo(history.load()[0].id, trash=trashed.append)
    assert trashed == [] and result.changed == [out]


# M9 stale password files are swept --------------------------------------------------------------------
def test_stale_private_files_are_removed():
    private = config.cache_dir() / "private"
    private.mkdir(parents=True)
    old = private / "qpdf-old.args"
    old.write_text("--user-password=x")
    os.utime(old, (time.time() - 7200, time.time() - 7200))
    fresh = private / "qpdf-new.args"
    fresh.write_text("y")
    main.sweep_private_files()
    assert not old.exists() and fresh.exists()


def test_protect_refuses_newline_in_path(tmp_path):
    with pytest.raises(ValueError):
        engine.plan_jobs(preset_by_id("protect-pdf"), [tmp_path / "a\nb.pdf"], _status(), TODAY,
                         secret="x")


# M12 editing inputs keeps "any" ---------------------------------------------------------------------------
def test_inputs_keep_any():
    p = ops.apply_field(preset_by_id("compress-zip"), "inputs", ["any"])
    assert p.inputs == ["any"]


# CI encoder probe actually encodes ------------------------------------------------------------------------
def test_h264_probe_checks_that_encoding_works(monkeypatch):
    monkeypatch.setattr(deps, "_encoder_list", lambda: "libx264 libopenh264")
    monkeypatch.setattr(deps, "_encoder_works", lambda enc: enc == "libopenh264")
    assert deps._probe_h264() == "libopenh264"
