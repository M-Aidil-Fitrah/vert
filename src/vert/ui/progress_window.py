"""Window that shows conversion progress for a batch of files."""
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gio, GLib, Gtk, Pango  # noqa: E402

from vert.engine.job import Job  # noqa: E402
from vert.engine.runner import JobState, Runner  # noqa: E402
from vert.i18n import _  # noqa: E402
from vert.mime import category_for_path  # noqa: E402
from vert.presets import Settings  # noqa: E402
from vert.ui import progress_text as text  # noqa: E402
from vert.ui import theme  # noqa: E402
from vert.ui.icons import category_icon  # noqa: E402

AUTO_CLOSE_MS = 3000


class _JobRow(Gtk.Box):
    def __init__(self, job: Job, on_cancel=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.add_css_class("vert-job")
        top = Gtk.Box(spacing=8)
        cat = category_for_path(job.inputs[0])
        icon = Gtk.Image.new_from_icon_name(category_icon(cat) if cat else "text-x-generic-symbolic")
        icon.add_css_class("vert-faint")
        name = job.inputs[0].name if len(job.inputs) == 1 else job.final.name
        self.name = Gtk.Label(label=name, xalign=0, hexpand=True,
                              ellipsize=Pango.EllipsizeMode.MIDDLE)
        self.state = Gtk.Label(xalign=1)
        self.state.add_css_class("vert-faint")
        top.append(icon)
        top.append(self.name)
        top.append(self.state)
        self.cancel_btn = Gtk.Button(icon_name="window-close-symbolic",
                                     tooltip_text=_("Cancel this file"),
                                     valign=Gtk.Align.CENTER)
        self.cancel_btn.add_css_class("flat")
        self.cancel_btn.add_css_class("vert-row-cancel")
        if on_cancel:
            self.cancel_btn.connect("clicked", lambda _b: on_cancel())
        top.append(self.cancel_btn)
        self.append(top)
        self.sizes = Gtk.Label(xalign=0, visible=False, margin_start=21, margin_top=2)
        self.sizes.add_css_class("vert-faint")
        self.append(self.sizes)

        self.bar = Gtk.ProgressBar(margin_top=7, visible=False)
        self.append(self.bar)

        self.error = Gtk.Label(xalign=0, wrap=True, visible=False, margin_top=4,
                               margin_start=21)
        self.error.add_css_class("vert-dim")
        self.append(self.error)
        self.log_view = Gtk.TextView(editable=False, monospace=True, wrap_mode=Gtk.WrapMode.CHAR)
        self.log_view.add_css_class("vert-log")
        scroller = Gtk.ScrolledWindow(min_content_height=90, max_content_height=160,
                                      propagate_natural_height=True, child=self.log_view)
        self.expander = Gtk.Expander(label=_("Show log"), child=scroller, visible=False,
                                     margin_start=21)
        self.append(self.expander)
        self.update(JobState())

    def update(self, st: JobState) -> None:
        self.state.set_label(text.state_label(st))
        for cls in ("vert-done", "vert-danger"):
            self.state.remove_css_class(cls)
        if st.status == "done":
            self.state.add_css_class("vert-done")
        elif st.status == "failed":
            self.state.add_css_class("vert-danger")
        running = st.status == "running"
        self.cancel_btn.set_visible(st.status in ("waiting", "running"))
        change = text.size_change(st.input_bytes, st.output_bytes) if st.status == "done" else None
        self.sizes.set_visible(bool(change))
        self.sizes.set_label(change or "")
        self.bar.set_visible(running)
        if running:
            if st.progress is None:
                self.bar.pulse()
            else:
                self.bar.set_fraction(st.progress)
        self.error.set_visible(bool(st.error))
        self.error.set_label(st.error or "")
        self.expander.set_visible(st.status == "failed" and bool(st.log))
        if st.log:
            self.log_view.get_buffer().set_text(st.log)


class ProgressWindow(Gtk.ApplicationWindow):
    def __init__(self, app: Gtk.Application, jobs: list[Job], settings: Settings):
        super().__init__(application=app, title="Vert", default_width=380, resizable=False)
        self.add_css_class("vert-window")
        self.jobs = jobs
        self.settings = settings
        self.notified = False
        self.closing = False

        header = Gtk.HeaderBar(show_title_buttons=True)
        header.set_title_widget(Gtk.Box())
        header.pack_start(theme.wordmark(12))
        self.set_titlebar(header)

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10,
                       margin_top=14, margin_bottom=12, margin_start=14, margin_end=14)
        head = Gtk.Box(spacing=8)
        preset = jobs[0].preset
        title = Gtk.Label(label=_("Converting to {format}").format(format=preset.short),
                          xalign=0, hexpand=True)
        title.add_css_class("heading")
        self.summary = Gtk.Label(xalign=1)
        self.summary.add_css_class("vert-faint")
        head.append(title)
        head.append(self.summary)
        body.append(head)

        listing = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        listing.add_css_class("vert-glass")
        self.rows = [_JobRow(j, (lambda i=i: self.runner.cancel_job(i)))
                     for i, j in enumerate(jobs)]
        for i, row in enumerate(self.rows):
            if i:
                row.add_css_class("vert-row-sep")
            listing.append(row)
        body.append(Gtk.ScrolledWindow(child=listing, propagate_natural_height=True,
                                       max_content_height=380,
                                       hscrollbar_policy=Gtk.PolicyType.NEVER))

        foot = Gtk.Box(spacing=6, halign=Gtk.Align.END)
        self.cancel_btn = Gtk.Button(label=_("Cancel"))
        self.cancel_btn.connect("clicked", self._on_cancel)
        self.open_btn = Gtk.Button(label=_("Open folder"), sensitive=False)
        self.open_btn.add_css_class("vert-primary")
        self.open_btn.connect("clicked", self._on_open)
        foot.append(self.cancel_btn)
        foot.append(self.open_btn)
        body.append(foot)
        self.set_child(body)

        self.runner = Runner(jobs, settings.max_jobs, self._from_thread)
        self.connect("close-request", self._on_close)
        self._refresh()
        self.runner.start()
        GLib.timeout_add(120, self._pulse)

    # -- runner -> UI -------------------------------------------------------
    def _from_thread(self, index: int, _state: JobState) -> None:
        GLib.idle_add(self._apply, index)

    def _apply(self, index: int) -> bool:
        self.rows[index].update(self.runner.states[index])
        self._refresh()
        return False

    def _pulse(self) -> bool:
        for row, st in zip(self.rows, self.runner.states):
            if st.status == "running" and st.progress is None:
                row.bar.pulse()
        return not text.finished(self.runner.states)

    def _refresh(self) -> None:
        states = self.runner.states
        self.summary.set_label(text.summary(states))
        self.open_btn.set_sensitive(any(s.status == "done" for s in states))
        if text.finished(states) and not self.notified:
            self.notified = True
            self.cancel_btn.set_label(_("Close"))
            self._notify(states)
            from vert.ui.update_window import notify_if_newer
            notify_if_newer(self.get_application(), self.settings)
            if text.all_done(states):
                GLib.timeout_add(AUTO_CLOSE_MS, self._auto_close)

    def _notify(self, states) -> None:
        app = self.get_application()
        if not self.settings.notify_on_finish or app is None or self.closing:
            return
        note = Gio.Notification.new("Vert")
        note.set_body(text.notification_body(states))
        from vert.ui.app_actions import add_buttons
        add_buttons(note, *text.notification_targets(states))
        app.send_notification("vert-done", note)

    def _auto_close(self) -> bool:
        self.close()
        return False

    # -- actions ------------------------------------------------------------
    def _on_cancel(self, _btn) -> None:
        if text.finished(self.runner.states):
            self.close()
        else:
            self.runner.cancel()

    def _on_open(self, _btn) -> None:
        first = next((s.outputs[0] for s in self.runner.states if s.outputs), None)
        if first is None:
            return
        launcher = Gtk.FileLauncher.new(Gio.File.new_for_path(str(first)))
        launcher.open_containing_folder(self, None, None)

    def _on_close(self, _win) -> bool:
        self.closing = True
        if not text.finished(self.runner.states):
            # Wait for workers so their temporary files are removed before exit.
            self.runner.shutdown()
        return False
