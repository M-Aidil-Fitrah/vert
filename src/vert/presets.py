"""Preset model and storage in ~/.config/vert/presets.json."""
import json
import os
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Literal, Optional

from vert import config
from vert.i18n import _
from vert.mime import CATEGORIES, Category

SCHEMA_VERSION = 1
BACKENDS = ("ffmpeg", "image", "document", "pdf", "img2pdf", "pandoc", "pdftool", "pdfmerge",
            "archive", "metadata")
AFTER_ACTIONS = ("keep", "trash", "move")

Backend = Literal["ffmpeg", "image", "document", "pdf", "img2pdf", "pandoc", "pdftool",
                  "pdfmerge", "archive", "metadata"]
ANY = "any"


# Built-in preset ids each release shipped. A file written before
# known_defaults existed is dated by the newest generation it contains.
RELEASE_DEFAULTS: tuple[tuple[str, ...], ...] = (
    (  # v0.1.0
        "to-mp3", "to-aac", "to-ogg", "to-flac", "to-wav", "to-mp4", "to-webm", "to-mkv",
        "to-gif", "compress-video", "to-jpg", "to-png", "to-webp", "to-ico", "shrink-50",
        "images-to-pdf", "office-to-pdf", "pdf-to-png",
    ),
    (  # v0.2.0
        "to-mp3", "to-aac", "to-ogg", "to-flac", "to-wav", "normalize-audio", "to-mp4",
        "to-webm", "to-mkv", "to-gif", "compress-video", "whatsapp-video", "remove-audio",
        "to-jpg", "to-png", "to-webp", "to-ico", "shrink-50", "images-to-pdf", "webp-to-jpg",
        "webp-to-png", "office-to-pdf", "pdf-to-png", "merge-pdf", "compress-pdf",
        "pdf-to-text", "md-to-pdf", "md-to-html", "md-to-docx", "txt-to-pdf", "txt-to-docx",
    ),
    (  # v0.3.0
        "to-mp3", "to-aac", "to-ogg", "to-flac", "to-wav", "normalize-audio", "to-mp4",
        "to-webm", "to-mkv", "to-gif", "compress-video", "whatsapp-video", "remove-audio",
        "to-jpg", "to-png", "to-webp", "to-ico", "shrink-50", "images-to-pdf", "webp-to-jpg",
        "webp-to-png", "heic-to-jpg", "svg-to-png", "to-avif", "office-to-pdf", "pdf-to-png",
        "merge-pdf", "compress-pdf", "pdf-to-text", "split-pdf", "rotate-pdf", "protect-pdf",
        "pdf-to-word", "md-to-pdf", "md-to-html", "md-to-docx", "txt-to-pdf", "txt-to-docx",
        "xlsx-to-csv", "csv-to-xlsx", "compress-zip", "extract-here",
    ),
)


def _legacy_known(present: set) -> set:
    """Built-ins a file without known_defaults had already been given."""
    known: set = set()
    for generation in RELEASE_DEFAULTS:
        if present & (set(generation) - known) or not known:
            known |= set(generation)
    return known


class PresetError(ValueError):
    pass


@dataclass
class AfterAction:
    action: Literal["keep", "trash", "move"] = "keep"
    move_to: Optional[str] = None


@dataclass
class Preset:
    id: str
    name: str
    short: str
    hint: str
    enabled: bool
    inputs: list[Category]
    backend: Backend
    output: str
    options: dict = field(default_factory=dict)
    filename: str = "{name}.{ext}"
    output_dir: Optional[str] = None
    after: AfterAction = field(default_factory=AfterAction)
    min_files: int = 1
    extensions: list[str] = field(default_factory=list)
    favorite: bool = False

    def accepts(self, category: str) -> bool:
        return ANY in self.inputs or category in self.inputs


@dataclass
class Settings:
    max_jobs: int = 0
    notify_on_finish: bool = True
    show_progress: bool = True
    welcome_done: bool = False
    check_updates: bool = True
    # Built-in presets this file has already been given; a new release adds the
    # ones missing here, and a built-in the user deleted is not brought back.
    known_defaults: list[str] = field(default_factory=list)


@dataclass
class Config:
    version: int
    settings: Settings
    presets: list[Preset]


def config_path() -> Path:
    return config.config_dir() / "presets.json"


def _defaults_file() -> Path:
    return config.DATADIR / "default-presets.json"


def _req(d: dict, key: str, kind):
    if key not in d:
        raise PresetError(f"missing field '{key}'")
    value = d[key]
    if not isinstance(value, kind):
        raise PresetError(f"field '{key}' has the wrong type")
    return value


def _parse_preset(d: dict) -> Preset:
    if not isinstance(d, dict):
        raise PresetError("preset must be an object")
    pid = _req(d, "id", str)
    if not pid:
        raise PresetError("preset id is empty")
    inputs = _req(d, "inputs", list)
    if not inputs or any(i not in CATEGORIES and i != ANY for i in inputs):
        raise PresetError(f"preset '{pid}' has invalid inputs")
    backend = _req(d, "backend", str)
    if backend not in BACKENDS:
        raise PresetError(f"preset '{pid}' has unknown backend '{backend}'")
    after_d = d.get("after") or {}
    if not isinstance(after_d, dict):
        raise PresetError(f"preset '{pid}' after must be an object")
    action = after_d.get("action", "keep")
    move_to = after_d.get("move_to")
    if action not in AFTER_ACTIONS:
        raise PresetError(f"preset '{pid}' has unknown after-action '{action}'")
    if action == "move" and not move_to:
        raise PresetError(f"preset '{pid}' moves files but has no folder")
    options = d.get("options") or {}
    if not isinstance(options, dict):
        raise PresetError(f"preset '{pid}' options must be an object")
    output_dir = d.get("output_dir")
    if output_dir is not None and not isinstance(output_dir, str):
        raise PresetError(f"preset '{pid}' output_dir must be text")
    min_files = d.get("min_files", 1)
    if not isinstance(min_files, int) or isinstance(min_files, bool) or min_files < 1:
        raise PresetError(f"preset '{pid}' min_files must be a whole number of 1 or more")
    extensions = d.get("extensions") or []
    if not isinstance(extensions, list) or not all(
            isinstance(e, str) and e.startswith(".") and len(e) > 1 for e in extensions):
        raise PresetError(f"preset '{pid}' extensions must look like [\".webp\"]")
    return Preset(
        id=pid,
        name=_req(d, "name", str),
        short=d.get("short") or _req(d, "output", str).upper(),
        hint=d.get("hint", ""),
        enabled=bool(d.get("enabled", True)),
        inputs=list(inputs),
        backend=backend,  # type: ignore[arg-type]
        output=_req(d, "output", str),
        options=dict(options),
        filename=d.get("filename") or "{name}.{ext}",
        output_dir=output_dir,
        after=AfterAction(action=action, move_to=move_to),
        min_files=min_files,
        extensions=[e.lower() for e in extensions],
        favorite=bool(d.get("favorite", False)),
    )


def parse(data: dict) -> Config:
    if not isinstance(data, dict):
        raise PresetError("configuration must be an object")
    version = data.get("version")
    if version != SCHEMA_VERSION:
        raise PresetError(f"unsupported configuration version {version!r}")
    s = data.get("settings") or {}
    if not isinstance(s, dict):
        raise PresetError("settings must be an object")
    max_jobs = s.get("max_jobs", 0)
    if not isinstance(max_jobs, int) or max_jobs < 0:
        raise PresetError("max_jobs must be a whole number of 0 or more")
    settings = Settings(max_jobs=max_jobs, notify_on_finish=bool(s.get("notify_on_finish", True)),
                        show_progress=bool(s.get("show_progress", True)),
                        welcome_done=bool(s.get("welcome_done", False)),
                        check_updates=bool(s.get("check_updates", True)),
                        known_defaults=[str(x) for x in s.get("known_defaults") or []
                                        if isinstance(x, str)])
    items = [_parse_preset(p) for p in _req(data, "presets", list)]
    ids = [p.id for p in items]
    if len(ids) != len(set(ids)):
        raise PresetError("preset ids must be unique")
    return Config(version=version, settings=settings, presets=items)


def to_dict(cfg: Config) -> dict:
    return asdict(cfg)


def load_defaults() -> Config:
    cfg = parse(json.loads(_defaults_file().read_text(encoding="utf-8")))
    cfg.settings.known_defaults = sorted(p.id for p in cfg.presets)
    return cfg


def save(cfg: Config, path: Optional[Path] = None) -> None:
    path = path or config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    try:
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(to_dict(cfg), fh, indent=2, ensure_ascii=False)
            fh.write("\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def _translated_defaults() -> Config:
    """Defaults with names in the user's language, used when a file is created."""
    cfg = load_defaults()
    for p in cfg.presets:
        p.name = _(p.name)
        p.hint = _(p.hint) if p.hint else p.hint
    return cfg


def _group_key(p: Preset) -> str:
    first = p.inputs[0]
    if first in ("any", "archive", "folder", "other"):
        return "files"
    if first in ("office", "pdf", "markdown", "text", "csv"):
        return "documents"
    return first


def add_new_defaults(cfg: Config) -> bool:
    """Give an existing file the built-in presets added by newer releases."""
    defaults = _translated_defaults().presets
    present = {p.id for p in cfg.presets}
    known = set(cfg.settings.known_defaults) | present
    if not cfg.settings.known_defaults:
        known |= _legacy_known(present)
    added = False
    for d in defaults:
        if d.id in known:
            continue
        same_group = [i for i, p in enumerate(cfg.presets) if _group_key(p) == _group_key(d)]
        cfg.presets.insert(same_group[-1] + 1 if same_group else len(cfg.presets), d)
        added = True
    before = set(cfg.settings.known_defaults)
    cfg.settings.known_defaults = sorted(before | {d.id for d in defaults})
    added = added or set(cfg.settings.known_defaults) != before
    return added


def load(path: Optional[Path] = None) -> tuple[Config, Optional[str]]:
    """Load the user's presets, creating or repairing the file as needed.

    Returns the configuration and a warning to show the user, if any.
    """
    path = path or config_path()
    if not path.exists():
        cfg = _translated_defaults()
        save(cfg, path)
        return cfg, None
    try:
        cfg = parse(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError, AttributeError) as exc:
        return _restore_defaults(path, exc)
    if add_new_defaults(cfg):
        try:
            save(cfg, path)
        except OSError:
            pass  # still usable this time; adding is retried on the next load
    return cfg, None


def _restore_defaults(path: Path, exc: Exception) -> tuple[Config, str]:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = path.with_name(f"{path.name}.bak-{stamp}")
    try:
        os.replace(path, backup)
    except OSError:
        backup = None
    cfg = _translated_defaults()
    save(cfg, path)
    where = backup.name if backup else path.name
    message = _("Your presets could not be read ({error}). Defaults were restored; "
                "the old file was kept as {file}.").format(error=exc, file=where)
    _write_restore_warning(message)
    return cfg, message


def _warning_file() -> Path:
    return config.config_dir() / "restored-warning.txt"


def _write_restore_warning(message: str) -> None:
    try:
        _warning_file().write_text(message, encoding="utf-8")
    except OSError:
        pass


def pop_restore_warning() -> Optional[str]:
    """Return and clear a repair warning left by another Vert process."""
    path = _warning_file()
    try:
        message = path.read_text(encoding="utf-8")
    except OSError:
        return None
    path.unlink(missing_ok=True)
    return message or None


def matching_presets(cfg: Config, categories: set[Category], n_files: int = 1,
                     suffixes: Optional[set[str]] = None) -> list[Preset]:
    """Enabled presets that accept every selected file, in the user's order."""
    if not categories:
        return []
    suffixes = {s.lower() for s in suffixes or set()}
    out = []
    for p in cfg.presets:
        if not p.enabled or not all(p.accepts(c) for c in categories) or n_files < p.min_files:
            continue
        if p.extensions and not (suffixes and suffixes <= set(p.extensions)):
            continue
        # A built-in plain "to X" format conversion is pointless when every file already
        # is X. Tools that keep the format on purpose (split, compress, ZIP…) stay.
        if (suffixes and suffixes == {"." + p.output} and p.backend in ("image", "ffmpeg")
                and _is_builtin_plain(p) and not p.extensions):
            continue
        out.append(p)
    # A preset made for these exact extensions replaces its built-in generic twin.
    specific = {(p.backend, p.output) for p in out if p.extensions}
    kept = [p for p in out if p.extensions or (p.backend, p.output) not in specific
            or not _is_builtin_plain(p)]
    # Starred presets lead the ring; the rest keep the user's order.
    return sorted(kept, key=lambda p: not p.favorite)


_BUILTIN: Optional[dict] = None


def _is_builtin_plain(p: Preset) -> bool:
    """True for an unmodified built-in format conversion (never a user's own preset)."""
    global _BUILTIN
    if _BUILTIN is None:
        _BUILTIN = {d.id: d for d in load_defaults().presets}
    default = _BUILTIN.get(p.id)
    return (default is not None and p.filename == "{name}.{ext}"
            and p.options == default.options and p.backend == default.backend
            and p.output == default.output)

