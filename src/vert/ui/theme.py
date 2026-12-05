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


def wordmark(height: int = 12) -> Gtk.Widget:
    """The white "Vert" wordmark drawn at a fixed height, sharp on HiDPI."""
    import cairo

    surface = cairo.ImageSurface.create_from_png(
        str(config.DATADIR / "logo" / "vert-wordmark.png"))
    scale = height / surface.get_height()
    width = round(surface.get_width() * scale)

    def draw(_area, cr, _w, _h):
        cr.scale(scale, scale)
        cr.set_source_surface(surface, 0, 0)
        cr.get_source().set_filter(cairo.FILTER_GOOD)
        cr.paint_with_alpha(0.92)

    area = Gtk.DrawingArea(content_width=width, content_height=height,
                           valign=Gtk.Align.CENTER)
    area.set_draw_func(draw)
    area.update_property([Gtk.AccessibleProperty.LABEL], ["Vert"])
    return area
