import pytest

from vert import deps, presets


def _status(**bins):
    base = {"ffmpeg": True, "ffprobe": True, "magick": True, "soffice": True, "pdftoppm": True}
    base.update(bins)
    return base


@pytest.fixture
def fake_tools(monkeypatch):
    state = {"bins": _status(), "encoders": "libx264 libopenh264", "img2pdf": True}
    monkeypatch.setattr(deps.shutil, "which",
                        lambda name: f"/usr/bin/{name}" if state["bins"].get(name) else None)
    monkeypatch.setattr(deps, "_encoder_list", lambda: state["encoders"])
    monkeypatch.setattr(deps, "_has_img2pdf", lambda: state["img2pdf"])
    return state


def _preset(pid):
    return next(p for p in presets.load_defaults().presets if p.id == pid)


def test_h264_prefers_libx264(fake_tools):
    assert deps.check().h264_encoder == "libx264"


def test_h264_falls_back_to_openh264(fake_tools):
    fake_tools["encoders"] = "libopenh264 aac"
    assert deps.check().h264_encoder == "libopenh264"


def test_mp4_unavailable_without_h264(fake_tools):
    fake_tools["encoders"] = "aac libvorbis"
    ok, reason = deps.preset_available(_preset("to-mp4"), deps.check())
    assert not ok
    assert "RPM Fusion" in reason


def test_mp3_available_with_ffmpeg(fake_tools):
    assert deps.preset_available(_preset("to-mp3"), deps.check()) == (True, None)


def test_office_needs_soffice(fake_tools):
    fake_tools["bins"]["soffice"] = False
    ok, reason = deps.preset_available(_preset("office-to-pdf"), deps.check())
    assert not ok
    assert "LibreOffice" in reason


def test_pdf_needs_poppler(fake_tools):
    fake_tools["bins"]["pdftoppm"] = False
    ok, reason = deps.preset_available(_preset("pdf-to-png"), deps.check())
    assert not ok and "poppler" in reason


def test_images_to_pdf_works_with_magick_only(fake_tools):
    fake_tools["img2pdf"] = False
    assert deps.preset_available(_preset("images-to-pdf"), deps.check()) == (True, None)


def test_cache_roundtrip(xdg, fake_tools):
    first = deps.cached()
    fake_tools["bins"]["ffmpeg"] = False
    assert deps.cached() == first
    assert deps.cached(max_age_s=0).binaries["ffmpeg"] is False
