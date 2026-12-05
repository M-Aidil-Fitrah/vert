"""First-run guide: restart Files, check tools, how to use the ring."""
import subprocess
from typing import Callable

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from vert.i18n import _, ngettext  # noqa: E402
from vert.ui import theme  # noqa: E402


def tools_line(missing: int) -> str:
    if missing == 0:
        return _("All converters are installed.")
    return ngettext("{n} converter is not installed yet. The General page lists it with an "
                    "Install button.",
                    "{n} converters are not installed yet. The General page lists them with "
                    "Install buttons.", missing).format(n=missing)


def _step(number: str, title: str, body: str, action=None) -> Gtk.Widget:
    row = Gtk.Box(spacing=12)
    row.add_css_class("vert-row")
    badge = Gtk.Label(label=number, valign=Gtk.Align.START)
    badge.add_css_class("vert-step")
    row.append(badge)
    text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True)
    head = Gtk.Label(label=title, xalign=0)
    head.add_css_class("heading")
    text.append(head)
    detail = Gtk.Label(label=body, xalign=0, wrap=True)
    detail.add_css_class("vert-dim")
    text.append(detail)
    row.append(text)
    if action is not None:
        action.set_valign(Gtk.Align.CENTER)
        row.append(action)
    return row


class WelcomeWindow(Gtk.Window):
    def __init__(self, parent: Gtk.Window, missing_tools: int, on_done: Callable[[], None],
                 on_show_general: Callable[[], None]):
        super().__init__(transient_for=parent, modal=True, title="Vert", default_width=460,
                         resizable=False)
        self.add_css_class("vert-window")
        self.on_done = on_done
        header = Gtk.HeaderBar()
        header.set_title_widget(Gtk.Box())
        header.pack_start(theme.wordmark(12))
        self.set_titlebar(header)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_top=18,
                      margin_bottom=16, margin_start=18, margin_end=18)
        title = Gtk.Label(label=_("Welcome to Vert"), xalign=0)
        title.add_css_class("vert-title")
        box.append(title)

        steps = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        steps.add_css_class("vert-glass")
        restart = Gtk.Button(label=_("Restart Files"))
        restart.connect("clicked", self._restart_files)
        steps.append(_step("1", _("Restart Files"),
                           _("Files loads the Vert menu when it starts."), restart))
        tools = None
        if missing_tools:
            tools = Gtk.Button(label=_("Show"))
            tools.connect("clicked", lambda _b: (on_show_general(), self.close()))
        steps.append(_step("2", _("Converters"), tools_line(missing_tools), tools))
        steps.append(_step("3", _("Convert"),
                           _("Right-click files in Files and choose Convert with Vert. Pick a "
                             "format in the ring, or press 1–8, or type its name.")))
        box.append(steps)

        done = Gtk.Button(label=_("Start"), halign=Gtk.Align.END)
        done.add_css_class("vert-primary")
        done.connect("clicked", lambda _b: self.close())
        box.append(done)
        self.set_child(box)
        self.connect("close-request", lambda *_a: (self.on_done(), False)[1])

    def _restart_files(self, btn) -> None:
        subprocess.Popen(["nautilus", "-q"], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        btn.set_label(_("Restarted"))
        btn.set_sensitive(False)
