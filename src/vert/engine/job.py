"""A single conversion unit."""
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Optional

from vert.presets import Preset

Kind = Literal["ffmpeg", "image", "document", "pdf", "img2pdf"]


@dataclass
class Job:
    preset: Preset
    inputs: list[Path]
    final: Path
    argv: list[str]
    tmp: Path
    kind: Kind
    duration_s: Optional[float] = None
