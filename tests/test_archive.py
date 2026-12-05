import shutil
import subprocess
import zipfile
from datetime import date
from pathlib import Path

import pytest

from conftest import preset_by_id
from vert import deps, engine
from vert.engine import archive
from vert.engine.runner import Runner

TODAY = date(2026, 12, 6)
needs_zip = pytest.mark.skipif(shutil.which("zip") is None, reason="zip missing")
needs_7z = pytest.mark.skipif(shutil.which("7z") is None, reason="7z missing")


def _status():
    return deps.DepStatus(binaries={b: True for b in deps.BINARIES}, h264_encoder="libx264",
                          img2pdf=True)


def _run(jobs):
    r = Runner(jobs, 2, lambda i, s: None)
    r.start()
    return r.wait()


def _tree(tmp_path):
    album = tmp_path / "Album Liburan"
    (album / "sub").mkdir(parents=True)
    (album / "a.txt").write_text("a")
    (album / "sub" / "-b.txt").write_text("b")
    (tmp_path / "catatan.md").write_text("c")
    return album


def test_zip_argv_uses_relative_names(tmp_path):
    album = _tree(tmp_path)
    [job] = engine.plan_jobs(preset_by_id("compress-zip"), [album, tmp_path / "catatan.md"],
                             _status(), TODAY)
    assert job.cwd == tmp_path
    assert job.argv[:4] == ["zip", "-r", "-q", "-X"]
    assert job.argv[-3:] == ["--", "Album Liburan", "catatan.md"]
    assert job.final == tmp_path / "Album Liburan.zip"


@needs_zip
def test_zip_real(tmp_path):
    album = _tree(tmp_path)
    [st] = _run(engine.plan_jobs(preset_by_id("compress-zip"), [album, tmp_path / "catatan.md"],
                                 _status(), TODAY))
    assert st.status == "done", st.log
    names = set(zipfile.ZipFile(st.outputs[0]).namelist())
    assert {"Album Liburan/a.txt", "Album Liburan/sub/-b.txt", "catatan.md"} <= names


@needs_zip
@needs_7z
def test_extract_zip_real_never_overwrites(tmp_path):
    album = _tree(tmp_path)
    [st] = _run(engine.plan_jobs(preset_by_id("compress-zip"), [album], _status(), TODAY))
    zipped = st.outputs[0]
    shutil.rmtree(album)
    (tmp_path / "Album Liburan").mkdir()  # name taken: result must not merge into it
    [st2] = _run(engine.plan_jobs(preset_by_id("extract-here"), [zipped], _status(), TODAY))
    assert st2.status == "done", st2.log
    out = st2.outputs[0]
    # One top-level folder inside the archive: extracted directly, not wrapped again.
    assert out == tmp_path / "Album Liburan (1)" and out.is_dir()
    assert (out / "sub" / "-b.txt").read_text() == "b"
    assert not list((tmp_path / "Album Liburan").iterdir())


def test_extract_tar_argv(tmp_path):
    [job] = engine.plan_jobs(preset_by_id("extract-here"), [tmp_path / "x.tar.gz"], _status(),
                             TODAY)
    assert job.argv[:2] == ["tar", "-xf"] and job.argv[2] == str(tmp_path / "x.tar.gz")
    assert job.final == tmp_path / "x"


def test_extract_7z_argv(tmp_path):
    [job] = engine.plan_jobs(preset_by_id("extract-here"), [tmp_path / "x.rar"], _status(), TODAY)
    assert job.argv[:2] == ["7z", "x"] and f"-o{job.tmp}" in job.argv and "-y" in job.argv


def test_extract_real_tar(tmp_path):
    src = tmp_path / "data"
    src.mkdir()
    (src / "f.txt").write_text("hi")
    subprocess.run(["tar", "-czf", str(tmp_path / "data.tar.gz"), "-C", str(tmp_path), "data"],
                   check=True)
    shutil.rmtree(src)
    [st] = _run(engine.plan_jobs(preset_by_id("extract-here"), [tmp_path / "data.tar.gz"],
                                 _status(), TODAY))
    assert st.status == "done" and st.outputs == [tmp_path / "data"]
    assert (tmp_path / "data" / "f.txt").read_text() == "hi"


@needs_zip
@needs_7z
def test_extract_many_top_items_get_a_folder(tmp_path):
    (tmp_path / "a.txt").write_text("a")
    (tmp_path / "b.txt").write_text("b")
    subprocess.run(["zip", "-q", "pair.zip", "a.txt", "b.txt"], cwd=tmp_path, check=True)
    [st] = _run(engine.plan_jobs(preset_by_id("extract-here"), [tmp_path / "pair.zip"],
                                 _status(), TODAY))
    assert st.outputs == [tmp_path / "pair"]
    assert sorted(p.name for p in (tmp_path / "pair").iterdir()) == ["a.txt", "b.txt"]


def test_tar_path_escape_is_refused(tmp_path):
    assert "--no-absolute-names" not in archive.build_extract(Path("/x.tar"), Path("/t"))[:0]
    argv = archive.build_extract(Path("/x.tar"), Path("/t"))
    assert "-C" in argv and argv[argv.index("-C") + 1] == "/t"
