"""Collapsible tree of presets grouped by file type."""
from typing import Callable, Optional

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gio, GLib, Gtk, Pango  # noqa: E402

from vert import preset_ops as ops  # noqa: E402
from vert.i18n import _  # noqa: E402
from vert.presets import Config, Preset  # noqa: E402
from vert.ui.icons import category_icon  # noqa: E402

GROUP_LABELS = {
    "audio": lambda: _("Audio"),
    "video": lambda: _("Video"),
    "image": lambda: _("Images"),
    "documents": lambda: _("Documents"),
    "files": lambda: _("Files and archives"),
}
GROUP_ICONS = {"audio": "audio", "video": "video", "image": "image", "documents": "office",
               "files": "archive"}
REVEAL_MS = 200
SIDEBAR_WIDTH = 210


def _ext_label(p: Preset) -> str:
    if not p.enabled:
        return _("disabled")
    return _("same") if p.output == "same" else "." + p.output


class PresetSidebar(Gtk.Box):
    """Emits on_select(preset) and on_action(name, preset_id) for menu actions."""

    def __init__(self, on_select: Callable[[Preset], None],
                 on_action: Callable[[str, str], None], on_add: Callable[[str], None]):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, width_request=SIDEBAR_WIDTH)
        self.set_hexpand(False)  # stays narrow when the window is maximized
        self.add_css_class("vert-sidebar")
        self.on_select = on_select
        self.on_action = on_action
        self.on_add = on_add
        self.expanded: set[str] = set()
        self.selected: Optional[str] = None
        self.cfg: Optional[Config] = None

        self.query = ""
        self.search = Gtk.SearchEntry(placeholder_text=_("Search presets"), margin_bottom=8)
        self.search.connect("search-changed", self._on_search)
        self.append(self.search)
        self.tree = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        self.append(Gtk.ScrolledWindow(child=self.tree, vexpand=True,
                                       hscrollbar_policy=Gtk.PolicyType.NEVER))
        add = Gtk.Button(margin_top=8)
        box = Gtk.Box(spacing=6, halign=Gtk.Align.CENTER)
        box.append(Gtk.Image.new_from_icon_name("list-add-symbolic"))
        box.append(Gtk.Label(label=_("Add preset")))
        add.set_child(box)
        add.connect("clicked", lambda _b: self.on_add(self._current_group()))
        self.append(add)

        group = Gio.SimpleActionGroup()
        for name in ("duplicate", "delete", "reset", "up", "down"):
            action = Gio.SimpleAction.new(name, GLib.VariantType.new("s"))
            action.connect("activate", self._on_menu, name)
            group.add_action(action)
        self.insert_action_group("preset", group)

    def _on_search(self, entry) -> None:
        self.query = entry.get_text()
        if self.cfg is not None:
            self.show(self.cfg, self.selected)

    def _current_group(self) -> str:
        if self.cfg and self.selected:
            p = next((x for x in self.cfg.presets if x.id == self.selected), None)
            if p:
                return ops.group_of(p)
        return "audio"

    def _on_menu(self, _action, param, name) -> None:
        self.on_action(name, param.get_string())

    # -- building -----------------------------------------------------------
    def show(self, cfg: Config, selected: Optional[str]) -> None:
        self.cfg = cfg
        self.selected = selected
        if selected:
            p = next((x for x in cfg.presets if x.id == selected), None)
            if p:
                self.expanded.add(ops.group_of(p))
        while child := self.tree.get_first_child():
            self.tree.remove(child)
        groups = ops.filter_presets(cfg, self.query)
        if self.query:
            self.expanded |= set(groups)
        if not groups:
            empty = Gtk.Label(label=_("No preset matches"), xalign=0, margin_start=8,
                              margin_top=6)
            empty.add_css_class("vert-faint")
            self.tree.append(empty)
        for group, items in groups.items():
            self._add_group(group, items)

    def _add_group(self, group: str, items: list[Preset]) -> None:
        header = Gtk.Button()
        header.add_css_class("flat")
        header.add_css_class("vert-cat")
        row = Gtk.Box(spacing=7)
        chevron = Gtk.Image.new_from_icon_name("pan-end-symbolic")
        chevron.add_css_class("vert-chevron")
        row.append(chevron)
        row.append(Gtk.Image.new_from_icon_name(category_icon(GROUP_ICONS[group])))
        row.append(Gtk.Label(label=GROUP_LABELS[group](), xalign=0, hexpand=True))
        count = Gtk.Label(label=str(len(items)))
        count.add_css_class("vert-count")
        row.append(count)
        header.set_child(row)

        kids = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        kids.add_css_class("vert-kids")
        for p in items:
            kids.append(self._item(p))
        revealer = Gtk.Revealer(child=kids,
                                transition_type=Gtk.RevealerTransitionType.SLIDE_DOWN,
                                transition_duration=REVEAL_MS)
        is_open = group in self.expanded
        revealer.set_reveal_child(is_open)
        if is_open:
            header.add_css_class("expanded")

        def toggle(_btn):
            now_open = not revealer.get_reveal_child()
            revealer.set_reveal_child(now_open)
            if now_open:
                self.expanded.add(group)
                header.add_css_class("expanded")
            else:
                self.expanded.discard(group)
                header.remove_css_class("expanded")

        header.connect("clicked", toggle)
        self.tree.append(header)
        self.tree.append(revealer)

    def _item(self, p: Preset) -> Gtk.Widget:
        btn = Gtk.Button()
        btn.add_css_class("flat")
        btn.add_css_class("vert-item")
        if p.id == self.selected:
            btn.add_css_class("selected")
        if not p.enabled:
            btn.add_css_class("disabled")
        row = Gtk.Box(spacing=6)
        if p.favorite:
            star = Gtk.Image.new_from_icon_name("starred-symbolic")
            star.add_css_class("vert-star-mark")
            row.append(star)
        row.append(Gtk.Label(label=p.name, xalign=0, hexpand=True,
                             ellipsize=Pango.EllipsizeMode.END))
        ext = Gtk.Label(label=_ext_label(p))
        ext.add_css_class("vert-ext")
        row.append(ext)
        btn.set_child(row)
        btn.connect("clicked", lambda _b: self.on_select(p))

        menu = Gio.Menu()
        for label, name in ((_("Duplicate"), "duplicate"), (_("Move up"), "up"),
                            (_("Move down"), "down"), (_("Reset to default"), "reset"),
                            (_("Delete"), "delete")):
            item = Gio.MenuItem.new(label, None)
            item.set_action_and_target_value(f"preset.{name}", GLib.Variant.new_string(p.id))
            menu.append_item(item)

        def open_menu(*_args):
            popover = Gtk.PopoverMenu.new_from_model(menu)
            popover.set_has_arrow(False)
            popover.set_parent(btn)
            popover.connect("closed", lambda pop: GLib.idle_add(pop.unparent))
            popover.popup()

        right = Gtk.GestureClick(button=3)
        right.connect("pressed", open_menu)
        btn.add_controller(right)
        return btn
