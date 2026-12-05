"""Ask for a PDF password, typed twice. The value is never stored."""
from typing import Callable, Optional

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from vert.i18n import _  # noqa: E402
from vert.ui import theme  # noqa: E402


def check_password(first: str, second: str) -> Optional[str]:
    """None when acceptable, otherwise the reason to show."""
    if not first:
        return _("Type a password")
    if first != second:
        return _("The passwords do not match")
    if "\n" in first or "\r" in first:
        return _("The password cannot contain line breaks")
    return None


class PasswordWindow(Gtk.ApplicationWindow):
    def __init__(self, app: Gtk.Application, on_done: Callable[[Optional[str]], None]):
        super().__init__(application=app, title="Vert", default_width=360, resizable=False)
        self.add_css_class("vert-window")
        self.on_done = on_done
        self.answered = False
        header = Gtk.HeaderBar()
        header.set_title_widget(Gtk.Box())
        header.pack_start(theme.wordmark(12))
        self.set_titlebar(header)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin_top=16,
                      margin_bottom=14, margin_start=16, margin_end=16)
        title = Gtk.Label(label=_("Protect PDF with a password"), xalign=0)
        title.add_css_class("heading")
        box.append(title)
        hint = Gtk.Label(label=_("Anyone opening the PDF will need this password. "
                                 "Vert does not keep it."), xalign=0, wrap=True)
        hint.add_css_class("vert-faint")
        box.append(hint)
        self.first = Gtk.PasswordEntry(show_peek_icon=True, placeholder_text=_("Password"))
        self.second = Gtk.PasswordEntry(show_peek_icon=True,
                                        placeholder_text=_("Type it again"))
        self.second.connect("activate", self._ok)
        box.append(self.first)
        box.append(self.second)
        self.error = Gtk.Label(xalign=0, visible=False)
        self.error.add_css_class("vert-danger")
        box.append(self.error)
        buttons = Gtk.Box(spacing=6, halign=Gtk.Align.END, margin_top=4)
        cancel = Gtk.Button(label=_("Cancel"))
        cancel.connect("clicked", lambda _b: self.close())
        ok = Gtk.Button(label=_("Protect"))
        ok.add_css_class("vert-primary")
        ok.connect("clicked", self._ok)
        buttons.append(cancel)
        buttons.append(ok)
        box.append(buttons)
        self.set_child(box)
        self.connect("close-request", self._on_close)

    def _ok(self, *_args) -> None:
        problem = check_password(self.first.get_text(), self.second.get_text())
        if problem:
            self.error.set_label(problem)
            self.error.set_visible(True)
            return
        self.answered = True
        self.on_done(self.first.get_text())
        self.close()

    def _on_close(self, *_args) -> bool:
        if not self.answered:
            self.on_done(None)
        return False
