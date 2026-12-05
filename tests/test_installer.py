import pytest

from conftest import preset_by_id
from vert import deps, installer


def _st(**missing):
    bins = {b: True for b in deps.BINARIES}
    bins.update({k: False for k in missing})
    return deps.DepStatus(binaries=bins, h264_encoder="libx264", img2pdf=True)


def test_install_command_is_sorted_and_unique():
    assert deps.install_command(["poppler-utils", "pandoc", "poppler-utils"]) == \
        "sudo dnf install pandoc poppler-utils"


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
    assert "swap ffmpeg-free ffmpeg" in deps.RPMFUSION_COMMAND


def test_install_call_arguments():
    variant = installer.install_arguments(["pandoc"])
    assert variant.get_type_string() == "(uass)"
    assert variant.unpack() == (0, ["pandoc"], "hide-finished")


def test_available_false_without_session_service(monkeypatch):
    monkeypatch.setattr(installer, "_bus_names", lambda: {"org.example.Other"})
    assert installer.available() is False
    monkeypatch.setattr(installer, "_bus_names", lambda: {installer.SERVICE})
    assert installer.available() is True
