"""Turn presets and files into runnable jobs."""
from datetime import date
from pathlib import Path

from vert.deps import DepStatus
from vert.engine import archive, document, ffmpeg, image, metadata, pdftools
import uuid
from typing import Optional

from vert import config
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


def plan_jobs(preset: Preset, files: list[Path], st: DepStatus, today: date,
              secret: Optional[str] = None) -> list[Job]:
    files = [Path(f).absolute() for f in files]
    reserved: set = set()
    if preset.backend == "archive" and preset.output == "zip" and files:
        final = _final_path(preset, files[0], today, reserved)
        tmp = temp_path(final)
        return [Job(preset, files, final, archive.build_zip(files, tmp), tmp, "tool",
                    cwd=archive.zip_root(files))]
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
        elif preset.backend == "metadata":
            kind = preset.options.get("kind", "image")
            if kind == "pdf":
                stage = tmp.with_name(tmp.name + ".stage.pdf")
                jobs.append(Job(preset, [src], final, metadata.build_pdf_clean(src, stage), tmp,
                                "tool", then=[metadata.build_pdf_rewrite(stage, tmp)],
                                extra_tmp=[stage]))
            elif kind == "office":
                jobs.append(Job(preset, [src], final, config.vert_command()
                                + ["clean-office", str(src), str(tmp)], tmp, "tool"))
            else:
                jobs.append(Job(preset, [src], final, metadata.build_image(src, tmp), tmp,
                                "tool"))
        elif preset.backend == "archive":
            argv = archive.build_extract(src, tmp, rar_with_7z=st.rar_7z)
            jobs.append(Job(preset, [src], final, argv, tmp, "extract"))
        elif preset.backend == "pdftool":
            action = preset.options.get("action", "text" if preset.output == "txt" else "compress")
            if action == "split":
                jobs.append(Job(preset, [src], final, pdftools.build_split(src, tmp), tmp, "pdf"))
            elif action == "protect":
                if not secret:
                    raise ValueError("a password is needed to protect a PDF")
                if "\n" in str(src) or "\r" in str(src):
                    raise ValueError("file names with line breaks cannot be protected")
                argfile = str(config.cache_dir() / "private" / f"qpdf-{uuid.uuid4().hex}.args")
                jobs.append(Job(preset, [src], final, ["qpdf", f"@{argfile}"], tmp, "tool",
                                secret_files={argfile: pdftools.protect_arguments(
                                    src, tmp, secret)}))
            else:
                argv = {"text": pdftools.build_text, "rotate": pdftools.build_rotate,
                        "compress": pdftools.build_compress}[action](src, tmp)
                jobs.append(Job(preset, [src], final, argv, tmp, "tool"))
        elif preset.backend == "image":
            jobs.append(Job(preset, [src], final, image.build(preset, src, tmp), tmp, "image"))
        elif preset.backend == "img2pdf":
            argv = document.build_images_to_pdf([src], tmp, st.img2pdf)
            jobs.append(Job(preset, [src], final, argv, tmp, "img2pdf"))
        elif preset.backend == "document":
            office = document.build_office(src, tmp, preset.output,
                                           preset.options.get("import_filter", ""))
            jobs.append(Job(preset, [src], final, office, tmp, "document"))
        elif preset.backend == "pdf":
            jobs.append(Job(preset, [src], final, document.build_pdf_to_png(preset, src, tmp),
                            tmp, "pdf"))
        else:
            raise ValueError(f"unknown backend {preset.backend}")
    return jobs
