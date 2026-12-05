"""Recent conversions with Open and Undo."""
from datetime import datetime
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gio, Gtk, Pango  # noqa: E402

from vert import history  # noqa: E402
from vert.i18n import _  # noqa: E402
from vert.ui.preset_editor import _section  # noqa: E402


def when(stamp: str, now: datetime) -> str:
    then = datetime.fromisoformat(stamp)
    if then.date() == now.date():
        return then.strftime("%H:%M")
    return then.strftime("%d %b %H:%M")


class HistoryPage(Gtk.ScrolledWindow):
    def __init__(self):
        super().__init__(hscrollbar_policy=Gtk.PolicyType.NEVER, hexpand=True, vexpand=True)
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, margin_top=20,
                           margin_bottom=20, margin_start=24, margin_end=24)
        self.set_child(self.box)
        self.refresh()

    def refresh(self) -> None:
        while child := self.box.get_first_child():
            self.box.remove(child)
        head = Gtk.Box(spacing=12, margin_bottom=16)
        title = Gtk.Label(label=_("History"), xalign=0, hexpand=True)
        title.add_css_class("vert-title")
        head.append(title)
        entries = history.load()
        if entries:
            clear = Gtk.Button(label=_("Clear history"), valign=Gtk.Align.CENTER)
            clear.connect("clicked", lambda _b: (history.clear(), self.refresh()))
            head.append(clear)
        self.box.append(head)
        if not entries:
            empty = Gtk.Label(label=_("Converted files appear here. Right-click a file in "
                                      "Files and choose Convert with Vert."), xalign=0,
                              wrap=True)
            empty.add_css_class("vert-dim")
            self.box.append(empty)
            return
        now = datetime.now()
        for w in _section(_("Last {n} conversions").format(n=len(entries)),
                          [self._row(e, now) for e in entries]):
            self.box.append(w)

    def _row(self, e: history.Entry, now: datetime) -> Gtk.Widget:
        row = Gtk.Box(spacing=12)
        row.add_css_class("vert-row")
        text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True,
                       valign=Gtk.Align.CENTER)
        source = Path(e.inputs[0]).name if e.inputs else ""
        if len(e.inputs) > 1:
            source += " " + _("and {n} more").format(n=len(e.inputs) - 1)
        name = Gtk.Label(label=_("{preset}: {source}").format(preset=e.preset_name,
                                                               source=source), xalign=0,
                         ellipsize=Pango.EllipsizeMode.MIDDLE)
        text.append(name)
        detail = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.MIDDLE)
        detail.add_css_class("vert-faint")
        result = Path(e.outputs[0]).name if e.outputs else ""
        status = _("undone, ") if e.undone else ""
        detail.set_label(_("{status}{time}, saved as {result}").format(
            status=status, time=when(e.time, now), result=result))
        from vert.ui.progress_text import size_change
        change = size_change(*e.sizes) if len(e.sizes) == 2 else None
        if change:
            detail.set_label(detail.get_label() + "\n" + change)
        text.append(detail)
        row.append(text)
        existing = [p for p in map(Path, e.outputs) if p.exists()]
        if existing and not e.undone:
            open_btn = Gtk.Button(label=_("Open"), valign=Gtk.Align.CENTER)
            open_btn.connect("clicked", lambda _b: Gtk.FileLauncher.new(
                Gio.File.new_for_path(str(existing[0]))).open_containing_folder(
                    self.get_root(), None, None))
            undo = Gtk.Button(label=_("Undo"), valign=Gtk.Align.CENTER,
                              tooltip_text=_("Move the result to Trash"))
            undo.connect("clicked", lambda _b: self._undo(e.id))
            row.append(open_btn)
            row.append(undo)
        return row

    def _undo(self, entry_id: str) -> None:
        try:
            result = history.undo(entry_id)
            parts = [_("Moved {n} file(s) to Trash").format(n=len(result.moved))]
            if result.changed:
                parts.append(_("kept {n} changed since").format(n=len(result.changed)))
            if result.failed:
                parts.append(_("could not move {n}").format(n=len(result.failed)))
            message = ", ".join(parts)
        except OSError as exc:
            message = _("Could not undo: {error}").format(error=exc)
        show = getattr(self.get_root(), "toast", None)
        if callable(show):
            show(message)
        self.refresh()
