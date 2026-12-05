import time
from pathlib import Path

from conftest import preset_by_id
from vert import history
from vert.engine.job import Job
from vert.engine.runner import Runner, path_size
from vert.ui import progress_text as pt


def test_size_change_text():
    assert pt.size_change(12 * 1024**2, int(3.1 * 1024**2)) == "12 MB → 3.1 MB (−74%)"
    assert pt.size_change(1000, 1500) == "1000 B → 1.5 KB (+50%)"
    assert pt.size_change(0, 10) == "0 B → 10 B"
    assert pt.size_change(None, 10) is None


def test_path_size_counts_folders(tmp_path):
    (tmp_path / "d" / "e").mkdir(parents=True)
    (tmp_path / "d" / "a").write_bytes(b"x" * 10)
    (tmp_path / "d" / "e" / "b").write_bytes(b"x" * 5)
    assert path_size(tmp_path / "d") == 15
    assert path_size(tmp_path / "missing") == 0


def _job(tmp_path, name, argv, kind="tool"):
    src = tmp_path / f"{name}.txt"
    src.write_text("hello")
    tmp = tmp_path / f".vert-tmp-{name}.txt"
    return Job(preset_by_id("to-mp3"), [src], tmp_path / f"{name}-out.txt",
               [a.replace("TMP", str(tmp)).replace("SRC", str(src)) for a in argv], tmp, kind)


def test_runner_reports_sizes_and_history_keeps_them(tmp_path):
    job = _job(tmp_path, "a", ["sh", "-c", "printf 0123456789 > TMP"])
    r = Runner([job], 1, lambda i, s: None)
    r.start()
    [st] = r.wait()
    assert st.input_bytes == 5 and st.output_bytes == 10
    assert history.load()[0].sizes == [5, 10]


def test_cancel_one_job_keeps_others(tmp_path):
    slow = _job(tmp_path, "slow", ["sh", "-c", "sleep 20; cp SRC TMP"])
    fast = _job(tmp_path, "fast", ["sh", "-c", "sleep 0.5; cp SRC TMP"])
    r = Runner([slow, fast], 2, lambda i, s: None)
    r.start()
    time.sleep(0.3)
    r.cancel_job(0)
    states = r.wait()
    assert states[0].status == "cancelled" and states[1].status == "done"
    assert not slow.tmp.exists()


def test_cancel_waiting_job(tmp_path):
    first = _job(tmp_path, "first", ["sh", "-c", "sleep 0.5; cp SRC TMP"])
    queued = _job(tmp_path, "queued", ["sh", "-c", "cp SRC TMP"])
    r = Runner([first, queued], 1, lambda i, s: None)
    r.start()
    r.cancel_job(1)
    states = r.wait()
    assert states[0].status == "done" and states[1].status == "cancelled"
    assert not Path(tmp_path / "queued-out.txt").exists()
