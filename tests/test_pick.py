from pathlib import Path

import pytest

from vert import deps, pick


@pytest.fixture
def all_tools(monkeypatch):
    st = deps.DepStatus(binaries={b: True for b in deps.BINARIES}, h264_encoder="libx264",
                        img2pdf=True)
    monkeypatch.setattr(deps, "cached", lambda *a, **k: st)
    return st


def test_candidates_for_jpg(xdg, all_tools):
    ids = [p.id for p in pick.candidates([Path("/p/a.jpg")])]
    assert "to-png" in ids and "to-mp3" not in ids


def test_candidates_for_mixed_selection_only_zip(xdg, all_tools):
    assert [p.id for p in pick.candidates([Path("/p/a.jpg"), Path("/p/b.mp4")])] == \
        ["compress-zip"]


def test_candidates_for_unknown_type_is_empty(xdg, all_tools):
    assert [p.id for p in pick.candidates([Path("/p/a.xyz")])] == ["compress-zip"]


def test_candidates_skip_unavailable(xdg, all_tools):
    all_tools.h264_encoder = None
    ids = [p.id for p in pick.candidates([Path("/p/a.mkv")])]
    assert "to-mp4" not in ids and "to-webm" in ids


def test_hub_label():
    assert pick.hub_label([Path("/p/liburan.jpg")]) == "liburan.jpg"
    assert pick.hub_label([Path("/p/a.jpg"), Path("/p/b.jpg")]) == "2 files"
    long = pick.hub_label([Path("/p/" + "x" * 40 + ".jpg")])
    assert len(long) <= 18 and long.endswith("…")


def test_candidates_accept_folders_and_unknown_for_any(xdg, all_tools, tmp_path):
    (tmp_path / "album").mkdir()
    ids = [p.id for p in pick.candidates([tmp_path / "album", tmp_path / "x.weird"])]
    assert ids == ["compress-zip"]
