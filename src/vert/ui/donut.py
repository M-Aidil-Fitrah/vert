"""The ring menu that opens at the pointer.

The window is transparent and monitor-sized, and is maximized rather than
fullscreened (a fullscreen transparent window renders black on GNOME). When
the surface appears under the pointer the compositor sends an "enter" event
with the pointer position, which is where the ring is drawn.
"""
import math
import subprocess
import time
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

from vert import config  # noqa: E402
from vert.i18n import _  # noqa: E402
from vert.pick import hub_label  # noqa: E402
from vert.presets import Preset  # noqa: E402
from vert.ui import donut_geometry as geo  # noqa: E402

FALLBACK_MS = 600

def _rgb(hexcode: str) -> tuple:
    return tuple(int(hexcode[i:i + 2], 16) / 255 for i in (1, 3, 5))


EMERALD = _rgb("#2e9a70")


def palette(dark: bool) -> dict:
    """Ring colours for the current theme; emerald marks the hovered segment in both."""
    if dark:
        return {"ink": _rgb("#262624"), "hub": _rgb("#1f1e1d"), "text": _rgb("#ebe8e1"),
                "faint": _rgb("#6f6c66"), "line": (1, 1, 1), "on_emerald": (0.85, 0.95, 0.90),
                "on_emerald_title": _rgb("#ebe8e1")}
    return {"ink": _rgb("#f7f6f3"), "hub": _rgb("#eceae5"), "text": _rgb("#1f1e1d"),
            "faint": _rgb("#76726b"), "line": (0, 0, 0), "on_emerald": (0.93, 0.98, 0.95),
            "on_emerald_title": (1, 1, 1)}


class DonutWindow(Gtk.ApplicationWindow):
    def __init__(self, app: Gtk.Application, files: list[Path], presets: list[Preset]):
        super().__init__(application=app, title="Vert")
        self.files = files
        self.all_presets = presets
        self.page = 0
        self.items: list = []
        self.center = None
        self.placed_by_pointer = False
        self.sized = False
        self.pending = None
        self.hover = -1
        self.typed = ""
        self.typed_at = 0.0
        self.levels: dict[int, float] = {}   # hover highlight per segment, 0..1
        self.opened_at = None
        self.last_frame = None
        self.ticking = False
        self.animate = Gtk.Settings.get_default().props.gtk_enable_animations
        self._paginate()

        self.add_css_class("vert-overlay")
        self.set_decorated(False)
        area = Gtk.DrawingArea()
        area.set_draw_func(self._draw)
        area.connect("resize", self._on_resize)
        area.set_focusable(True)
        self.area = area
        self.set_child(area)

        motion = Gtk.EventControllerMotion()
        motion.connect("enter", self._on_pointer)
        motion.connect("motion", self._on_pointer)
        area.add_controller(motion)
        click = Gtk.GestureClick()
        click.connect("pressed", self._on_click)
        area.add_controller(click)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self._on_key)
        self.add_controller(keys)

        # Behave like a popup: leaving the ring for another window closes it.
        self.was_active = False
        self.dismissed = False
        self.connect("notify::is-active", self._on_active_changed)

        monitors = Gdk.Display.get_default().get_monitors()
        if monitors.get_n_items():
            geom = monitors.get_item(0).get_geometry()
            self.set_default_size(geom.width, geom.height)
        self.maximize()

    def _on_active_changed(self, *_args) -> None:
        if self.is_active():
            self.was_active = True
        elif self.was_active:
            self._dismiss()

    def _dismiss(self) -> None:
        """Close once, however many events ask for it."""
        if self.dismissed:
            return
        self.dismissed = True
        self.close()

    # -- items --------------------------------------------------------------
    def _paginate(self) -> None:
        per_page = geo.MAX_SEGMENTS - 1
        start = self.page * per_page
        rest = self.all_presets[start:]
        self.items = geo.layout(rest)
        self.hover = -1
        self.levels = {}

    def _labels(self, item) -> tuple[str, str]:
        if item == "more":
            hidden = len(self.all_presets) - (self.page + 1) * (geo.MAX_SEGMENTS - 1)
            return _("More"), _("{n} more").format(n=hidden)
        return item.short, item.hint

    # -- placement ----------------------------------------------------------
    def _on_resize(self, _area, w, h) -> None:
        if not self.sized and w > 0 and h > 0:
            self.sized = True
            GLib.timeout_add(FALLBACK_MS, self._fallback)
            if self.pending:
                self._place(*self.pending, by_pointer=True)

    def _place(self, x, y, by_pointer: bool) -> None:
        if not self.sized:
            self.pending = (x, y)
            return
        if self.center is not None and (self.placed_by_pointer or not by_pointer):
            return
        first = self.center is None
        self.center = geo.clamp_center(x, y, self.area.get_width(), self.area.get_height())
        self.placed_by_pointer = by_pointer
        if first:
            self.opened_at = time.monotonic()
            self._kick()
        self.area.queue_draw()

    def _fallback(self) -> bool:
        if self.center is None:
            self._place(self.area.get_width() / 2, self.area.get_height() / 2, by_pointer=False)
        return False

    # -- input --------------------------------------------------------------
    def _on_pointer(self, _ctrl, x, y) -> None:
        self._place(x, y, by_pointer=True)
        if self.center is None:
            return
        idx = geo.segment_at(*self.center, x, y, len(self.items))
        if idx != self.hover:
            self.hover = idx
            self._kick()

    def _on_click(self, _gesture, _n, x, y) -> None:
        if self.center is None:
            return
        idx = geo.segment_at(*self.center, x, y, len(self.items))
        if idx < 0:
            self._dismiss()
            return
        self._activate(idx)

    def _on_key(self, _ctrl, keyval, _code, _state) -> bool:
        if keyval == Gdk.KEY_Escape:
            self._dismiss()
            return True
        if keyval in (Gdk.KEY_Right, Gdk.KEY_Down, Gdk.KEY_Tab):
            self.hover = geo.next_index(self.hover, len(self.items), 1)
        elif keyval in (Gdk.KEY_Left, Gdk.KEY_Up, Gdk.KEY_ISO_Left_Tab):
            self.hover = geo.next_index(self.hover, len(self.items), -1)
        elif keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_space) and self.hover >= 0:
            self._activate(self.hover)
            return True
        else:
            char = chr(Gdk.keyval_to_unicode(keyval) or 0)
            idx = geo.digit_index(char, len(self.items))
            if idx >= 0:
                self._activate(idx)  # 1..8 choose directly
                return True
            if not char.isprintable() or not char.strip():
                return False
            now = time.monotonic()
            self.typed = (self.typed if now - self.typed_at < 1.0 else "") + char
            self.typed_at = now
            match = geo.match_index([self._labels(i) if i == "more" else (i.short, i.name)
                                     for i in self.items], self.typed)
            if match < 0:
                return True
            self.hover = match
        self._kick()
        return True

    def _activate(self, idx: int) -> None:
        item = self.items[idx]
        if item == "more":
            self.page += 1
            self._paginate()
            self.opened_at = time.monotonic()
            self._kick()
            return
        subprocess.Popen(config.vert_command() + ["convert", "--preset", item.id, "--",
                                                  *map(str, self.files)],
                         start_new_session=True)
        self._dismiss()

    # -- animation ----------------------------------------------------------
    def _kick(self) -> None:
        """Start the frame clock until hover levels and the open scale settle."""
        if not self.animate:
            self.levels = {i: 1.0 for i in [self.hover] if i >= 0}
            self.area.queue_draw()
            return
        if not self.ticking:
            self.ticking = True
            self.last_frame = time.monotonic()
            self.area.add_tick_callback(self._tick)

    def _tick(self, _widget, _clock) -> bool:
        now = time.monotonic()
        step = (now - self.last_frame) * 1000 / geo.HOVER_MS
        self.last_frame = now
        busy = False
        for i in range(len(self.items)):
            target = 1.0 if i == self.hover else 0.0
            level = self.levels.get(i, 0.0)
            if level != target:
                level = min(level + step, target) if target > level else max(level - step, target)
                self.levels[i] = level
                busy = busy or level != target
        if self.opened_at is not None and (now - self.opened_at) * 1000 < geo.OPEN_MS:
            busy = True
        self.area.queue_draw()
        if not busy:
            self.ticking = False
        return busy

    def _open_progress(self) -> float:
        if not self.animate or self.opened_at is None:
            return 1.0
        return min((time.monotonic() - self.opened_at) * 1000 / geo.OPEN_MS, 1.0)

    # -- drawing ------------------------------------------------------------
    def _draw(self, _area, cr, _w, _h) -> None:
        if self.center is None:
            return
        cx, cy = self.center
        n = len(self.items)
        t = self._open_progress()
        from vert.ui.theme import is_dark
        pal = palette(is_dark())
        cr.push_group()
        cr.translate(cx, cy)
        cr.scale(geo.open_scale(t), geo.open_scale(t))
        cr.translate(-cx, -cy)
        for i in range(10, 0, -1):
            cr.set_source_rgba(0, 0, 0, 0.035)
            cr.arc(cx, cy + 8, geo.R_OUT + i * 1.6, 0, 2 * math.pi)
            cr.fill()
        for i, item in enumerate(self.items):
            a0 = i / n * 2 * math.pi + geo.GAP
            a1 = (i + 1) / n * 2 * math.pi - geo.GAP
            c0, c1 = a0 - math.pi / 2, a1 - math.pi / 2
            cr.new_path()
            cr.arc(cx, cy, geo.R_OUT, c0, c1)
            cr.arc_negative(cx, cy, geo.R_IN, c1, c0)
            cr.close_path()
            level = geo.ease_out(self.levels.get(i, 0.0))
            cr.set_source_rgba(*geo.mix(pal["ink"], EMERALD, level), 0.97 + 0.03 * level)
            cr.fill_preserve()
            cr.set_source_rgba(*pal["line"], 0.07)
            cr.set_line_width(1)
            cr.stroke()
            title, hint = self._labels(item)
            mid = (a0 + a1) / 2
            r = (geo.R_OUT + geo.R_IN) / 2
            tx, ty = cx + r * math.sin(mid), cy - r * math.cos(mid)
            _text(cr, title, tx, ty - 1, 13.5, True,
                  geo.mix(pal["text"], pal["on_emerald_title"], level))
            _text(cr, hint, tx, ty + 14, 10.5, False,
                  geo.mix(pal["faint"], pal["on_emerald"], level))
        cr.new_path()
        cr.arc(cx, cy, geo.R_IN - 6, 0, 2 * math.pi)
        cr.set_source_rgb(*pal["hub"])
        cr.fill_preserve()
        cr.set_source_rgba(*pal["line"], 0.08)
        cr.stroke()
        _text(cr, hub_label(self.files), cx, cy - 2, 12, False, pal["text"])
        _text(cr, _("Esc to cancel"), cx, cy + 14, 10.5, False, pal["faint"])
        cr.pop_group_to_source()
        cr.paint_with_alpha(geo.ease_out(t))


def _text(cr, s, x, y, size, bold, rgb) -> None:
    cr.select_font_face("Adwaita Sans", 0, 1 if bold else 0)
    cr.set_font_size(size)
    ext = cr.text_extents(s)
    cr.move_to(x - ext.width / 2 - ext.x_bearing, y)
    cr.set_source_rgb(*rgb)
    cr.show_text(s)
