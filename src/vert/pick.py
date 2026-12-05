"""Choose which presets the donut offers for a selection of files."""
from pathlib import Path

from vert import deps, presets
from vert.i18n import ngettext
from vert.mime import category_for_path

HUB_MAX = 18


def candidates(files: list[Path]) -> list[presets.Preset]:
    categories = set()
    suffixes = {f.suffix.lower() for f in files}
    for f in files:
        cat = category_for_path(f)
        if cat is None:
            return []
        categories.add(cat)
    cfg, _warning = presets.load()
    status = deps.cached()
    return [p for p in presets.matching_presets(cfg, categories, len(files), suffixes)
            if deps.preset_available(p, status)[0]]


def hub_label(files: list[Path]) -> str:
    if len(files) != 1:
        return ngettext("{n} file", "{n} files", len(files)).format(n=len(files))
    name = files[0].name
    return name if len(name) <= HUB_MAX else name[:HUB_MAX - 1] + "…"
