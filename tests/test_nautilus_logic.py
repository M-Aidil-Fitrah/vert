from pathlib import Path

import pytest

from vert import deps, nautilus_logic as nl


@pytest.fixture
def tools(monkeypatch):
    st = deps.DepStatus(binaries={b: True for b in deps.BINARIES}, h264_encoder="libx264",
                        img2pdf=True)
    monkeypatch.setattr(deps, "cached", lambda *a, **k: st)


def _file(tmp_path, name):
    p = tmp_path / name
    p.write_bytes(b"x")
    return p


def test_jpg_shows(xdg, tools, tmp_path):
    assert nl.should_show([_file(tmp_path, "a.jpg")])


def test_mixed_offers_zip(xdg, tools, tmp_path, monkeypatch):
    assert nl.should_show([_file(tmp_path, "a.jpg"), _file(tmp_path, "b.mp4")])


def test_nothing_matching_hides_menu(xdg, tools, tmp_path, monkeypatch):
    monkeypatch.setattr(nl.pick, "candidates", lambda paths: [])
    assert not nl.should_show([_file(tmp_path, "a.jpg")])


def _old_folder_hidden(xdg, tools, tmp_path):
    (tmp_path / "dir.jpg").mkdir()
    assert not nl.should_show([tmp_path / "dir.jpg"])


def test_non_local_hidden(xdg, tools):
    assert not nl.should_show([None])


def test_empty_selection_hidden(xdg, tools):
    assert not nl.should_show([])


def test_corrupt_presets_do_not_raise(xdg, tools, tmp_path, monkeypatch):
    def boom(*_a):
        raise RuntimeError("broken")
    monkeypatch.setattr(nl.pick, "candidates", boom)
    assert nl.should_show([_file(tmp_path, "a.jpg")]) is False


def test_pick_command(tmp_path):
    cmd = nl.pick_command([tmp_path / "-a.jpg"])
    assert cmd[-3:] == ["pick", "--", str(tmp_path / "-a.jpg")]


def test_folder_now_shows_zip(xdg, tools, tmp_path):
    (tmp_path / "dir.jpg").mkdir()
    assert nl.should_show([tmp_path / "dir.jpg"])
