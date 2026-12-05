"""Ask GNOME Software (PackageKit session interface) to install packages.

GNOME Software shows its own confirmation and asks for the password; Vert
never sees it.
"""
from typing import Callable, Optional

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

SERVICE = "org.freedesktop.PackageKit"
PATH = "/org/freedesktop/PackageKit"
IFACE = "org.freedesktop.PackageKit.Modify"
NO_TIMEOUT = 2**31 - 1


def _bus_names() -> set[str]:
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        names = set()
        for method in ("ListNames", "ListActivatableNames"):
            reply = bus.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus",
                                  "org.freedesktop.DBus", method, None,
                                  GLib.VariantType.new("(as)"), Gio.DBusCallFlags.NONE, 2000,
                                  None)
            names.update(reply.unpack()[0])
        return names
    except GLib.Error:
        return set()


def available() -> bool:
    return SERVICE in _bus_names()


def install_arguments(packages: list[str]) -> GLib.Variant:
    return GLib.Variant("(uass)", (0, list(packages), "hide-finished"))


def describe_error(message: str) -> tuple[bool, str]:
    """(cancelled, readable text) from a D-Bus error message."""
    name = ""
    if message.startswith("GDBus.Error:"):
        name, _sep, message = message[len("GDBus.Error:"):].partition(": ")
    cancelled = "cancel" in name.lower() or "cancel" in message.lower()
    return cancelled, message.strip()


def install(packages: list[str], on_done: Callable[[bool, Optional[str]], None]) -> None:
    """Start an install; on_done(ok, error_message) runs on the main loop."""
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    except GLib.Error as exc:
        on_done(False, exc.message)
        return

    def finished(conn, result):
        try:
            conn.call_finish(result)
        except GLib.Error as exc:
            on_done(False, exc.message)
            return
        on_done(True, None)

    bus.call(SERVICE, PATH, IFACE, "InstallPackageNames", install_arguments(packages), None,
             Gio.DBusCallFlags.ALLOW_INTERACTIVE_AUTHORIZATION, NO_TIMEOUT, None, finished)
