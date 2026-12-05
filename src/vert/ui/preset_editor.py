"""Right-hand pane: edit one preset."""
from datetime import date
from pathlib import Path
from typing import Callable, Optional

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gio, Gtk  # noqa: E402

from vert import preset_ops as ops  # noqa: E402
from vert.i18n import _  # noqa: E402
from vert.mime import CATEGORIES  # noqa: E402
from vert.naming import render_name  # noqa: E402
from vert.presets import Preset, PresetError  # noqa: E402

CROSSFADE_MS = 150
BITRATES = ["128k", "192k", "256k", "320k"]
ROTATIONS = ["0", "90", "180", "270"]
CATEGORY_LABELS = {
    "audio": lambda: _("Audio"), "video": lambda: _("Video"), "image": lambda: _("Images"),
    "office": lambda: _("Office"), "pdf": lambda: "PDF",
    "markdown": lambda: "Markdown", "text": lambda: _("Text"), "csv": lambda: "CSV",
    "archive": lambda: _("Archives"), "folder": lambda: _("Folders"),
    "other": lambda: _("Other files"),
}
KIND_WORDS = {
    "audio": lambda: _("audio"), "video": lambda: _("video"), "image": lambda: _("image"),
    "office": lambda: _("office"), "pdf": lambda: "PDF",
    "markdown": lambda: "Markdown", "text": lambda: _("text"), "csv": lambda: "CSV",
    "archive": lambda: _("archive"), "folder": lambda: _("folder"),
    "other": lambda: _("other"), "any": lambda: _("any"),
}
SAMPLE = {"audio": "meeting.m4a", "video": "holiday.mp4", "image": "photo.png",
          "office": "letter.docx", "pdf": "book.pdf", "markdown": "notes.md",
          "text": "notes.txt", "csv": "data.csv", "archive": "backup.zip",
          "folder": "Photos", "other": "file.bin", "any": "Photos"}


def _join(words: list[str]) -> str:
    if len(words) == 1:
        return words[0]
    return _("{first} and {last}").format(first=", ".join(words[:-1]), last=words[-1])


def describe(p: Preset) -> str:
    kinds = _join([KIND_WORDS[c]() for c in p.inputs])
    if p.output == "same":
        return _("Works on {kinds} files and keeps their format.").format(kinds=kinds)
    return _("Converts {kinds} files to {fmt}.").format(kinds=kinds, fmt=p.output.upper())


def _row(label: str, widget: Optional[Gtk.Widget] = None, hint: str = "") -> Gtk.Box:
    row = Gtk.Box(spacing=12)
    row.add_css_class("vert-row")
    text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True,
                   valign=Gtk.Align.CENTER)
    text.append(Gtk.Label(label=label, xalign=0))
    if hint:
        small = Gtk.Label(label=hint, xalign=0, wrap=True)
        small.add_css_class("vert-faint")
        text.append(small)
    row.append(text)
    if widget is not None:
        widget.set_valign(Gtk.Align.CENTER)
        row.append(widget)
    return row


def _section(title: str, rows: list[Gtk.Widget]) -> list[Gtk.Widget]:
    if not rows:
        return []
    head = Gtk.Label(label=title, xalign=0)
    head.add_css_class("vert-section")
    panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, margin_bottom=14)
    panel.add_css_class("vert-glass")
    for r in rows:
        panel.append(r)
    return [head, panel]


class PresetEditor(Gtk.Stack):
    def __init__(self, on_change: Callable[[Preset], bool],
                 on_install_started: Optional[Callable[[], None]] = None):
        super().__init__(transition_type=Gtk.StackTransitionType.CROSSFADE,
                         transition_duration=CROSSFADE_MS, hexpand=True, vexpand=True)
        self.on_change = on_change
        self.on_install_started = on_install_started or (lambda: None)
        self.preset: Optional[Preset] = None
        self.page = 0
        self.error_label: Optional[Gtk.Label] = None

    # -- public -------------------------------------------------------------
    def show(self, preset: Preset, dep_reason: Optional[str],
             fix: Optional[tuple[list[str], Optional[str]]] = None) -> None:
        """fix = (packages, command) offered under the warning, if any."""
        self.fix = fix
        self.preset = preset
        self.page ^= 1
        name = f"p{self.page}"
        old = self.get_child_by_name(name)
        if old:
            self.remove(old)
        self.add_named(self._build(preset, dep_reason), name)
        self.set_visible_child_name(name)

    # -- change plumbing ----------------------------------------------------
    def _set(self, field: str, value) -> bool:
        try:
            updated = ops.apply_field(self.preset, field, value)
        except PresetError as exc:
            self._error(str(exc))
            return False
        self._error(None)
        self.preset = updated
        return self.on_change(updated)

    def _error(self, message: Optional[str]) -> None:
        if self.error_label:
            self.error_label.set_visible(bool(message))
            self.error_label.set_label(message or "")

    # -- widgets ------------------------------------------------------------
    def _build(self, p: Preset, dep_reason: Optional[str]) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, margin_top=20, margin_bottom=20,
                      margin_start=24, margin_end=24)

        head = Gtk.Box(spacing=12, margin_bottom=16)
        titles = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True)
        title = Gtk.EditableLabel(text=p.name)
        title.add_css_class("vert-title")
        title.connect("notify::editing",
                      lambda w, _p: None if w.get_editing() else self._set("name", w.get_text()))
        titles.append(title)
        sub = Gtk.Label(label=describe(p), xalign=0, wrap=True)
        sub.add_css_class("vert-subtitle")
        titles.append(sub)
        head.append(titles)
        star = Gtk.ToggleButton(active=p.favorite, valign=Gtk.Align.START,
                                icon_name="starred-symbolic" if p.favorite
                                else "non-starred-symbolic",
                                tooltip_text=_("Favorite: always first in the ring"))
        star.add_css_class("flat")
        star.add_css_class("vert-star")

        def starred(w):
            if self._set("favorite", w.get_active()):
                w.set_icon_name("starred-symbolic" if w.get_active() else "non-starred-symbolic")

        star.connect("toggled", starred)
        head.append(star)
        switch = Gtk.Switch(active=p.enabled, valign=Gtk.Align.START,
                            tooltip_text=_("Show in the format ring"))
        switch.connect("notify::active", lambda w, _p: self._set("enabled", w.get_active()))
        head.append(switch)
        box.append(head)

        if dep_reason:
            line = Gtk.Box(spacing=12, margin_bottom=12)
            warn = Gtk.Label(label=dep_reason, xalign=0, wrap=True, hexpand=True)
            warn.add_css_class("vert-danger")
            line.append(warn)
            if self.fix:
                from vert.ui.install_buttons import InstallButtons
                packages, command = self.fix
                line.append(InstallButtons(packages, self.on_install_started, command))
            box.append(line)

        self.error_label = Gtk.Label(xalign=0, wrap=True, visible=False, margin_bottom=10)
        self.error_label.add_css_class("vert-danger")
        box.append(self.error_label)

        for w in _section(_("Shown for"), [self._inputs_row(p)]):
            box.append(w)
        for w in _section(_("Output"), self._output_rows(p) + self._file_rows(p)):
            box.append(w)
        for w in _section(_("After converting"), [self._after_row(p)]):
            box.append(w)
        return Gtk.ScrolledWindow(child=box, hscrollbar_policy=Gtk.PolicyType.NEVER,
                                  vexpand=True)

    def _inputs_row(self, p: Preset) -> Gtk.Widget:
        if "any" in p.inputs:
            return _row(_("File types"), None, _("All files and folders."))
        chips = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=8,
                            column_spacing=6, row_spacing=6, homogeneous=False)
        selected = list(p.inputs)
        for cat in CATEGORIES:
            if cat == "other":
                continue
            chip = Gtk.ToggleButton(label=CATEGORY_LABELS[cat](), active=cat in selected)
            chip.add_css_class("vert-chip")

            def toggled(btn, cat=cat):
                current = list(self.preset.inputs)
                if btn.get_active() and cat not in current:
                    current.append(cat)
                elif not btn.get_active() and cat in current:
                    current.remove(cat)
                if not self._set("inputs", current):
                    btn.handler_block_by_func(toggled)
                    btn.set_active(not btn.get_active())
                    btn.handler_unblock_by_func(toggled)

            chip.connect("toggled", toggled)
            chips.append(chip)
            chips.get_last_child().set_focusable(False)
        row = _row(_("File types"), None, _("The preset only appears for these files."))
        chips.set_margin_top(8)
        row.get_first_child().append(chips)
        return row

    def _spin(self, key: str, lo: int, hi: int, default: int) -> Gtk.SpinButton:
        spin = Gtk.SpinButton.new_with_range(lo, hi, 1)
        spin.set_value(self.preset.options.get(key, default))
        spin.connect("value-changed", lambda w: self._set(f"option:{key}", int(w.get_value())))
        return spin

    def _entry(self, key: str, placeholder: str) -> Gtk.Entry:
        entry = Gtk.Entry(text=str(self.preset.options.get(key, "")),
                          placeholder_text=placeholder, width_chars=12)
        entry.connect("changed", lambda w: self._set(f"option:{key}", w.get_text().strip()))
        return entry

    def _dropdown(self, key: str, values: list[str], default: str, labels=None) -> Gtk.DropDown:
        dd = Gtk.DropDown.new_from_strings(labels or values)
        current = str(self.preset.options.get(key, default))
        dd.set_selected(values.index(current) if current in values else 0)
        dd.connect("notify::selected", lambda w, _p: self._set(
            f"option:{key}", values[w.get_selected()]))
        return dd

    def _output_rows(self, p: Preset) -> list[Gtk.Widget]:
        out, rows = p.output, []
        if p.backend == "ffmpeg":
            if out in ("mp3", "m4a"):
                rows.append(_row(_("Quality"), self._dropdown(
                    "audio_bitrate", BITRATES, "192k", [b.replace("k", " kbps") for b in BITRATES])))
            elif out == "ogg":
                rows.append(_row(_("Quality"), self._spin("quality", 0, 10, 5),
                                 _("0 is smallest, 10 is best.")))
            elif out == "mp4" and "target_mb" in p.options:
                rows.append(_row(_("Target size (MB)"), self._spin("target_mb", 5, 500, 15),
                                 _("WhatsApp sends videos up to 16 MB.")))
            elif out in ("mp4", "webm"):
                rows.append(_row(_("Quality (CRF)"), self._spin("video_crf", 0, 51, 23),
                                 _("Lower is better quality and bigger files.")))
                rows.append(_row(_("Resize"), self._entry("scale", "1280:-2"),
                                 _("Width:height, -2 keeps the ratio. Empty keeps the size.")))
            elif out == "gif":
                rows.append(_row(_("Frames per second"), self._spin("fps", 1, 30, 12)))
                rows.append(_row(_("Resize"), self._entry("scale", "480:-1")))
        elif p.backend == "image":
            if out in ("jpg", "webp", "same"):
                rows.append(_row(_("Quality"), self._spin("quality", 1, 100, 85)))
            rows.append(_row(_("Resize"), self._entry("resize", "50%"),
                             _("A percentage or a size such as 1920x1080.")))
            rows.append(_row(_("Rotate"), self._dropdown("rotate", ROTATIONS, "0",
                                                         [f"{r}°" for r in ROTATIONS])))
            strip = Gtk.Switch(active=bool(p.options.get("strip_metadata")))
            strip.connect("notify::active",
                          lambda w, _p: self._set("option:strip_metadata", w.get_active()))
            rows.append(_row(_("Remove metadata"), strip, _("Drops camera and location data.")))
        elif p.backend == "pdf":
            rows.append(_row(_("Resolution (DPI)"), self._spin("dpi", 50, 600, 150)))
        elif p.backend == "img2pdf":
            combine = Gtk.Switch(active=bool(p.options.get("combine")))
            combine.connect("notify::active",
                            lambda w, _p: self._set("option:combine", w.get_active()))
            rows.append(_row(_("Combine into one PDF"), combine))
        return rows

    def _file_rows(self, p: Preset) -> list[Gtk.Widget]:
        sample = Path(SAMPLE[p.inputs[0]])
        preview = Gtk.Label(xalign=0)
        preview.add_css_class("vert-faint")

        def refresh_preview(template: str) -> None:
            ext = sample.suffix.lstrip(".") if p.output == "same" else p.output
            try:
                name = render_name(template, sample, ext, p.id, date.today())
                preview.set_label(_("{src} becomes {dst}").format(src=sample.name, dst=name))
            except PresetError as exc:
                preview.set_label(str(exc))

        entry = Gtk.Entry(text=p.filename, width_chars=16)
        entry.connect("changed", lambda w: (refresh_preview(w.get_text()),
                                            self._set("filename", w.get_text())))
        refresh_preview(p.filename)
        name_row = _row(_("File name"), entry)
        name_row.get_first_child().append(preview)

        folder = Gtk.Button(label=self._folder_label(p.output_dir))
        reset = Gtk.Button(icon_name="edit-undo-symbolic", visible=bool(p.output_dir),
                           tooltip_text=_("Save next to the original again"))
        reset.add_css_class("flat")

        def set_dir(path):
            if self._set("output_dir", path):
                folder.set_label(self._folder_label(path))
                reset.set_visible(bool(path))

        folder.connect("clicked", lambda _b: self._choose_folder(set_dir))
        reset.connect("clicked", lambda _b: set_dir(None))
        controls = Gtk.Box(spacing=4)
        controls.append(reset)
        controls.append(folder)
        return [name_row, _row(_("Save to"), controls)]

    @staticmethod
    def _folder_label(path: Optional[str]) -> str:
        return Path(path).name if path else _("Same folder")

    def _choose_folder(self, done: Callable[[str], None],
                       on_cancel: Optional[Callable[[], None]] = None) -> None:
        dialog = Gtk.FileDialog(title=_("Choose a folder"))

        def finish(dlg, result):
            try:
                folder = dlg.select_folder_finish(result)
            except Exception:
                folder = None
            if folder is not None and folder.get_path():
                done(folder.get_path())
            elif on_cancel:
                on_cancel()

        dialog.select_folder(self.get_root(), None, finish)

    def _after_row(self, p: Preset) -> Gtk.Widget:
        seg = Gtk.Box()
        seg.add_css_class("vert-seg")
        buttons = {}
        group = None
        for action, label in (("keep", _("Keep")), ("trash", _("Move to Trash")),
                              ("move", _("Move…"))):
            btn = Gtk.ToggleButton(label=label, active=p.after.action == action)
            if group:
                btn.set_group(group)
            group = group or btn
            buttons[action] = btn
            seg.append(btn)

        def picked(btn, action):
            if not btn.get_active():
                return
            if action == "move":
                def revert():
                    buttons[self.preset.after.action].set_active(True)

                def chosen(path):
                    if not (self._set("move_to", path) and self._set("after_action", "move")):
                        revert()
                self._choose_folder(chosen, revert)
            else:
                self._set("after_action", action)

        for action, btn in buttons.items():
            btn.connect("toggled", picked, action)
        hint = _("Originals are never deleted permanently.")
        if p.after.action == "move" and p.after.move_to:
            hint = _("Moved to {folder}").format(folder=p.after.move_to)
        return _row(_("Original file"), seg, hint)
