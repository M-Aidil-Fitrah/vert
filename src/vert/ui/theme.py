"""Apply Vert's dark style to a display."""
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gtk  # noqa: E402

from vert import config  # noqa: E402

_applied = False


def apply(display: Gdk.Display | None = None) -> None:
    global _applied
    if _applied:
        return
    Adw.StyleManager.get_default().set_color_scheme(Adw.ColorScheme.FORCE_DARK)
    provider = Gtk.CssProvider()
    provider.load_from_path(str(config.DATADIR / "style.css"))
    Gtk.StyleContext.add_provider_for_display(
        display or Gdk.Display.get_default(), provider,
        Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    theme = Gtk.IconTheme.get_for_display(display or Gdk.Display.get_default())
    theme.add_search_path(str(config.DATADIR / "icons"))
    _applied = True


def wordmark(height: int = 12) -> Gtk.Picture:
    pic = Gtk.Picture.new_for_filename(str(config.DATADIR / "logo" / "vert-wordmark.png"))
    pic.set_content_fit(Gtk.ContentFit.CONTAIN)
    pic.set_can_shrink(True)
    pic.set_size_request(round(height * 978 / 345), height)
    pic.add_css_class("vert-wordmark")
    pic.set_alternative_text("Vert")
    return pic
