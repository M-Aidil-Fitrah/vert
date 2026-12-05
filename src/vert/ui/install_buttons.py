"""[Install in terminal] and [Copy command] buttons for missing tools."""
from typing import Callable, Optional

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gtk  # noqa: E402

from vert import deps, installer  # noqa: E402
from vert.i18n import _  # noqa: E402


def _toast(widget: Gtk.Widget, text: str) -> None:
    show = getattr(widget.get_root(), "toast", None)
    if callable(show):
        show(text)


class InstallButtons(Gtk.Box):
    """Buttons for a list of packages, or for a ready-made command."""

    def __init__(self, packages: list[str], on_started: Callable[[], None],
                 command: Optional[str] = None):
        super().__init__(spacing=6, valign=Gtk.Align.CENTER)
        self.command = command or deps.install_command(packages)
        self.on_started = on_started

        install = Gtk.Button(label=_("Install"), tooltip_text=self.command)
        install.add_css_class("vert-primary")
        install.connect("clicked", self._install)
        self.append(install)

        copy = Gtk.Button(tooltip_text=self.command)
        inner = Gtk.Box(spacing=6)
        inner.append(Gtk.Image.new_from_icon_name("edit-copy-symbolic"))
        inner.append(Gtk.Label(label=_("Copy command")))
        copy.set_child(inner)
        copy.connect("clicked", self._copy)
        self.append(copy)

    def _set_clipboard(self) -> None:
        Gdk.Display.get_default().get_clipboard().set(self.command)

    def _copy(self, _btn) -> None:
        self._set_clipboard()
        _toast(self, _("Command copied. Paste it into a terminal."))

    def _install(self, _btn) -> None:
        self._set_clipboard()
        if installer.open_in_terminal(self.command):
            _toast(self, _("Opened in a terminal. Enter your password there; "
                           "Vert checks again when you come back."))
            self.on_started()
        else:
            _toast(self, _("No terminal found. The command is copied; paste it into one."))
