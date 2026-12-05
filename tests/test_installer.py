import shlex

import pytest

from conftest import preset_by_id
from vert import deps, installer


def _st(**missing):
    bins = {b: True for b in deps.BINARIES}
    bins.update({k: False for k in missing})
    return deps.DepStatus(binaries=bins, h264_encoder="libx264", img2pdf=True)


def test_install_command_is_sorted_and_unique():
    assert deps.install_command(["poppler-utils", "pandoc-cli", "poppler-utils"]) == \
        "sudo dnf install pandoc-cli poppler-utils"


def test_pandoc_package_name_matches_fedora():
    assert deps.packages_for(["pandoc"]) == ["pandoc-cli"]


def test_missing_packages_for_preset():
    assert deps.missing_packages(preset_by_id("to-mp3"), _st()) == []
    assert deps.missing_packages(preset_by_id("office-to-pdf"), _st(soffice=True)) == \
        ["libreoffice-writer", "libreoffice-calc", "libreoffice-impress"]
    assert deps.missing_packages(preset_by_id("pdf-to-png"), _st(pdftoppm=True)) == \
        ["poppler-utils"]


def test_missing_h264_points_to_rpmfusion():
    st = _st()
    st.h264_encoder = None
    assert deps.missing_packages(preset_by_id("to-mp4"), st) == []
    assert deps.needs_rpmfusion(preset_by_id("to-mp4"), st)
    assert "rpmfusion-free-release" in deps.RPMFUSION_COMMAND


def test_script_runs_command_and_waits():
    argv = installer.script("sudo dnf install pandoc-cli")
    assert argv[:2] == ["bash", "-c"]
    body = argv[2]
    assert "sudo dnf install pandoc-cli" in body and "read" in body


@pytest.mark.parametrize("name,expected_head", [
    ("ptyxis", ["ptyxis", "--new-window", "-x"]),
    ("kgx", ["kgx", "--"]),
    ("gnome-terminal", ["gnome-terminal", "--"]),
    ("konsole", ["konsole", "-e"]),
])
def test_terminal_argv(monkeypatch, name, expected_head):
    monkeypatch.setattr(installer.shutil, "which",
                        lambda b: f"/usr/bin/{b}" if b == name else None)
    argv = installer.terminal_argv("sudo dnf install x")
    assert argv[:len(expected_head)] == expected_head
    if name == "ptyxis":
        assert shlex.split(argv[-1])[:2] == ["bash", "-c"]
    else:
        assert argv[len(expected_head):len(expected_head) + 2] == ["bash", "-c"]


def test_no_terminal(monkeypatch):
    monkeypatch.setattr(installer.shutil, "which", lambda b: None)
    assert installer.terminal_argv("x") is None
    assert installer.open_in_terminal("x") is False
