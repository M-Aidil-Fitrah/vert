"""Check GitHub for a newer Vert and install it into the same prefix.

Only tags named vX.Y.Z of the Vert repository are considered. The release is
built with Meson in a temporary folder; nothing in the installation changes
until `meson install` runs, so a failed download or build leaves Vert as it was.
"""
import json
import os
import re
import shutil
import subprocess
import tarfile
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import Callable, Optional

from vert import config
from vert.i18n import _

REPO = "M-Aidil-Fitrah/vert"
CHECK_EVERY_S = 24 * 3600
TIMEOUT_S = 15
_VERSION = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)$")


class UpdateError(Exception):
    """changed=True when files of the installation may already have been replaced."""

    def __init__(self, message: str, changed: bool = False):
        super().__init__(message)
        self.changed = changed


class CheckError(Exception):
    pass


# -- versions ------------------------------------------------------------------
def parse_version(text: str) -> Optional[tuple[int, int, int]]:
    m = _VERSION.match(text.strip())
    return tuple(int(x) for x in m.groups()) if m else None


def latest_from_tags(tags: list) -> Optional[str]:
    versions = [v for v in (parse_version(t.get("name", "")) for t in tags) if v]
    return ".".join(map(str, max(versions))) if versions else None


def is_newer(candidate: str, current: str = None) -> bool:
    a, b = parse_version(candidate), parse_version(current or config.VERSION)
    return bool(a and b and a > b)


# -- urls ----------------------------------------------------------------------
def _urls(version: str = "") -> dict:
    base = os.environ.get("VERT_UPDATE_SERVER")
    if base:
        return {"tags": f"{base}/repos/{REPO}/tags?per_page=100",
                "archive": f"{base}/{REPO}/archive/refs/tags/v{version}.tar.gz",
                "changelog": f"{base}/{REPO}/v{version}/CHANGELOG.md"}
    return {"tags": f"https://api.github.com/repos/{REPO}/tags?per_page=100",
            "archive": f"https://github.com/{REPO}/archive/refs/tags/v{version}.tar.gz",
            "changelog": f"https://raw.githubusercontent.com/{REPO}/v{version}/CHANGELOG.md"}


def _get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": f"Vert/{config.VERSION}",
                                               "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:
        return resp.read()


# -- check -----------------------------------------------------------------------
def _state_file() -> Path:
    return config.cache_dir() / "update.json"


def _state() -> dict:
    try:
        return json.loads(_state_file().read_text())
    except (OSError, ValueError):
        return {}


def _save_state(data: dict) -> None:
    try:
        path = _state_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data))
    except OSError:
        pass


def check(force: bool = False, raise_errors: bool = False) -> Optional[str]:
    """A newer version than the installed one, or None.

    Background checks stay silent when offline; a check the user asked for
    (raise_errors=True) raises CheckError so it is not mistaken for "up to date".
    """
    state = _state()
    if not force and time.time() - state.get("checked_at", 0) < CHECK_EVERY_S:
        latest = state.get("latest")
    else:
        try:
            tags = json.loads(_get(_urls()["tags"]))
            if not isinstance(tags, list):
                raise ValueError(_("GitHub sent an unexpected answer"))
            latest = latest_from_tags([t for t in tags if isinstance(t, dict)])
        except Exception as exc:  # offline, rate limit, odd reply: never crash
            if raise_errors:
                raise CheckError(str(exc)) from exc
            return None
        state.update(checked_at=time.time(), latest=latest)
        _save_state(state)
    return latest if latest and is_newer(latest) else None


def should_notify(version: str) -> bool:
    return _state().get("notified") != version


def mark_notified(version: str) -> None:
    state = _state()
    state["notified"] = version
    _save_state(state)


def release_notes(version: str) -> list[tuple[str, str]]:
    """CHANGELOG sections from the installed version up to `version`."""
    try:
        text = _get(_urls(version)["changelog"]).decode("utf-8", "replace")
    except OSError:
        return []
    return changelog_between(text, config.VERSION, version)


def changelog_between(text: str, current: str, latest: str) -> list[tuple[str, str]]:
    low, high = parse_version(current), parse_version(latest)
    out = []
    for m in re.finditer(r"^## \[(\d+\.\d+\.\d+)\][^\n]*\n(.*?)(?=^## \[|\Z)", text,
                         re.M | re.S):
        v = parse_version(m.group(1))
        if v and low and high and low < v <= high:
            out.append((m.group(1), m.group(2).strip()))
    return out


def local_notes(version: str) -> str:
    """This version's CHANGELOG section from the installed copy."""
    try:
        text = (config.DATADIR / "CHANGELOG.md").read_text(encoding="utf-8")
    except OSError:
        return ""
    sections = changelog_between(text, "0.0.0", version)
    return next((body for v, body in sections if v == version), "")


# -- what's new after an update -------------------------------------------------------
def pending_whats_new() -> Optional[str]:
    return _state().get("whats_new")


def clear_whats_new() -> None:
    state = _state()
    state.pop("whats_new", None)
    _save_state(state)


# -- install ------------------------------------------------------------------------
def can_update() -> bool:
    """Only a per-user install (a writable prefix in the home folder) updates itself;
    a system install (/usr, e.g. an RPM) is updated by the package manager."""
    prefix = config.PREFIX
    if prefix is None or shutil.which("meson") is None:
        return False
    try:
        inside_home = Path(prefix).resolve().is_relative_to(Path.home().resolve())
    except OSError:
        return False
    return inside_home and os.access(prefix, os.W_OK)


def extract(archive: Path, dest: Path) -> Path:
    """Extract safely (no absolute paths, no "..", no links out); return the top folder."""
    dest.mkdir(parents=True, exist_ok=True)
    try:
        with tarfile.open(archive) as tar:
            tar.extractall(dest, filter="data")
    except (tarfile.TarError, OSError) as exc:
        raise UpdateError(_("The download is not a valid release: {error}").format(
            error=exc)) from exc
    tops = [p for p in dest.iterdir() if p.is_dir()]
    if len(tops) != 1 or not (tops[0] / "meson.build").exists():
        raise UpdateError(_("The download does not look like a Vert release"))
    return tops[0]


def _run(argv: list[str], log: Callable[[str], None], cwd: Optional[Path] = None,
         changed: bool = False) -> None:
    log("$ " + " ".join(argv))
    proc = subprocess.run(argv, cwd=cwd, capture_output=True, text=True)
    for line in (proc.stdout + proc.stderr).splitlines()[-20:]:
        log(line)
    if proc.returncode != 0:
        raise UpdateError(_("{step} failed").format(step=" ".join(argv[:2])), changed=changed)


def _meson_install(work: Path, log: Callable[[str], None]) -> None:
    _run(["meson", "install", "-C", str(work / "build")], log, changed=True)


def _install_into(prefix: Path, work: Path, log: Callable[[str], None]) -> None:
    """Install over the old version, swapping Vert's own package folder so files
    the new version dropped disappear, and the old ones come back on failure."""
    log(_("Installing…"))
    pkg = prefix / "share" / "vert" / "vert"
    backup = None
    if pkg.is_dir():
        backup = pkg.with_name(f"vert.old-{int(time.time())}")
        os.rename(pkg, backup)
    try:
        _meson_install(work, log)
    except BaseException:
        if backup is not None:
            shutil.rmtree(pkg, ignore_errors=True)
            os.rename(backup, pkg)
        raise
    if backup is not None:
        shutil.rmtree(backup, ignore_errors=True)


def install(version: str, prefix: Path, log: Callable[[str], None]) -> None:
    """Download, build and install `version` into `prefix`. Raises UpdateError."""
    if parse_version(version) is None:
        raise UpdateError(_("Not a release version: {v}").format(v=version))
    with tempfile.TemporaryDirectory(prefix="vert-update-", dir=config.cache_dir()
                                     if config.cache_dir().exists() else None) as tmp:
        work = Path(tmp)
        log(_("Downloading Vert {v}…").format(v=version))
        try:
            (work / "release.tar.gz").write_bytes(_get(_urls(version)["archive"]))
        except OSError as exc:
            raise UpdateError(_("Could not download the update: {error}").format(
                error=exc)) from exc
        source = extract(work / "release.tar.gz", work / "src")
        log(_("Building…"))
        _run(["meson", "setup", str(work / "build"), f"--prefix={prefix}"], log, cwd=source)
        _run(["meson", "compile", "-C", str(work / "build")], log)
        _install_into(Path(prefix), work, log)
    for argv in (["gtk-update-icon-cache", "-q", "-f", "-t",
                  str(prefix / "share" / "icons" / "hicolor")],
                 ["update-desktop-database", "-q", str(prefix / "share" / "applications")]):
        try:
            subprocess.run(argv, capture_output=True, timeout=30)
        except (OSError, subprocess.SubprocessError):
            pass
    state = _state()
    state.update(whats_new=version, latest=version)
    _save_state(state)
    log(_("Vert {v} is installed.").format(v=version))
