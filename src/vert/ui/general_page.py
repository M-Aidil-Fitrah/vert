"""General settings: parallel jobs, notifications, installed converters."""
from typing import Callable, Optional

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from vert import config, deps  # noqa: E402
from vert.i18n import _  # noqa: E402
from vert.presets import Settings  # noqa: E402
from vert.ui.install_buttons import InstallButtons  # noqa: E402
from vert.ui.preset_editor import _row, _section  # noqa: E402

TOOL_LABELS = {
    "ffmpeg": "ffmpeg", "ffprobe": "ffprobe", "magick": "ImageMagick",
    "soffice": "LibreOffice", "pdftoppm": "poppler (pdftoppm)",
    "pdftotext": "poppler (pdftotext)", "pdfunite": "poppler (pdfunite)",
    "gs": "Ghostscript", "pandoc": "pandoc",
}


class GeneralPage(Gtk.ScrolledWindow):
    def __init__(self, settings: Settings, on_change: Callable[[Settings], None],
                 on_status: Optional[Callable] = None,
                 on_install_started: Optional[Callable[[], None]] = None):
        super().__init__(hscrollbar_policy=Gtk.PolicyType.NEVER, hexpand=True)
        self.settings = settings
        self.on_change = on_change
        self.on_status = on_status
        self.on_install_started = on_install_started or (lambda: None)
        self.on_export = None
        self.on_import = None
        self.on_check_updates = None
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, margin_top=20,
                           margin_bottom=20, margin_start=24, margin_end=24)
        self.set_child(self.box)
        self.rebuild(deps.cached())

    def rebuild(self, status: deps.DepStatus) -> None:
        while child := self.box.get_first_child():
            self.box.remove(child)
        title = Gtk.Label(label=_("General"), xalign=0, margin_bottom=16)
        title.add_css_class("vert-title")
        self.box.append(title)

        jobs = Gtk.DropDown.new_from_strings([_("Automatic")] + [str(n) for n in range(1, 9)])
        jobs.set_selected(min(self.settings.max_jobs, 8))
        jobs.connect("notify::selected", self._jobs_changed)
        notify = Gtk.Switch(active=self.settings.notify_on_finish)
        notify.connect("notify::active", self._notify_changed)
        progress = Gtk.Switch(active=self.settings.show_progress)
        progress.connect("notify::active", self._progress_changed)
        for w in _section(_("Converting"), [
                _row(_("Files at the same time"), jobs,
                     _("Automatic uses one per processor core.")),
                _row(_("Show progress window"), progress,
                     _("When off, Vert works in the background and only notifies.")),
                _row(_("Notify when finished"), notify)]):
            self.box.append(w)

        auto = Gtk.Switch(active=self.settings.check_updates)
        auto.connect("notify::active", self._auto_update_changed)
        check = Gtk.Button(label=_("Check now"))
        check.connect("clicked", lambda _b: self.on_check_updates and self.on_check_updates())
        for w in _section(_("Updates"), [
                _row(_("Vert {v}").format(v=config.VERSION), check,
                     _("Updates come from the Vert releases on GitHub.")),
                _row(_("Check for updates automatically"), auto,
                     _("At most once a day."))]):
            self.box.append(w)

        share = Gtk.Box(spacing=6)
        export = Gtk.Button(label=_("Export…"))
        export.connect("clicked", lambda _b: self.on_export and self.on_export())
        imp = Gtk.Button(label=_("Import…"))
        imp.connect("clicked", lambda _b: self.on_import and self.on_import())
        share.append(export)
        share.append(imp)
        for w in _section(_("Presets"), [
                _row(_("Share presets"), share,
                     _("Save your presets to a file, or add presets from a friend's file."))]):
            self.box.append(w)

        rows = []
        for binary, label in TOOL_LABELS.items():
            ok = status.binaries.get(binary, False)
            if ok:
                mark = Gtk.Label(label="✓")
                mark.add_css_class("vert-done")
                rows.append(_row(label, mark))
                continue
            packages = deps.packages_for([binary])
            rows.append(_row(label, InstallButtons(packages, self.on_install_started),
                             _("Not installed ({pkgs})").format(pkgs=" ".join(packages))))
        h264 = status.h264_encoder
        if h264:
            mark = Gtk.Label(label="✓")
            mark.add_css_class("vert-done")
            rows.append(_row(_("H.264 video encoder"), mark, h264))
        elif status.binaries.get("ffmpeg"):
            rows.append(_row(_("H.264 video encoder"),
                             InstallButtons([], self.on_install_started, deps.RPMFUSION_COMMAND),
                             _("MP4 needs ffmpeg from RPM Fusion (adds the RPM Fusion "
                               "repository).")))
        for w in _section(_("Converters"), rows):
            self.box.append(w)
        again = Gtk.Button(label=_("Check again"), halign=Gtk.Align.START)
        again.connect("clicked", lambda _b: self.recheck())
        self.box.append(again)

    def recheck(self) -> None:
        status = deps.cached(max_age_s=0)
        self.rebuild(status)
        if self.on_status:
            self.on_status(status)

    def _jobs_changed(self, dd, _pspec) -> None:
        self.settings.max_jobs = dd.get_selected()
        self.on_change(self.settings)

    def _auto_update_changed(self, sw, _pspec) -> None:
        self.settings.check_updates = sw.get_active()
        self.on_change(self.settings)

    def _progress_changed(self, sw, _pspec) -> None:
        self.settings.show_progress = sw.get_active()
        self.on_change(self.settings)

    def _notify_changed(self, sw, _pspec) -> None:
        self.settings.notify_on_finish = sw.get_active()
        self.on_change(self.settings)
