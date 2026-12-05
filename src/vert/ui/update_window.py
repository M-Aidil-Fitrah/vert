"""Release notes and the Update button; also "What's new" after an update."""
import subprocess
import threading
from typing import Callable, Optional

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk  # noqa: E402

from vert import config, updater  # noqa: E402
from vert.i18n import _  # noqa: E402
from vert.ui import theme  # noqa: E402


def _notes_widget(sections: list[tuple[str, str]]) -> Gtk.Widget:
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    if not sections:
        empty = Gtk.Label(label=_("No release notes were found."), xalign=0)
        empty.add_css_class("vert-dim")
        box.append(empty)
    for version, body in sections:
        head = Gtk.Label(label=_("Version {v}").format(v=version), xalign=0, margin_top=6)
        head.add_css_class("heading")
        box.append(head)
        for line in body.splitlines():
            line = line.rstrip()
            if not line:
                continue
            if line.startswith("### "):
                sub = Gtk.Label(label=line[4:], xalign=0, margin_top=4)
                sub.add_css_class("vert-section")
                box.append(sub)
            else:
                text = "•  " + line[2:] if line.startswith("- ") else line
                item = Gtk.Label(label=text, xalign=0, wrap=True)
                box.append(item)
    return Gtk.ScrolledWindow(child=box, min_content_height=160, max_content_height=320,
                              propagate_natural_height=True,
                              hscrollbar_policy=Gtk.PolicyType.NEVER)


class _Base(Gtk.Window):
    def __init__(self, parent: Gtk.Window, title: str):
        super().__init__(transient_for=parent, modal=True, title="Vert", default_width=460,
                         resizable=False)
        self.add_css_class("vert-window")
        header = Gtk.HeaderBar()
        header.set_title_widget(Gtk.Box())
        header.pack_start(theme.wordmark(12))
        self.set_titlebar(header)
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_top=18,
                           margin_bottom=16, margin_start=18, margin_end=18)
        heading = Gtk.Label(label=title, xalign=0)
        heading.add_css_class("vert-title")
        self.box.append(heading)
        self.set_child(self.box)


class WhatsNewWindow(_Base):
    def __init__(self, parent: Gtk.Window, version: str, notes: str):
        super().__init__(parent, _("What's new in Vert {v}").format(v=version))
        panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, margin_top=2)
        panel.add_css_class("vert-glass")
        inner = _notes_widget([(version, notes)] if notes else [])
        inner.set_margin_start(12)
        inner.set_margin_end(12)
        inner.set_margin_bottom(10)
        panel.append(inner)
        self.box.append(panel)
        ok = Gtk.Button(label=_("Got it"), halign=Gtk.Align.END)
        ok.add_css_class("vert-primary")
        ok.connect("clicked", lambda _b: self.close())
        self.box.append(ok)


class UpdateWindow(_Base):
    def __init__(self, parent: Gtk.Window, version: str):
        super().__init__(parent, _("Vert {v} is available").format(v=version))
        self.version = version
        current = Gtk.Label(label=_("You have Vert {v}.").format(v=config.VERSION), xalign=0)
        current.add_css_class("vert-dim")
        self.box.append(current)

        self.panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.panel.add_css_class("vert-glass")
        self.spinner = Gtk.Spinner(spinning=True, margin_top=12, margin_bottom=12)
        self.panel.append(self.spinner)
        self.box.append(self.panel)

        self.status = Gtk.Label(xalign=0, wrap=True, visible=False)
        self.box.append(self.status)
        self.log_view = Gtk.TextView(editable=False, monospace=True,
                                     wrap_mode=Gtk.WrapMode.CHAR)
        self.log_view.add_css_class("vert-log")
        self.expander = Gtk.Expander(label=_("Details"), visible=False, child=Gtk.ScrolledWindow(
            child=self.log_view, min_content_height=100, max_content_height=160))
        self.box.append(self.expander)

        self.buttons = Gtk.Box(spacing=6, halign=Gtk.Align.END)
        self.later = Gtk.Button(label=_("Later"))
        self.later.connect("clicked", lambda _b: self.close())
        self.update_btn = Gtk.Button(label=_("Update now"))
        self.update_btn.add_css_class("vert-primary")
        self.update_btn.connect("clicked", self._update)
        if not updater.can_update():
            self.update_btn.set_sensitive(False)
            self.update_btn.set_tooltip_text(_("Updating needs meson and an installed Vert"))
        self.buttons.append(self.later)
        self.buttons.append(self.update_btn)
        self.box.append(self.buttons)
        threading.Thread(target=self._load_notes, daemon=True).start()

    def _load_notes(self) -> None:
        notes = updater.release_notes(self.version)
        GLib.idle_add(self._show_notes, notes)

    def _show_notes(self, notes) -> bool:
        self.panel.remove(self.spinner)
        inner = _notes_widget(notes)
        inner.set_margin_start(12)
        inner.set_margin_end(12)
        inner.set_margin_bottom(10)
        self.panel.append(inner)
        return False

    def _log(self, line: str) -> None:
        def add():
            buf = self.log_view.get_buffer()
            buf.insert(buf.get_end_iter(), line + "\n")
            self.status.set_label(line)
            return False
        GLib.idle_add(add)

    def _update(self, _btn) -> None:
        self.error_changed = False
        self.update_btn.set_sensitive(False)
        self.later.set_sensitive(False)
        self.status.set_visible(True)
        self.expander.set_visible(True)

        def work():
            try:
                updater.install(self.version, config.PREFIX, self._log)
                GLib.idle_add(self._done, None)
            except updater.UpdateError as exc:
                self.error_changed = exc.changed
                GLib.idle_add(self._done, str(exc))
            except Exception as exc:  # keep the window usable whatever happens
                GLib.idle_add(self._done, str(exc))

        threading.Thread(target=work, daemon=True).start()

    def _done(self, error: Optional[str]) -> bool:
        while child := self.buttons.get_first_child():
            self.buttons.remove(child)
        if error:
            if self.error_changed:
                text = _("The update stopped while installing: {error}. Some files may be "
                         "new and some old. Try Update again, or run ./install.sh from a "
                         "fresh copy of Vert.").format(error=error)
            else:
                text = _("The update did not finish: {error}. Vert was not "
                         "changed.").format(error=error)
            self.status.set_label(text)
            self.status.add_css_class("vert-danger")
            close = Gtk.Button(label=_("Close"))
            close.connect("clicked", lambda _b: self.close())
            self.buttons.append(close)
            return False
        self.status.set_label(_("Vert {v} is installed. Restart Files to update the menu, "
                                "and restart Vert to use the new version.").format(
            v=self.version))
        files = Gtk.Button(label=_("Restart Files"))
        files.connect("clicked", self._restart_files)
        again = Gtk.Button(label=_("Restart Vert"))
        again.add_css_class("vert-primary")
        again.connect("clicked", self._restart_vert)
        self.buttons.append(files)
        self.buttons.append(again)
        return False

    def _restart_files(self, btn) -> None:
        subprocess.Popen(["nautilus", "-q"], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        btn.set_label(_("Restarted"))
        btn.set_sensitive(False)

    def _restart_vert(self, _btn) -> None:
        # Start the new version once this process has gone away.
        import os
        subprocess.Popen(restart_command(config.vert_command(), os.getpid()),
                         start_new_session=True)
        app = self.get_transient_for().get_application()
        app.quit()


def restart_command(argv: list[str], old_pid: int) -> list[str]:
    """Start Vert again once the old process has really exited (its D-Bus name freed)."""
    import shlex
    pid = int(old_pid)
    # Wait while the process exists and is not a zombie (exited, not yet reaped).
    wait = (f"while kill -0 {pid} 2>/dev/null && "
            f"[ \"$(cut -d' ' -f3 /proc/{pid}/stat 2>/dev/null)\" != Z ]; do sleep 0.2; done")
    return ["sh", "-c", f"{wait}; exec {shlex.join(argv)}"]


def notify_if_newer(app, settings) -> None:
    """Background check after a conversion; a notification when an update exists."""
    if not settings.check_updates or not updater.can_update():
        return

    def work():
        version = updater.check()
        if version and updater.should_notify(version):
            updater.mark_notified(version)
            GLib.idle_add(_send, version)

    def _send(version):
        from gi.repository import Gio
        note = Gio.Notification.new("Vert")
        note.set_body(_("Vert {v} is available").format(v=version))
        note.add_button(_("Show"), "app.open-settings")
        app.send_notification("vert-update", note)
        return False

    threading.Thread(target=work, daemon=True).start()
