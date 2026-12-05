"""Turn presets and files into runnable jobs."""
from datetime import date
from pathlib import Path

from vert.deps import DepStatus
from vert.engine import ffmpeg
from vert.engine.job import Job
from vert.naming import render_name, temp_path, unique_path
from vert.presets import Preset


def _output_ext(preset: Preset, src: Path) -> str:
    if preset.output == "same":
        return src.suffix.lstrip(".").lower()
    return preset.output


def _final_path(preset: Preset, src: Path, today: date, reserved: set) -> Path:
    directory = Path(preset.output_dir).expanduser() if preset.output_dir else src.parent
    name = render_name(preset.filename, src, _output_ext(preset, src), preset.id, today)
    final = unique_path(directory, name, reserved)
    reserved.add(final)
    return final


def plan_jobs(preset: Preset, files: list[Path], st: DepStatus, today: date) -> list[Job]:
    files = [Path(f).absolute() for f in files]
    reserved: set = set()
    jobs = []
    for src in files:
        final = _final_path(preset, src, today, reserved)
        tmp = temp_path(final)
        if preset.backend == "ffmpeg":
            argv = ffmpeg.build(preset, src, tmp, st.h264_encoder)
            jobs.append(Job(preset, [src], final, argv, tmp, "ffmpeg",
                            ffmpeg.probe_duration(src)))
        else:
            raise NotImplementedError(preset.backend)
    return jobs
