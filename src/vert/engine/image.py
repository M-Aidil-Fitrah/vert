"""ImageMagick command lines for image presets."""
from pathlib import Path

from vert.presets import Preset

MULTI_FRAME = {".gif", ".tif", ".tiff", ".ico", ".pdf", ".webp", ".heic", ".avif"}
ICO_SIZES = "256,128,64,48,32,16"


def build(preset: Preset, src: Path, tmp: Path) -> list[str]:
    same_format = src.suffix.lower() == tmp.suffix.lower()
    source = str(src)
    if src.suffix.lower() in MULTI_FRAME and not same_format:
        source += "[0]"
    opts = preset.options
    # Vector input (SVG) is rendered at this resolution; it must precede the input.
    density = ["-density", str(opts["density"])] if opts.get("density") else []
    args = ["magick", *density, source, "-auto-orient"]
    if opts.get("strip_metadata"):
        args.append("-strip")
    if opts.get("rotate"):
        args += ["-rotate", str(opts["rotate"])]
    if opts.get("resize"):
        args += ["-resize", str(opts["resize"])]
    if "quality" in opts:
        args += ["-quality", str(opts["quality"])]
    if tmp.suffix.lower() == ".ico":
        args += ["-define", f"icon:auto-resize={ICO_SIZES}"]
    args.append(str(tmp))
    return args
