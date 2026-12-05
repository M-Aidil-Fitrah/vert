from pathlib import Path

import pytest

from conftest import preset_by_id
from vert import deps, history, nautilus_logic as nl, preset_ops as ops, presets
from vert.ui import donut_geometry as g


def test_digit_index():
    assert g.digit_index("1", 6) == 0
    assert g.digit_index("6", 6) == 5
    assert g.digit_index("7", 6) == -1
    assert g.digit_index("0", 6) == -1
    assert g.digit_index("a", 6) == -1


def test_match_index_by_label_then_name():
    labels = [("MP3", "To MP3"), ("PDF", "Images to PDF"), ("PNG", "To PNG")]
    assert g.match_index(labels, "p") == 1
    assert g.match_index(labels, "png") == 2
    assert g.match_index(labels, "images") == 1
    assert g.match_index(labels, "zzz") == -1


@pytest.fixture
def tools(monkeypatch):
    st = deps.DepStatus(binaries={b: True for b in deps.BINARIES}, h264_encoder="libx264",
                        img2pdf=True)
    monkeypatch.setattr(deps, "cached", lambda *a, **k: st)


def test_last_preset_from_history(tmp_path):
    assert history.last_preset_id() is None
    history.record(preset_by_id("to-png"), [tmp_path / "a.jpg"], [tmp_path / "a.png"])
    assert history.last_preset_id() == "to-png"


def test_repeat_offered_when_last_preset_fits(tools, tmp_path):
    history.record(preset_by_id("to-png"), [tmp_path / "a.jpg"], [tmp_path / "a.png"])
    jpg = tmp_path / "b.jpg"
    jpg.write_bytes(b"x")
    p = nl.repeat_preset([jpg])
    assert p is not None and p.id == "to-png"
    mp3 = tmp_path / "c.mp3"
    mp3.write_bytes(b"x")
    assert nl.repeat_preset([mp3]) is None


def test_repeat_skips_undone(tools, tmp_path):
    out = tmp_path / "a.png"
    out.write_text("x")
    history.record(preset_by_id("to-png"), [tmp_path / "a.jpg"], [out])
    history.undo(history.load()[0].id, trash=lambda p: None)
    assert history.last_preset_id() is None


def test_repeat_command(tmp_path):
    cmd = nl.repeat_command("to-png", [tmp_path / "-a.jpg"])
    assert cmd[-5:] == ["convert", "--preset", "to-png", "--", str(tmp_path / "-a.jpg")]


def test_filter_presets():
    cfg = presets.load_defaults()
    groups = ops.filter_presets(cfg, "pdf")
    assert "documents" in groups and "images" not in groups
    ids = [p.id for items in groups.values() for p in items]
    assert "merge-pdf" in ids and "to-mp3" not in ids
    assert ops.filter_presets(cfg, "") == ops.grouped(cfg)
    assert [p.id for p in ops.filter_presets(cfg, "whatsapp")["video"]] == ["whatsapp-video"]
