"""The Settings app window."""
from typing import Optional

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from pathlib import Path  # noqa: E402

from gi.repository import Adw, Gdk, GLib, Gtk  # noqa: E402

from vert import config, deps, presets, updater  # noqa: E402
from vert import preset_ops as ops  # noqa: E402
from vert.i18n import _  # noqa: E402
from vert.presets import Preset, Settings  # noqa: E402
from vert.ui import theme  # noqa: E402
from vert.ui.general_page import GeneralPage  # noqa: E402
from vert.ui.history_page import HistoryPage  # noqa: E402
from vert.ui.preset_editor import CROSSFADE_MS, PresetEditor  # noqa: E402
from vert.ui.sidebar import PresetSidebar  # noqa: E402


CONTENT_MAX = 720


class SettingsWindow(Gtk.ApplicationWindow):
    def __init__(self, app: Gtk.Application):
        super().__init__(application=app, title="Vert", default_width=880, default_height=580)
        self.add_css_class("vert-window")
        self.cfg, warning = presets.load()
        pending = presets.pop_restore_warning()
        warning = warning or pending
        self.status = deps.cached()

        header = Gtk.HeaderBar()
        header.set_title_widget(Gtk.Box())
        header.pack_start(theme.wordmark(12))
        self.general_btn = Gtk.ToggleButton()
        inner = Gtk.Box(spacing=6)
        inner.append(Gtk.Image.new_from_icon_name("emblem-system-symbolic"))
        inner.append(Gtk.Label(label=_("General")))
        self.general_btn.set_child(inner)
        self.general_btn.add_css_class("flat")
        self.general_btn.connect("toggled", self._toggle_general)
        header.pack_end(self.general_btn)
        self.history_btn = Gtk.ToggleButton()
        hist = Gtk.Box(spacing=6)
        hist.append(Gtk.Image.new_from_icon_name("document-open-recent-symbolic"))
        hist.append(Gtk.Label(label=_("History")))
        self.history_btn.set_child(hist)
        self.history_btn.add_css_class("flat")
        self.history_btn.connect("toggled", self._toggle_history)
        header.pack_end(self.history_btn)
        self.set_titlebar(header)

        self.sidebar = PresetSidebar(self._select, self._menu_action, self._add)
        self.editor = PresetEditor(self._changed, self._install_started)
        self.general = GeneralPage(self.cfg.settings, self._settings_changed,
                                   self._refresh_status, self._install_started)
        self.main = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE,
                              transition_duration=CROSSFADE_MS, hexpand=True,
                              vexpand=True)
        # Keep content at a readable width when the window is maximized.
        self.main.add_named(Adw.Clamp(child=self.editor, maximum_size=CONTENT_MAX,
                                      tightening_threshold=CONTENT_MAX), "editor")
        self.main.add_named(Adw.Clamp(child=self.general, maximum_size=CONTENT_MAX,
                                      tightening_threshold=CONTENT_MAX), "general")
        self.history = HistoryPage()
        self.main.add_named(Adw.Clamp(child=self.history, maximum_size=CONTENT_MAX,
                                      tightening_threshold=CONTENT_MAX), "history")
        self.general.on_export = self._export
        self.general.on_import = self._import
        self.general.on_check_updates = lambda: self.check_updates(force=True, quiet=False)

        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True)
        self.banner = Adw.Banner(title=warning or "", revealed=bool(warning))
        right.append(self.banner)
        self.update_banner = Adw.Banner(revealed=False, button_label=_("See what's new"))
        self.update_banner.connect("button-clicked", lambda _b: self.show_update())
        right.append(self.update_banner)
        self.update_version = None
        right.append(self.main)

        body = Gtk.Box()
        body.append(self.sidebar)
        body.append(right)
        self.toasts = Adw.ToastOverlay(child=body)
        self.set_child(self.toasts)

        # Open on the General page; presets are one click away in the sidebar.
        self.sidebar.show(self.cfg, None)
        self.general_btn.set_active(True)
        # Files dropped on the window open the format ring at the drop point.
        drop = Gtk.DropTarget.new(Gdk.FileList, Gdk.DragAction.COPY)
        drop.connect("drop", self._on_drop)
        self.add_controller(drop)
        if not self.cfg.settings.welcome_done:
            GLib.idle_add(self._show_welcome)
        elif updater.pending_whats_new() == config.VERSION:
            GLib.idle_add(self._show_whats_new)
        if self.cfg.settings.check_updates:
            self.check_updates(force=False, quiet=True)
        # After installing in a terminal, coming back to Vert refreshes the status.
        self.install_pending = False
        self.connect("notify::is-active", self._on_active)

    def _on_active(self, *_args) -> None:
        if self.is_active() and self.install_pending:
            self.install_pending = False
            self.general.recheck()

    def _install_started(self) -> None:
        self.install_pending = True

    def toast(self, text: str) -> None:
        self.toasts.add_toast(Adw.Toast(title=text, timeout=3))

    def _refresh_status(self, status=None) -> None:
        self.status = status or deps.cached(max_age_s=0)
        current = self.sidebar.selected
        if current and not self.general_btn.get_active():
            preset = next((p for p in self.cfg.presets if p.id == current), None)
            if preset:
                self._select(preset)

    # -- persistence --------------------------------------------------------
    def _save(self) -> bool:
        try:
            presets.save(self.cfg)
        except OSError as exc:
            self.banner.set_title(_("Could not save presets: {error}").format(error=exc))
            self.banner.set_revealed(True)
            return False
        return True

    # -- callbacks ----------------------------------------------------------
    def _select(self, preset: Preset) -> None:
        # Mark the selection first so leaving General/History does not pick another preset.
        current = next((p for p in self.cfg.presets if p.id == preset.id), preset)
        self.sidebar.selected = current.id
        self.general_btn.set_active(False)
        self.history_btn.set_active(False)
        self.main.set_visible_child_name("editor")
        self.sidebar.show(self.cfg, current.id)
        self.editor.show(current, deps.preset_available(current, self.status)[1],
                         self._fix_for(current))

    def _fix_for(self, preset: Preset):
        if deps.needs_rpmfusion(preset, self.status):
            return [], deps.RPMFUSION_COMMAND
        packages = deps.missing_packages(preset, self.status)
        return (packages, None) if packages else None

    def _changed(self, preset: Preset) -> bool:
        before = next(p for p in self.cfg.presets if p.id == preset.id)
        ops.replace(self.cfg, preset)
        if not self._save():
            return False
        if (before.name, before.enabled, before.inputs) != (preset.name, preset.enabled,
                                                             preset.inputs):
            self.sidebar.show(self.cfg, preset.id)
        return True

    def _settings_changed(self, _settings: Settings) -> None:
        self._save()

    def _menu_action(self, name: str, pid: str) -> None:
        target: Optional[str] = pid
        if name == "duplicate":
            target = ops.duplicate(self.cfg, pid).id
        elif name == "delete":
            index = next(i for i, p in enumerate(self.cfg.presets) if p.id == pid)
            ops.delete(self.cfg, pid)
            remaining = self.cfg.presets
            target = remaining[min(index, len(remaining) - 1)].id if remaining else None
        elif name == "reset":
            ops.reset(self.cfg, pid)
        elif name in ("up", "down"):
            ops.move(self.cfg, pid, -1 if name == "up" else 1)
        self._save()
        if target:
            self._select(next(p for p in self.cfg.presets if p.id == target))
        else:
            self.sidebar.show(self.cfg, None)

    def _add(self, group: str) -> None:
        new = ops.new_preset(self.cfg, group)
        self._save()
        self._select(new)

    # -- updates --------------------------------------------------------------
    def check_updates(self, force: bool, quiet: bool) -> None:
        import threading

        def work():
            try:
                version = updater.check(force=force, raise_errors=not quiet)
            except updater.CheckError as exc:
                GLib.idle_add(self.toast, _("Could not check for updates: {error}").format(
                    error=exc))
                return
            GLib.idle_add(self._update_found, version, quiet)

        threading.Thread(target=work, daemon=True).start()

    def _update_found(self, version, quiet) -> bool:
        self.update_version = version
        if version:
            self.update_banner.set_title(_("Vert {v} is available").format(v=version))
            self.update_banner.set_revealed(True)
            if not quiet:
                self.show_update()
        elif not quiet:
            self.toast(_("Vert {v} is up to date").format(v=config.VERSION))
        return False

    def show_update(self) -> None:
        if self.update_version:
            from vert.ui.update_window import UpdateWindow
            UpdateWindow(self, self.update_version).present()

    def _show_whats_new(self) -> bool:
        from vert.ui.update_window import WhatsNewWindow
        updater.clear_whats_new()
        WhatsNewWindow(self, config.VERSION, updater.local_notes(config.VERSION)).present()
        return False

    def _show_welcome(self) -> bool:
        from vert.ui.welcome import WelcomeWindow
        missing = sum(1 for ok in self.status.binaries.values() if not ok)

        def done():
            self.cfg.settings.welcome_done = True
            self._save()

        WelcomeWindow(self, missing, done, lambda: self.general_btn.set_active(True)).present()
        return False

    def _on_drop(self, _target, value, _x, _y) -> bool:
        import subprocess
        from vert.main import pick_command
        paths = [Path(f.get_path()) for f in value.get_files() if f.get_path()]
        if not paths:
            return False
        subprocess.Popen(pick_command(paths), start_new_session=True)
        return True

    def _toggle_history(self, btn) -> None:
        if btn.get_active():
            self.general_btn.set_active(False)
            self.history.refresh()
            self.main.set_visible_child_name("history")
        elif not self.general_btn.get_active():
            self._toggle_general(self.general_btn)

    def _export(self) -> None:
        dialog = Gtk.FileDialog(title=_("Export presets"), initial_name="vert-presets.json")

        def done(dlg, result):
            try:
                gfile = dlg.save_finish(result)
            except GLib.Error:
                return
            try:
                path = gfile.get_path()
                if not path:
                    raise OSError(_("choose a folder on this computer"))
                Path(path).write_text(ops.export_presets(self.cfg), encoding="utf-8")
            except OSError as exc:
                self.toast(_("Could not export: {error}").format(error=exc))
                return
            self.toast(_("Presets exported"))

        dialog.save(self, None, done)

    def _import(self) -> None:
        dialog = Gtk.FileDialog(title=_("Import presets"))

        def done(dlg, result):
            try:
                gfile = dlg.open_finish(result)
                path = gfile.get_path()
                if not path:
                    raise OSError(_("choose a file on this computer"))
                added = ops.import_presets(self.cfg, Path(path).read_text("utf-8"))
            except GLib.Error:
                return
            except (OSError, ValueError) as exc:
                self.toast(_("Could not import: {error}").format(error=exc))
                return
            self._save()
            self.sidebar.show(self.cfg, None)
            self.toast(_("Added {n} preset(s)").format(n=len(added)))

        dialog.open(self, None, done)

    def _toggle_general(self, btn) -> None:
        if btn.get_active():
            self.history_btn.set_active(False)
        elif self.history_btn.get_active():
            return  # switching to History, which shows itself
        if not btn.get_active() and self.sidebar.selected is None and self.cfg.presets:
            self._select(self.cfg.presets[0])
            return
        self.main.set_visible_child_name("general" if btn.get_active() else "editor")
