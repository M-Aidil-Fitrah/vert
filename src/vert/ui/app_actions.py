"""Actions reachable from notification buttons (app.open-folder, app.undo, …).

GNOME delivers a button press to the app over D-Bus, starting Vert in service
mode if it is not running, so these must not need a window.
"""
from typing import Callable

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

from vert import history  # noqa: E402
from vert.i18n import _, ngettext  # noqa: E402


def undo_entries(entry_ids: list[str]) -> tuple[int, int]:
    """(moved, could not move) over several history entries."""
    moved = failed = 0
    for entry_id in entry_ids:
        try:
            result = history.undo(entry_id)
        except OSError:
            failed += 1
            continue
        moved += len(result.moved)
        failed += len(result.failed)
    return moved, failed


def undo_message(moved: int, failed: int) -> str:
    text = ngettext("Moved {n} file to Trash", "Moved {n} files to Trash", moved).format(n=moved)
    if failed:
        text += ", " + _("could not move {n}").format(n=failed)
    return text


def install(app: Gio.Application, open_settings: Callable[[], None]) -> None:
    def open_folder(_action, param):
        # Keep a service-started Vert alive until Files has been asked to open.
        app.hold()
        try:
            Gio.AppInfo.launch_default_for_uri(
                Gio.File.new_for_path(param.get_string()).get_uri(), None)
        finally:
            GLib.timeout_add(500, lambda: (app.release(), False)[1])

    def undo(_action, param):
        app.hold()
        note = Gio.Notification.new("Vert")
        note.set_body(undo_message(*undo_entries(list(param.unpack()))))
        app.send_notification("vert-undo", note)
        GLib.timeout_add(500, lambda: (app.release(), False)[1])

    for name, vtype, handler in (("open-folder", "s", open_folder), ("undo", "as", undo),
                                 ("open-settings", None, lambda *_a: open_settings())):
        action = Gio.SimpleAction.new(name, GLib.VariantType.new(vtype) if vtype else None)
        action.connect("activate", handler)
        app.add_action(action)


def add_buttons(note: Gio.Notification, folder, entry_ids: list[str]) -> None:
    if folder:
        note.add_button_with_target(_("Open folder"), "app.open-folder",
                                    GLib.Variant("s", folder))
    if entry_ids:
        note.add_button_with_target(_("Undo"), "app.undo", GLib.Variant("as", entry_ids))
