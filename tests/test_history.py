import json

from conftest import preset_by_id
from vert import history


def test_record_and_load_newest_first(xdg, tmp_path):
    out = tmp_path / "a.mp3"
    out.write_text("x")
    history.record(preset_by_id("to-mp3"), [tmp_path / "a.wav"], [out])
    history.record(preset_by_id("to-png"), [tmp_path / "b.jpg"], [tmp_path / "b.png"])
    entries = history.load()
    assert [e.preset_name for e in entries] == ["To PNG", "To MP3"]
    assert entries[1].outputs == [str(out)] and not entries[1].undone


def test_keeps_only_last_50(xdg, tmp_path):
    for i in range(60):
        history.record(preset_by_id("to-mp3"), [tmp_path / f"{i}.wav"], [tmp_path / f"{i}.mp3"])
    entries = history.load()
    assert len(entries) == 50 and entries[0].inputs == [str(tmp_path / "59.wav")]


def test_undo_trashes_outputs_and_marks_entry(xdg, tmp_path):
    out = tmp_path / "a.mp3"
    out.write_text("x")
    history.record(preset_by_id("to-mp3"), [tmp_path / "a.wav"], [out, tmp_path / "gone.mp3"])
    entry = history.load()[0]
    trashed = []
    assert history.undo(entry.id, trash=trashed.append).moved == [out]
    assert trashed == [out]
    assert history.load()[0].undone
    assert history.undo(entry.id, trash=trashed.append).moved == []  # second undo: nothing


def test_corrupt_history_is_empty(xdg):
    p = history.history_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("{nope")
    assert history.load() == []
    history.record(preset_by_id("to-mp3"), [], [])
    assert len(history.load()) == 1


def test_clear(xdg, tmp_path):
    history.record(preset_by_id("to-mp3"), [], [])
    history.clear()
    assert history.load() == []


def test_history_lives_in_state_dir(xdg):
    assert history.history_path() == xdg / "state" / "vert" / "history.json"


def test_runner_records_successful_jobs_only(xdg, tmp_path):
    from vert.engine.job import Job
    from vert.engine.runner import Runner
    src = tmp_path / "a.txt"
    src.write_text("x")
    good_tmp, bad_tmp = tmp_path / ".vert-tmp-1.txt", tmp_path / ".vert-tmp-2.txt"
    jobs = [Job(preset_by_id("to-mp3"), [src], tmp_path / "b.txt", ["cp", str(src),
                str(good_tmp)], good_tmp, "tool"),
            Job(preset_by_id("to-png"), [src], tmp_path / "c.txt", ["false"], bad_tmp, "tool")]
    r = Runner(jobs, 2, lambda i, s: None)
    r.start()
    r.wait()
    entries = history.load()
    assert len(entries) == 1 and entries[0].outputs == [str(tmp_path / "b.txt")]
