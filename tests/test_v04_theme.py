import re

import pytest

from vert import config, presets

gi = pytest.importorskip("gi")
gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402


def _errors(*names):
    errors = []
    for name in names:
        provider = Gtk.CssProvider()
        provider.connect("parsing-error", lambda _p, _s, err: errors.append(err.message))
        provider.load_from_path(str(config.DATADIR / name))
    return errors


def test_both_palettes_parse():
    assert _errors("colors-dark.css", "colors-light.css", "style.css") == []


def test_palettes_define_the_same_names():
    names = lambda f: set(re.findall(r"@define-color (\w+)", (config.DATADIR / f).read_text()))
    assert names("colors-dark.css") == names("colors-light.css")
    used = set(re.findall(r"@(vert_\w+)", (config.DATADIR / "style.css").read_text()))
    assert used <= names("colors-dark.css")


def test_style_has_no_hardcoded_white_or_black():
    css = (config.DATADIR / "style.css").read_text()
    assert "rgba(255, 255, 255" not in css and "rgba(0, 0, 0" not in css


def test_accent_is_emerald_in_both():
    for f in ("colors-dark.css", "colors-light.css"):
        assert "--accent-bg-color: #2e9a70" in (config.DATADIR / f).read_text()


def test_dark_wordmark_exists():
    assert (config.DATADIR / "logo" / "vert-wordmark-dark.png").exists()


def test_donut_palettes_differ():
    from vert.ui import donut
    assert donut.palette(dark=True)["ink"] != donut.palette(dark=False)["ink"]


def test_welcome_flag_roundtrip():
    cfg = presets.load_defaults()
    assert cfg.settings.welcome_done is False
    cfg.settings.welcome_done = True
    assert presets.parse(presets.to_dict(cfg)).settings.welcome_done is True


def test_welcome_tools_line():
    from vert.ui.welcome import tools_line
    assert tools_line(0) == "All converters are installed."
    assert "2" in tools_line(2)
