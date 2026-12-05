"""Apply Vert's style and follow the system light/dark preference."""
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gtk  # noqa: E402

from vert import config  # noqa: E402

_applied = False
_palette = None
_display = None


def is_dark() -> bool:
    return Adw.StyleManager.get_default().get_dark()


def _load_palette(*_args) -> None:
    global _palette
    if _palette is not None:
        Gtk.StyleContext.remove_provider_for_display(_display, _palette)
    _palette = Gtk.CssProvider()
    name = "colors-dark.css" if is_dark() else "colors-light.css"
    _palette.load_from_path(str(config.DATADIR / name))
    # Just below the main style so @vert_* names resolve from it.
    Gtk.StyleContext.add_provider_for_display(_display, _palette,
                                              Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION - 1)


def apply(display: Gdk.Display | None = None) -> None:
    global _applied, _display
    if _applied:
        return
    _display = display or Gdk.Display.get_default()
    manager = Adw.StyleManager.get_default()
    manager.set_color_scheme(Adw.ColorScheme.DEFAULT)  # follow the system
    _load_palette()
    manager.connect("notify::dark", _load_palette)
    provider = Gtk.CssProvider()
    provider.load_from_path(str(config.DATADIR / "style.css"))
    Gtk.StyleContext.add_provider_for_display(_display, provider,
                                              Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    Gtk.IconTheme.get_for_display(_display).add_search_path(str(config.DATADIR / "icons"))
    _applied = True


def wordmark(height: int = 12) -> Gtk.Widget:
    """The "Vert" wordmark at a fixed height: white on dark, dark on light."""
    import cairo

    logos = {dark: cairo.ImageSurface.create_from_png(str(
        config.DATADIR / "logo" / ("vert-wordmark.png" if dark else "vert-wordmark-dark.png")))
        for dark in (True, False)}
    sample = logos[True]
    scale = height / sample.get_height()
    width = round(sample.get_width() * scale)

    def draw(_area, cr, _w, _h):
        cr.scale(scale, scale)
        cr.set_source_surface(logos[is_dark()], 0, 0)
        cr.get_source().set_filter(cairo.FILTER_GOOD)
        cr.paint_with_alpha(0.92)

    area = Gtk.DrawingArea(content_width=width, content_height=height,
                           valign=Gtk.Align.CENTER)
    area.set_draw_func(draw)
    area.update_property([Gtk.AccessibleProperty.LABEL], ["Vert"])
    manager = Adw.StyleManager.get_default()
    handler = manager.connect("notify::dark", lambda *_a: area.queue_draw())
    area.connect("destroy", lambda *_a: manager.disconnect(handler))
    return area
