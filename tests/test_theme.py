import pytest

from vert import config
from vert.ui import icons


def test_category_icons():
    assert icons.category_icon("audio") == "audio-x-generic-symbolic"
    assert icons.category_icon("video") == "video-x-generic-symbolic"
    assert icons.category_icon("image") == "image-x-generic-symbolic"
    assert icons.category_icon("office") == "x-office-document-symbolic"
    assert icons.category_icon("pdf") == "x-office-document-symbolic"


def test_stylesheet_parses_without_errors():
    gi = pytest.importorskip("gi")
    gi.require_version("Gtk", "4.0")
    from gi.repository import Gtk

    errors = []
    provider = Gtk.CssProvider()
    provider.connect("parsing-error", lambda _p, _s, err: errors.append(err.message))
    provider.load_from_path(str(config.DATADIR / "style.css"))
    assert errors == []


def test_stylesheet_uses_only_design_accent():
    css = (config.DATADIR / "style.css").read_text()
    assert "@vert_emerald" in css and "gradient" not in css
    for palette in ("colors-dark.css", "colors-light.css"):
        assert "@define-color vert_emerald #2e9a70" in (config.DATADIR / palette).read_text()


def test_interactive_elements_have_transitions():
    css = (config.DATADIR / "style.css").read_text()
    assert css.count("transition:") >= 4
    assert "transition-duration" not in css or "150ms" in css


def test_chevron_rotates_when_expanded():
    css = (config.DATADIR / "style.css").read_text()
    assert ".vert-cat.expanded .vert-chevron" in css
    assert "-gtk-icon-transform: rotate(90deg)" in css


def test_sidebar_uses_window_background():
    css = (config.DATADIR / "style.css").read_text()
    block = css[css.index(".vert-sidebar {"):]
    block = block[:block.index("}")]
    assert "background-color" not in block
    assert "border-right" in block
