import importlib
import shutil
import subprocess
from pathlib import Path

import pytest

from vert import config, i18n, presets

PO = Path(__file__).resolve().parents[1] / "po" / "id.po"


def _compile(tmp_path) -> Path:
    out = tmp_path / "locale" / "id" / "LC_MESSAGES"
    out.mkdir(parents=True)
    subprocess.run(["msgfmt", "-o", str(out / "vert.mo"), str(PO)], check=True)
    return tmp_path / "locale"


def test_falls_back_to_source():
    i18n.setup(languages=["xx"])
    try:
        assert i18n._("Esc to cancel") == "Esc to cancel"
    finally:
        i18n.setup()


@pytest.mark.skipif(shutil.which("msgfmt") is None, reason="gettext tools missing")
def test_indonesian_translation(tmp_path):
    i18n.setup(localedir=_compile(tmp_path), languages=["id"])
    try:
        assert i18n._("Esc to cancel") == "Esc untuk batal"
        assert i18n.ngettext("{n} file", "{n} files", 3) == "{n} file"
    finally:
        i18n.setup()


@pytest.mark.skipif(shutil.which("msgfmt") is None, reason="gettext tools missing")
def test_po_file_is_valid():
    subprocess.run(["msgfmt", "--check", "-o", "/dev/null", str(PO)], check=True)


def test_new_defaults_are_translated(xdg, monkeypatch):
    monkeypatch.setattr(presets, "_", lambda s: s.upper())
    cfg, _warn = presets.load()
    mp3 = next(p for p in cfg.presets if p.id == "to-mp3")
    assert mp3.name == "TO MP3" and mp3.hint == "SMALL"
    reloaded, _warn = presets.load()
    assert next(p for p in reloaded.presets if p.id == "to-mp3").name == "TO MP3"
