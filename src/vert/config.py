"""Paths and constants, filled in by Meson at install time.

When running from a source checkout (tests, development) the values fall
back to the repository layout.
"""
import os
import re
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]

try:
    from vert import buildconfig as _build
except ImportError:  # running from the source tree
    _build = None

APP_ID = "io.github.M_Aidil_Fitrah.Vert"

if _build is not None:
    VERSION = _build.VERSION
    PKGDATADIR = Path(_build.PKGDATADIR)
    LOCALEDIR = Path(_build.LOCALEDIR)
    BINDIR = Path(_build.BINDIR)
    PREFIX = Path(_build.PREFIX)
    DATADIR = PKGDATADIR
else:
    _match = re.search(r"version:\s*'([^']+)'", (_REPO / "meson.build").read_text())
    VERSION = _match.group(1) if _match else "0.0.0"
    PKGDATADIR = _REPO / "src"
    LOCALEDIR = _REPO / "build" / "po"
    BINDIR = _REPO / "build" / "src"
    PREFIX = None  # running from a checkout: nothing to update
    DATADIR = _REPO / "data"


def _xdg(var: str, default: str) -> Path:
    value = os.environ.get(var)
    return Path(value) if value else Path.home() / default


def config_dir() -> Path:
    return _xdg("XDG_CONFIG_HOME", ".config") / "vert"


def cache_dir() -> Path:
    return _xdg("XDG_CACHE_HOME", ".cache") / "vert"



def vert_command() -> list[str]:
    """Command that starts Vert in a new process."""
    import sys
    installed = BINDIR / "vert"
    if _build is not None and installed.exists():
        return [str(installed)]
    return [sys.executable, "-c",
            f"import sys; sys.path.insert(0, {str(PKGDATADIR)!r}); "
            "from vert.main import main; sys.exit(main(sys.argv[1:]))"]
