"""A single conversion unit."""
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, Optional

from vert.presets import Preset

Kind = Literal["ffmpeg", "image", "document", "pdf", "img2pdf", "pandoc", "tool", "extract"]

# Kinds whose temporary path is a folder the tools write into.
DIR_KINDS = ("document", "pdf", "extract")


@dataclass
class Job:
    preset: Preset
    inputs: list[Path]
    final: Path
    argv: list[str]
    tmp: Path
    kind: Kind
    duration_s: Optional[float] = None
    then: list[list[str]] = field(default_factory=list)  # further steps, run in order
    cwd: Optional[Path] = None                            # working folder for the tools
    # Private files (path -> text) written with mode 0600 before the run and
    # removed afterwards, e.g. a password the tools read from a file.
    secret_files: dict[str, str] = field(default_factory=dict)
    extra_tmp: list[Path] = field(default_factory=list)  # intermediates removed afterwards
