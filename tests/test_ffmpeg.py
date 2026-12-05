import subprocess
from datetime import date
from pathlib import Path

from conftest import ffprobe_codec, make_wav, needs_ffmpeg, preset_by_id
from vert import deps, engine
from vert.engine import ffmpeg

TODAY = date(2026, 12, 5)
SRC = Path("/music/rapat.m4a")
TMP = Path("/music/.rapat.vert-tmp.mp3")


def _status(h264="libx264"):
    return deps.DepStatus(binaries={b: True for b in deps.BINARIES}, h264_encoder=h264,
                          img2pdf=True)


def test_mp3_argv():
    argv = ffmpeg.build(preset_by_id("to-mp3"), SRC, TMP, "libx264")
    assert argv[:6] == ["ffmpeg", "-hide_banner", "-nostdin", "-y", "-i", str(SRC)]
    assert argv[6:12] == ["-vn", "-c:a", "libmp3lame", "-b:a", "192k", "-progress"]
    assert argv[-3:] == ["pipe:1", "-nostats", str(TMP)]


def test_mp4_argv_libx264():
    argv = ffmpeg.build(preset_by_id("to-mp4"), SRC, TMP, "libx264")
    joined = " ".join(argv)
    assert "-c:v libx264 -crf 23 -preset medium" in joined
    assert "-movflags +faststart" in joined


def test_mp4_argv_openh264_uses_bitrate():
    argv = ffmpeg.build(preset_by_id("to-mp4"), SRC, TMP, "libopenh264")
    joined = " ".join(argv)
    assert "-c:v libopenh264 -b:v 4M" in joined
    assert "-crf" not in joined


def test_compress_adds_scale():
    argv = ffmpeg.build(preset_by_id("compress-video"), SRC, TMP, "libx264")
    assert "-vf" in argv and argv[argv.index("-vf") + 1] == "scale=1280:-2"


def test_gif_filter():
    argv = ffmpeg.build(preset_by_id("to-gif"), SRC, TMP, "libx264")
    vf = argv[argv.index("-vf") + 1]
    assert vf == ("fps=12,scale=480:-1:flags=lanczos,split[a][b];"
                  "[a]palettegen[p];[b][p]paletteuse")
    assert argv[argv.index("-loop") + 1] == "0"


def test_mkv_is_remux():
    argv = ffmpeg.build(preset_by_id("to-mkv"), SRC, TMP, None)
    assert "-map 0 -c copy" in " ".join(argv)


def test_plan_jobs_uses_absolute_paths(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "-intro.wav").touch()
    monkeypatch.setattr(ffmpeg, "probe_duration", lambda src: 1.0)
    [job] = engine.plan_jobs(preset_by_id("to-mp3"), [Path("-intro.wav")], _status(), TODAY)
    assert job.inputs == [tmp_path / "-intro.wav"]
    assert job.final == tmp_path / "-intro.mp3"
    assert job.tmp.parent == tmp_path and job.tmp.name.startswith(".vert-tmp-")
    assert str(tmp_path / "-intro.wav") in job.argv
    assert job.kind == "ffmpeg" and job.duration_s == 1.0


def test_plan_jobs_reserves_names_within_batch(tmp_path, monkeypatch):
    monkeypatch.setattr(ffmpeg, "probe_duration", lambda src: None)
    a, b = tmp_path / "a.wav", tmp_path / "a.flac"
    a.touch(), b.touch()
    jobs = engine.plan_jobs(preset_by_id("to-mp3"), [a, b], _status(), TODAY)
    assert [j.final.name for j in jobs] == ["a.mp3", "a (1).mp3"]


def test_plan_jobs_honors_output_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(ffmpeg, "probe_duration", lambda src: None)
    out = tmp_path / "out"
    preset = preset_by_id("to-mp3")
    preset.output_dir = str(out)
    (tmp_path / "a.wav").touch()
    [job] = engine.plan_jobs(preset, [tmp_path / "a.wav"], _status(), TODAY)
    assert job.final == out / "a.mp3"


@needs_ffmpeg
def test_probe_duration_real(tmp_path):
    src = make_wav(tmp_path / "s.wav", 1.0)
    assert abs(ffmpeg.probe_duration(src) - 1.0) < 0.1


@needs_ffmpeg
def test_wav_to_mp3_real(tmp_path):
    src = make_wav(tmp_path / "lagu é.wav")
    [job] = engine.plan_jobs(preset_by_id("to-mp3"), [src], _status(), TODAY)
    subprocess.run(job.argv, check=True, capture_output=True)
    assert job.tmp.exists()
    assert ffprobe_codec(job.tmp) == "mp3"
