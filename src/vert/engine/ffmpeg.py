"""ffmpeg command lines for audio and video presets."""
import subprocess
from pathlib import Path
from typing import Optional

from vert.presets import Preset

VIDEO_OUTPUTS = ("mp4", "webm", "mkv", "gif")


def _opt(preset: Preset, key: str, default):
    return preset.options.get(key, default)


def _codec_args(preset: Preset, h264: Optional[str]) -> list[str]:
    out = preset.output
    bitrate = str(_opt(preset, "audio_bitrate", "192k"))
    if out == "mp3":
        return ["-vn", "-c:a", "libmp3lame", "-b:a", bitrate]
    if out == "m4a":
        return ["-vn", "-c:a", "aac", "-b:a", bitrate]
    if out == "ogg":
        return ["-vn", "-c:a", "libvorbis", "-q:a", str(_opt(preset, "quality", 5))]
    if out == "flac":
        return ["-vn", "-c:a", "flac"]
    if out == "wav":
        return ["-vn", "-c:a", "pcm_s16le"]
    scale = _opt(preset, "scale", None)
    vf = ["-vf", f"scale={scale}"] if scale else []
    if out == "mp4":
        if h264 == "libopenh264":
            video = ["-c:v", "libopenh264", "-b:v", "4M"]
        else:
            video = ["-c:v", h264 or "libx264", "-crf", str(_opt(preset, "video_crf", 23)),
                     "-preset", "medium"]
        return video + vf + ["-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart"]
    if out == "webm":
        return (["-c:v", "libvpx-vp9", "-crf", str(_opt(preset, "video_crf", 32)), "-b:v", "0"]
                + vf + ["-c:a", "libopus"])
    if out == "mkv":
        return ["-map", "0", "-c", "copy"]
    if out == "gif":
        fps = _opt(preset, "fps", 12)
        scale = _opt(preset, "scale", "480:-1")
        graph = (f"fps={fps},scale={scale}:flags=lanczos,split[a][b];"
                 "[a]palettegen[p];[b][p]paletteuse")
        return ["-vf", graph, "-loop", "0"]
    raise ValueError(f"unsupported ffmpeg output: {out}")


def build(preset: Preset, src: Path, tmp: Path, h264: Optional[str]) -> list[str]:
    return (["ffmpeg", "-hide_banner", "-nostdin", "-y", "-i", str(src)]
            + _codec_args(preset, h264)
            + ["-progress", "pipe:1", "-nostats", str(tmp)])


def probe_duration(src: Path) -> Optional[float]:
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                              "-of", "csv=p=0", str(src)], capture_output=True, text=True,
                             timeout=15)
        return float(out.stdout.strip())
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
