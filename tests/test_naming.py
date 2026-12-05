from datetime import date
from pathlib import Path

import pytest

from vert.naming import render_name, temp_path, unique_path
from vert.presets import PresetError


def test_render_tokens():
    assert render_name("{name}-{preset}.{ext}", Path("/x/rapat.m4a"), "mp3", "to-mp3",
                       date(2026, 12, 5)) == "rapat-to-mp3.mp3"


def test_render_date_token():
    assert render_name("{name} {date}.{ext}", Path("a.png"), "jpg", "p",
                       date(2026, 12, 5)) == "a 2026-12-05.jpg"


def test_render_unknown_token_raises():
    with pytest.raises(PresetError):
        render_name("{nama}.{ext}", Path("a.png"), "jpg", "p", date(2026, 1, 1))


def test_render_rejects_path_separator():
    with pytest.raises(PresetError):
        render_name("../{name}.{ext}", Path("a.png"), "jpg", "p", date(2026, 1, 1))


def test_unique_path_free_name(tmp_path):
    assert unique_path(tmp_path, "a.png") == tmp_path / "a.png"


def test_unique_path_never_reuses(tmp_path):
    (tmp_path / "a.png").touch()
    (tmp_path / "a (1).png").touch()
    assert unique_path(tmp_path, "a.png") == tmp_path / "a (2).png"


def test_unicode_and_dash_names(tmp_path):
    assert unique_path(tmp_path, "-liburan é.jpg").name == "-liburan é.jpg"


def test_temp_path_is_hidden_and_keeps_suffix(tmp_path):
    t = temp_path(tmp_path / "sale 50%d.mp3")
    assert t.parent == tmp_path and t.name.startswith(".vert-tmp-") and t.suffix == ".mp3"
    assert "sale" not in t.name and t != temp_path(tmp_path / "sale 50%d.mp3")


def test_unique_path_skips_reserved(tmp_path):
    reserved = {tmp_path / "a.png"}
    assert unique_path(tmp_path, "a.png", reserved) == tmp_path / "a (1).png"
