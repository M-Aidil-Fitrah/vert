"""[Install] and [Copy command] buttons for packages Vert is missing."""
from typing import Callable, Optional

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gtk  # noqa: E402

from vert import deps, installer  # noqa: E402
from vert.i18n import _  # noqa: E402


def _toast(widget: Gtk.Widget, text: str) -> None:
    root = widget.get_root()
    show = getattr(root, "toast", None)
    if callable(show):
        show(text)


class InstallButtons(Gtk.Box):
    """Buttons for one set of packages, or copy-only for a ready-made command."""

    def __init__(self, packages: list[str], on_installed: Callable[[], None],
                 command: Optional[str] = None):
        super().__init__(spacing=6, valign=Gtk.Align.CENTER)
        self.packages = packages
        self.on_installed = on_installed
        self.command = command or deps.install_command(packages)

        if packages and command is None and installer.available():
            self.install_btn = Gtk.Button(label=_("Install"))
            self.install_btn.add_css_class("vert-primary")
            self.install_btn.set_tooltip_text(
                _("Opens GNOME Software to install {pkgs}").format(pkgs=", ".join(packages)))
            self.install_btn.connect("clicked", self._install)
            self.append(self.install_btn)

        copy = Gtk.Button(tooltip_text=self.command)
        inner = Gtk.Box(spacing=6)
        inner.append(Gtk.Image.new_from_icon_name("edit-copy-symbolic"))
        inner.append(Gtk.Label(label=_("Copy command")))
        copy.set_child(inner)
        copy.connect("clicked", self._copy)
        self.append(copy)

    def _copy(self, _btn) -> None:
        Gdk.Display.get_default().get_clipboard().set(self.command)
        _toast(self, _("Command copied. Paste it into a terminal."))

    def _install(self, btn) -> None:
        btn.set_sensitive(False)
        btn.set_label(_("Installing…"))

        def done(ok: bool, error: Optional[str]) -> None:
            btn.set_sensitive(True)
            btn.set_label(_("Install"))
            if ok:
                _toast(self, _("Installed"))
                self.on_installed()
            else:
                _toast(self, _("Not installed: {error}").format(error=error))

        installer.install(self.packages, done)
