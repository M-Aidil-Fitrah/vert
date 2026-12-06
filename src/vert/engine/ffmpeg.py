"""ffmpeg command lines for audio and video presets."""
import re
import subprocess
from pathlib import Path
from typing import Optional

from vert.presets import Preset

VIDEO_OUTPUTS = ("mp4", "webm", "mkv", "gif")
VIDEO_CONTAINERS = ("mp4", "m4v", "mov", "mkv", "webm", "avi")
AUDIO_CODECS = {
    "mp3": "libmp3lame", "m4a": "aac", "aac": "aac", "ogg": "libvorbis", "oga": "libvorbis",
    "opus": "libopus", "flac": "flac", "wav": "pcm_s16le", "webm": "libopus",
    "aiff": "pcm_s16be", "aif": "pcm_s16be",
}
LOUDNORM = "loudnorm=I=-16:TP=-1.5:LRA=11"
AUDIO_KBPS = 128


def whatsapp_video_bitrate(duration_s: float, target_mb: float) -> int:
    """Video kbps so video + 128k audio stays under target_mb (5% safety)."""
    total_kbps = target_mb * 8 * 1024 * 1024 * 0.95 / duration_s / 1000
    return max(int(total_kbps - AUDIO_KBPS), 200)


def _same_args(preset: Preset, src: Path, sample_rate: Optional[int] = None) -> list[str]:
    ext = src.suffix.lstrip(".").lower()
    codec = AUDIO_CODECS.get(ext, "aac")
    if preset.options.get("strip_metadata"):
        # Copy the streams untouched; drop tags, chapters and (for audio) cover pictures.
        maps = ["-map", "0:a"] if ext in AUDIO_CODECS else ["-map", "0"]
        return maps + ["-map_metadata", "-1", "-map_metadata:s:v", "-1",
                       "-map_metadata:s:a", "-1", "-map_chapters", "-1", "-c", "copy"]
    if preset.options.get("remove_audio"):
        return ["-an", "-c:v", "copy"]
    if preset.options.get("loudnorm"):
        # Copy any picture stream untouched (video, or an album cover) and keep the
        # source sample rate: loudnorm otherwise resamples to 192 kHz.
        rate = ["-ar", str(sample_rate or 48000)]
        return ["-c:v", "copy", "-af", LOUDNORM, "-c:a", codec] + rate
    raise ValueError("this preset needs remove_audio or loudnorm")


def _opt(preset: Preset, key: str, default):
    return preset.options.get(key, default)


def _codec_args(preset: Preset, h264: Optional[str], src: Optional[Path] = None,
                duration_s: Optional[float] = None, sample_rate: Optional[int] = None
                ) -> list[str]:
    out = preset.output
    if out == "same":
        return _same_args(preset, src, sample_rate)
    if out == "mp4" and "target_mb" in preset.options:
        encoder = h264 or "libx264"
        scale = ["-vf", "scale=-2:'min(720,ih)'"]
        audio = ["-c:a", "aac", "-b:a", f"{AUDIO_KBPS}k", "-movflags", "+faststart"]
        if not duration_s:
            return ["-c:v", encoder, "-crf", "28", "-preset", "medium"] + scale + audio
        kbps = whatsapp_video_bitrate(duration_s, float(preset.options["target_mb"]))
        return (["-c:v", encoder, "-b:v", f"{kbps}k", "-maxrate", f"{kbps}k",
                 "-bufsize", f"{kbps * 2}k"] + scale + audio)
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


def build(preset: Preset, src: Path, tmp: Path, h264: Optional[str],
          duration_s: Optional[float] = None, sample_rate: Optional[int] = None) -> list[str]:
    return (["ffmpeg", "-hide_banner", "-nostdin", "-y", "-i", str(src)]
            + _codec_args(preset, h264, src, duration_s, sample_rate)
            + ["-progress", "pipe:1", "-nostats", str(tmp)])


def probe_sample_rate(src: Path) -> Optional[int]:
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0",
                              "-show_entries", "stream=sample_rate", "-of", "csv=p=0",
                              str(src)], capture_output=True, text=True, timeout=15)
        return int(out.stdout.strip())
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def probe_duration(src: Path) -> Optional[float]:
    """Seconds of media. Falls back to stream durations, then to reading the
    timestamps (a quick stream copy) for files whose container has no duration."""
    for entries in ("format=duration", "stream=duration"):
        try:
            out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", entries,
                                  "-of", "csv=p=0", str(src)], capture_output=True, text=True,
                                 timeout=15)
            values = [float(v) for v in out.stdout.split() if v not in ("", "N/A")]
            if values:
                return max(values)
        except (OSError, subprocess.SubprocessError, ValueError):
            pass
    try:
        out = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-i", str(src), "-map",
                              "0:v:0?", "-map", "0:a:0?", "-c", "copy", "-f", "null", "-"],
                             capture_output=True, text=True, timeout=120)
        times = re.findall(r"time=(\d+):(\d+):(\d+\.?\d*)", out.stderr)
        if times:
            h, m, s = times[-1]
            return int(h) * 3600 + int(m) * 60 + float(s)
    except (OSError, subprocess.SubprocessError, ValueError):
        pass
    try:  # raw streams have no timestamps at all: frames / frame rate
        out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0",
                              "-count_packets", "-show_entries",
                              "stream=avg_frame_rate,nb_read_packets", "-of", "csv=p=0",
                              str(src)], capture_output=True, text=True, timeout=120)
        rate, packets = out.stdout.strip().split(",")[:2]  # avg rate: r_frame_rate may be 2x
        num, den = (int(x) for x in rate.split("/"))
        if num and int(packets):
            return int(packets) * den / num
    except (OSError, subprocess.SubprocessError, ValueError):
        pass
    return None
