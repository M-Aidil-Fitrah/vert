"""Turn presets and files into runnable jobs."""
from datetime import date
from pathlib import Path

from vert.deps import DepStatus
from vert.engine import archive, document, ffmpeg, image, pdftools
from vert.mime import archive_stem
from vert.engine.job import Job
from vert.naming import render_name, temp_path, unique_path
from vert.presets import Preset


def _output_ext(preset: Preset, src: Path) -> str:
    if preset.output == "same":
        return src.suffix.lstrip(".").lower()
    return preset.output


def _name_source(preset: Preset, src: Path) -> Path:
    """Path whose stem is the name the user expects ({name} in templates)."""
    if src.is_dir():
        return Path(src.name + ".dir")
    if preset.backend == "archive" and preset.output == "extract":
        return Path(archive_stem(src) + ".dir")
    return src


def _final_path(preset: Preset, src: Path, today: date, reserved: set) -> Path:
    directory = Path(preset.output_dir).expanduser() if preset.output_dir else src.parent
    ext = "" if preset.output == "extract" else _output_ext(preset, src)
    name = render_name(preset.filename, _name_source(preset, src), ext, preset.id, today)
    final = unique_path(directory, name, reserved)
    reserved.add(final)
    return final


def plan_jobs(preset: Preset, files: list[Path], st: DepStatus, today: date) -> list[Job]:
    files = [Path(f).absolute() for f in files]
    reserved: set = set()
    if preset.backend == "archive" and preset.output == "zip" and files:
        final = _final_path(preset, files[0], today, reserved)
        tmp = temp_path(final)
        return [Job(preset, files, final, archive.build_zip(files, tmp), tmp, "tool",
                    cwd=files[0].parent)]
    if preset.backend == "pdfmerge" and files:
        final = _final_path(preset, files[0], today, reserved)
        tmp = temp_path(final)
        return [Job(preset, files, final, pdftools.build_merge(files, tmp), tmp, "tool")]
    if preset.backend == "img2pdf" and preset.options.get("combine") and files:
        final = _final_path(preset, files[0], today, reserved)
        tmp = temp_path(final)
        argv = document.build_images_to_pdf(files, tmp, st.img2pdf)
        return [Job(preset, files, final, argv, tmp, "img2pdf")]
    jobs = []
    for src in files:
        final = _final_path(preset, src, today, reserved)
        tmp = temp_path(final)
        if preset.backend == "ffmpeg":
            duration = ffmpeg.probe_duration(src)
            rate = ffmpeg.probe_sample_rate(src) if preset.options.get("loudnorm") else None
            argv = ffmpeg.build(preset, src, tmp, st.h264_encoder, duration, rate)
            jobs.append(Job(preset, [src], final, argv, tmp, "ffmpeg", duration))
        elif preset.backend == "pandoc":
            if preset.output == "pdf":
                first, rest = document.build_markdown_pdf(preset, src, tmp)
                jobs.append(Job(preset, [src], final, first, tmp, "document", then=rest))
            else:
                jobs.append(Job(preset, [src], final, document.build_pandoc(preset, src, tmp),
                                tmp, "pandoc"))
        elif preset.backend == "archive":
            jobs.append(Job(preset, [src], final, archive.build_extract(src, tmp), tmp,
                            "extract"))
        elif preset.backend == "pdftool":
            argv = (pdftools.build_text(src, tmp) if preset.output == "txt"
                    else pdftools.build_compress(src, tmp))
            jobs.append(Job(preset, [src], final, argv, tmp, "tool"))
        elif preset.backend == "image":
            jobs.append(Job(preset, [src], final, image.build(preset, src, tmp), tmp, "image"))
        elif preset.backend == "img2pdf":
            argv = document.build_images_to_pdf([src], tmp, st.img2pdf)
            jobs.append(Job(preset, [src], final, argv, tmp, "img2pdf"))
        elif preset.backend == "document":
            jobs.append(Job(preset, [src], final,
                            document.build_office(src, tmp, preset.output), tmp, "document"))
        elif preset.backend == "pdf":
            jobs.append(Job(preset, [src], final, document.build_pdf_to_png(preset, src, tmp),
                            tmp, "pdf"))
        else:
            raise ValueError(f"unknown backend {preset.backend}")
    return jobs
