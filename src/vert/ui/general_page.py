"""General settings: parallel jobs, notifications, installed converters."""
from typing import Callable, Optional

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from vert import deps  # noqa: E402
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
        for w in _section(_("Converting"), [
                _row(_("Files at the same time"), jobs,
                     _("Automatic uses one per processor core.")),
                _row(_("Notify when finished"), notify)]):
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

    def _notify_changed(self, sw, _pspec) -> None:
        self.settings.notify_on_finish = sw.get_active()
        self.on_change(self.settings)
