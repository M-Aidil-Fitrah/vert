"""Editing operations on presets used by the Settings app (no GTK)."""
import copy
import json
from datetime import date
from pathlib import Path

from vert.i18n import _
from vert.mime import CATEGORIES
from vert.naming import render_name
from vert.presets import AFTER_ACTIONS, Config, Preset, PresetError, load_defaults

GROUPS = ("audio", "video", "image", "documents", "files")

_NEW = {
    "audio": dict(inputs=["audio", "video"], backend="ffmpeg", output="mp3",
                  options={"audio_bitrate": "192k"}),
    "video": dict(inputs=["video"], backend="ffmpeg", output="mp4", options={"video_crf": 23}),
    "image": dict(inputs=["image"], backend="image", output="jpg", options={"quality": 85}),
    "documents": dict(inputs=["office"], backend="document", output="pdf", options={}),
    "files": dict(inputs=["any"], backend="archive", output="zip", options={}),
}


def group_of(preset: Preset) -> str:
    first = preset.inputs[0]
    if first in ("any", "archive", "folder", "other"):
        return "files"
    if first in ("office", "pdf", "markdown", "text", "csv"):
        return "documents"
    return first


def grouped(cfg: Config) -> dict[str, list[Preset]]:
    out: dict[str, list[Preset]] = {g: [] for g in GROUPS}
    for p in cfg.presets:
        out[group_of(p)].append(p)
    return out


def filter_presets(cfg: Config, query: str) -> dict[str, list[Preset]]:
    """Groups with the presets whose name, format or hint contains the query."""
    q = query.strip().lower()
    if not q:
        return grouped(cfg)
    out: dict[str, list[Preset]] = {}
    for group, items in grouped(cfg).items():
        hits = [p for p in items if any(q in str(v).lower() for v in
                                        (p.name, p.short, p.hint, p.output, p.id))]
        if hits:
            out[group] = hits
    return out


def apply_field(preset: Preset, field: str, value) -> Preset:
    p = copy.deepcopy(preset)
    if field == "name":
        if not str(value).strip():
            raise PresetError(_("A preset needs a name"))
        p.name = str(value).strip()
    elif field == "enabled":
        p.enabled = bool(value)
    elif field == "favorite":
        p.favorite = bool(value)
    elif field == "inputs":
        value = [v for v in value if v in CATEGORIES or v == "any"]
        if not value:
            raise PresetError(_("A preset needs at least one file type"))
        p.inputs = value
    elif field.startswith("option:"):
        key = field.split(":", 1)[1]
        if value is None or value == "":
            p.options.pop(key, None)
        else:
            p.options[key] = value
    elif field == "filename":
        render_name(str(value), Path("example.wav"), "mp3", p.id, date.today())
        p.filename = str(value)
    elif field == "output_dir":
        p.output_dir = str(value) if value else None
    elif field == "after_action":
        if value not in AFTER_ACTIONS:
            raise PresetError(_("Unknown action"))
        if value == "move" and not p.after.move_to:
            raise PresetError(_("Choose a folder to move originals to first"))
        p.after.action = value
    elif field == "move_to":
        p.after.move_to = str(value) if value else None
        if not value and p.after.action == "move":
            p.after.action = "keep"
    else:
        raise PresetError(f"unknown field {field}")
    return p


def _index(cfg: Config, pid: str) -> int:
    for i, p in enumerate(cfg.presets):
        if p.id == pid:
            return i
    raise KeyError(pid)


def replace(cfg: Config, preset: Preset) -> None:
    cfg.presets[_index(cfg, preset.id)] = preset


def _free_id(cfg: Config, base: str) -> str:
    ids = {p.id for p in cfg.presets}
    if base not in ids:
        return base
    n = 2
    while f"{base}-{n}" in ids:
        n += 1
    return f"{base}-{n}"


def duplicate(cfg: Config, pid: str) -> Preset:
    i = _index(cfg, pid)
    new = copy.deepcopy(cfg.presets[i])
    new.id = _free_id(cfg, f"{pid}-copy")
    new.name = _("{name} (copy)").format(name=new.name)
    cfg.presets.insert(i + 1, new)
    return new


def delete(cfg: Config, pid: str) -> None:
    del cfg.presets[_index(cfg, pid)]


def reset(cfg: Config, pid: str) -> bool:
    default = next((p for p in load_defaults().presets if p.id == pid), None)
    if default is None:
        return False
    default.name = _(default.name)
    default.hint = _(default.hint) if default.hint else default.hint
    cfg.presets[_index(cfg, pid)] = default
    return True


def move(cfg: Config, pid: str, step: int) -> None:
    i = _index(cfg, pid)
    group = group_of(cfg.presets[i])
    same = [k for k, p in enumerate(cfg.presets) if group_of(p) == group]
    pos = same.index(i) + step
    if 0 <= pos < len(same):
        j = same[pos]
        cfg.presets[i], cfg.presets[j] = cfg.presets[j], cfg.presets[i]


def new_preset(cfg: Config, group: str) -> Preset:
    spec = copy.deepcopy(_NEW[group])
    pid = _free_id(cfg, f"custom-{group}")
    p = Preset(id=pid, name=_("New preset"), short=spec["output"].upper(), hint="",
               enabled=True, **spec)
    members = [k for k, q in enumerate(cfg.presets) if group_of(q) == group]
    cfg.presets.insert(members[-1] + 1 if members else len(cfg.presets), p)
    return p


def export_presets(cfg: Config) -> str:
    from vert.presets import to_dict
    return json.dumps(to_dict(cfg), indent=2, ensure_ascii=False) + "\n"


def import_presets(cfg: Config, text: str) -> list[str]:
    """Add presets from an exported file. Existing presets are never replaced:
    an id already in use gets an "-imported" suffix. Returns the new ids."""
    from vert.presets import parse
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise PresetError(_("This is not a Vert presets file")) from exc
    incoming = parse(data).presets
    added = []
    for p in incoming:
        if any(q.id == p.id for q in cfg.presets):
            p.id = _free_id(cfg, f"{p.id}-imported")
        cfg.presets.append(p)
        added.append(p.id)
    return added
