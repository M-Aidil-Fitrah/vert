import pytest


@pytest.fixture(autouse=True)
def xdg(tmp_path, monkeypatch):
    """Point every XDG dir at a temporary location, for every test, so the
    suite never touches the real config, cache, history or install."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    return tmp_path


import shutil
import subprocess
from pathlib import Path

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")
needs_magick = pytest.mark.skipif(shutil.which("magick") is None, reason="ImageMagick not installed")


def make_wav(path: Path, seconds: float = 1.0) -> Path:
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
                    "-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}",
                    str(path)], check=True)
    return path


def ffprobe_codec(path: Path) -> str:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0",
                          "-show_entries", "stream=codec_name", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=True)
    return out.stdout.strip()


def preset_by_id(pid: str):
    from vert import presets
    return next(p for p in presets.load_defaults().presets if p.id == pid)


def h264_args() -> list[str]:
    """Video encoder arguments that work with the ffmpeg at hand (CI has ffmpeg-free)."""
    out = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True,
                         text=True).stdout if shutil.which("ffmpeg") else ""
    from vert.deps import _encoder_works
    for enc in ("libx264", "libopenh264"):
        if enc in out.split() and _encoder_works(enc):
            return ["-c:v", enc, "-pix_fmt", "yuv420p"]
    return ["-c:v", "mpeg4"]


def working_h264():
    """Name of an H.264 encoder that really encodes here (libx264 locally, libopenh264
    on CI with ffmpeg-free), or None."""
    if not shutil.which("ffmpeg"):
        return None
    from vert.deps import _encoder_list, _encoder_works
    listed = _encoder_list().split()
    return next((e for e in ("libx264", "libopenh264") if e in listed and _encoder_works(e)),
                None)
