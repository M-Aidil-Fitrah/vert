import shutil
import subprocess
import zipfile
from datetime import date
from pathlib import Path

import pytest

from conftest import make_wav, needs_ffmpeg, needs_magick, preset_by_id
from vert import deps, engine, presets
from vert.engine import metadata
from vert.engine.runner import Runner

TODAY = date(2026, 12, 6)
needs_exiftool = pytest.mark.skipif(shutil.which("exiftool") is None, reason="exiftool missing")


def _status(**kw):
    st = deps.DepStatus(binaries={b: True for b in deps.BINARIES}, h264_encoder="libx264",
                        img2pdf=True)
    for k, v in kw.items():
        setattr(st, k, v)
    return st


def _run(jobs):
    r = Runner(jobs, 2, lambda i, s: None)
    r.start()
    return r.wait()


def test_presets_exist_and_are_named_clean():
    for pid, kinds in (("clean-image", ["image"]), ("clean-pdf", ["pdf"]),
                       ("clean-media", ["audio", "video"]), ("clean-office", ["office"])):
        p = preset_by_id(pid)
        assert p.inputs == kinds and p.filename == "{name}-clean.{ext}" and p.output == "same"


def test_image_argv_keeps_orientation_and_profile():
    argv = metadata.build_image(Path("/p/a.jpg"), Path("/p/.t.jpg"))
    assert argv[0] == "exiftool" and "-all=" in argv
    assert "-Orientation" in argv and "-ICC_Profile" in argv
    assert argv[-3:] == ["-o", "/p/.t.jpg", "/p/a.jpg"]


def test_pdf_is_rewritten_after_exiftool(tmp_path):
    [job] = engine.plan_jobs(preset_by_id("clean-pdf"), [tmp_path / "a.pdf"], _status(), TODAY)
    assert job.argv[0] == "exiftool" and job.then[0][0] == "qpdf"
    assert job.extra_tmp and job.extra_tmp[0] != job.tmp  # the intermediate file is cleaned up


def test_office_uses_internal_tool(tmp_path):
    [job] = engine.plan_jobs(preset_by_id("clean-office"), [tmp_path / "a.docx"], _status(),
                             TODAY)
    assert "clean-office" in job.argv and job.argv[-1] == str(job.tmp)


def test_dependencies_per_kind():
    assert deps.needed_binaries(preset_by_id("clean-image")) == ["exiftool"]
    assert deps.needed_binaries(preset_by_id("clean-pdf")) == ["exiftool", "qpdf"]
    assert deps.needed_binaries(preset_by_id("clean-office")) == []
    assert deps.packages_for(["exiftool"]) == ["perl-Image-ExifTool"]


# ---- audio / video: lossless stream copy ---------------------------------------------------
@needs_ffmpeg
def test_media_metadata_removed_without_reencoding(tmp_path):
    src = tmp_path / "lagu.mp3"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-nostdin", "-y", "-f", "lavfi", "-i",
                    "sine=d=1", "-metadata", "title=Rahasia", "-metadata", "artist=Budi",
                    "-metadata", "comment=GPS 1,2", str(src)], check=True)
    [st] = _run(engine.plan_jobs(preset_by_id("clean-media"), [src], _status(), TODAY))
    assert st.status == "done", st.log
    assert st.outputs == [tmp_path / "lagu-clean.mp3"]
    tags = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format_tags", "-of",
                           "json", str(st.outputs[0])], capture_output=True, text=True).stdout
    assert "Rahasia" not in tags and "Budi" not in tags and "GPS" not in tags
    assert src.exists()


@needs_ffmpeg
def test_video_metadata_and_cover_removed(tmp_path):
    src = tmp_path / "film.mp4"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-nostdin", "-y", "-f", "lavfi", "-i",
                    "testsrc=duration=1:size=160x120:rate=10", "-metadata", "title=Rahasia",
                    "-metadata", "location=+01.0+101.0/", "-c:v", "mpeg4", str(src)], check=True)
    [st] = _run(engine.plan_jobs(preset_by_id("clean-media"), [src], _status(), TODAY))
    assert st.status == "done", st.log
    tags = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format_tags", "-of",
                           "json", str(st.outputs[0])], capture_output=True, text=True).stdout
    assert "Rahasia" not in tags and "location" not in tags.lower()


# ---- Office / ODF: document properties -----------------------------------------------------
def _docx(path: Path) -> Path:
    core = ('<?xml version="1.0" encoding="UTF-8"?><cp:coreProperties xmlns:cp="http://schemas.'
            'openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/'
            'dc/elements/1.1/"><dc:creator>Budi Santoso</dc:creator><cp:lastModifiedBy>Siti'
            '</cp:lastModifiedBy></cp:coreProperties>')
    app = ('<?xml version="1.0" encoding="UTF-8"?><Properties xmlns="http://schemas.openxml'
           'formats.org/officeDocument/2006/extended-properties"><Company>PT Rahasia</Company>'
           '</Properties>')
    types = ('<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxml'
             'formats.org/package/2006/content-types"><Default Extension="rels" ContentType='
             '"application/vnd.openxmlformats-package.relationships+xml"/><Default Extension='
             '"xml" ContentType="application/xml"/><Default Extension="jpeg" ContentType='
             '"image/jpeg"/><Override PartName="/word/document.xml" ContentType="application/'
             'vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/><Override '
             'PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.'
             'core-properties+xml"/><Override PartName="/docProps/app.xml" ContentType="'
             'application/vnd.openxmlformats-officedocument.extended-properties+xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.'
            'openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://'
            'schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target'
            '="word/document.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.'
            'org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"'
            '/><Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/'
            '2006/relationships/extended-properties" Target="docProps/app.xml"/><Relationship '
            'Id="rId4" Type="http://schemas.openxmlformats.org/package/2006/relationships/'
            'metadata/thumbnail" Target="docProps/thumbnail.jpeg"/></Relationships>')
    body = ('<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="http://schemas.openxml'
            'formats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>Halo Vert</w:t>'
            '</w:r></w:p></w:body></w:document>')
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("[Content_Types].xml", types)
        z.writestr("_rels/.rels", rels)
        z.writestr("word/document.xml", body)
        z.writestr("docProps/core.xml", core)
        z.writestr("docProps/app.xml", app)
        z.writestr("docProps/thumbnail.jpeg", b"\xff\xd8thumbnail of the first page")
    return path


def test_office_properties_blanked_and_document_kept(tmp_path):
    src = _docx(tmp_path / "surat.docx")
    dst = tmp_path / "out.docx"
    metadata.clean_office(src, dst)
    z = zipfile.ZipFile(dst)
    blob = b"".join(z.read(n) for n in z.namelist())
    assert b"Budi" not in blob and b"Siti" not in blob and b"Rahasia" not in blob
    assert "docProps/thumbnail.jpeg" not in z.namelist()
    assert b"thumbnail" not in z.read("_rels/.rels")
    assert b"Halo Vert" in z.read("word/document.xml")
    assert z.testzip() is None


@pytest.mark.skipif(shutil.which("soffice") is None, reason="soffice missing")
def test_cleaned_docx_still_opens(tmp_path):
    [st] = _run(engine.plan_jobs(preset_by_id("clean-office"), [_docx(tmp_path / "s.docx")],
                                 _status(), TODAY))
    assert st.status == "done", st.log
    out = subprocess.run(["soffice", f"-env:UserInstallation=file://{tmp_path}/lo", "--headless",
                          "--convert-to", "txt:Text", "--outdir", str(tmp_path),
                          str(st.outputs[0])], capture_output=True, text=True)
    assert "Halo Vert" in (tmp_path / "s-clean.txt").read_text()


def test_office_odf_meta_blanked(tmp_path):
    src = tmp_path / "a.odt"
    meta = ('<?xml version="1.0"?><office:document-meta xmlns:office="urn:oasis:names:tc:'
            'opendocument:xmlns:office:1.0" xmlns:dc="http://purl.org/dc/elements/1.1/" '
            'xmlns:meta="urn:oasis:names:tc:opendocument:xmlns:meta:1.0"><office:meta><meta:'
            'initial-creator>Budi</meta:initial-creator><dc:creator>Budi</dc:creator>'
            '</office:meta></office:document-meta>')
    manifest = ('<?xml version="1.0"?><manifest:manifest xmlns:manifest="urn:oasis:names:tc:'
                'opendocument:xmlns:manifest:1.0"><manifest:file-entry manifest:full-path="/" '
                'manifest:media-type="application/vnd.oasis.opendocument.text"/><manifest:'
                'file-entry manifest:full-path="meta.xml" manifest:media-type="text/xml"/>'
                '<manifest:file-entry manifest:full-path="Thumbnails/thumbnail.png" manifest:'
                'media-type="image/png"/></manifest:manifest>')
    with zipfile.ZipFile(src, "w") as z:
        z.writestr("mimetype", "application/vnd.oasis.opendocument.text")
        z.writestr("meta.xml", meta)
        z.writestr("content.xml", "<office:document-content xmlns:office='urn:oasis:names:tc:"
                                  "opendocument:xmlns:office:1.0'/>")
        z.writestr("Thumbnails/thumbnail.png", b"png")
        z.writestr("META-INF/manifest.xml", manifest)
    dst = tmp_path / "o.odt"
    metadata.clean_office(src, dst)
    z = zipfile.ZipFile(dst)
    assert b"Budi" not in z.read("meta.xml")
    assert "Thumbnails/thumbnail.png" not in z.namelist()
    assert b"thumbnail" not in z.read("META-INF/manifest.xml")
    assert z.namelist()[0] == "mimetype"  # ODF requires it first


# ---- images and PDF (need exiftool) ---------------------------------------------------------
@needs_exiftool
@needs_magick
def test_photo_metadata_removed_and_orientation_kept(tmp_path):
    src = tmp_path / "foto.jpg"
    subprocess.run(["magick", "-size", "20x10", "xc:red", str(src)], check=True)
    subprocess.run(["exiftool", "-q", "-overwrite_original", "-Artist=Budi",
                    "-GPSLatitude=1.5", "-GPSLatitudeRef=N", "-Orientation#=6", "-Make=Canon",
                    str(src)], check=True)
    [st] = _run(engine.plan_jobs(preset_by_id("clean-image"), [src], _status(), TODAY))
    assert st.status == "done", st.log
    out = subprocess.run(["exiftool", "-s", "-G", str(st.outputs[0])], capture_output=True,
                         text=True).stdout
    assert "Budi" not in out and "GPS" not in out and "Canon" not in out
    assert "Orientation" in out
    assert "Artist" in subprocess.run(["exiftool", "-s", str(src)], capture_output=True,
                                      text=True).stdout  # the original is untouched


@needs_exiftool
@needs_magick
@pytest.mark.skipif(shutil.which("qpdf") is None, reason="qpdf missing")
def test_pdf_metadata_removed_for_good(tmp_path):
    src = tmp_path / "laporan.pdf"
    subprocess.run(["magick", "-size", "60x80", "xc:white", str(src)], check=True)
    subprocess.run(["exiftool", "-q", "-overwrite_original", "-Author=Budi Santoso",
                    "-Title=Rahasia", str(src)], check=True)
    [st] = _run(engine.plan_jobs(preset_by_id("clean-pdf"), [src], _status(), TODAY))
    assert st.status == "done", st.log
    raw = st.outputs[0].read_bytes()
    assert b"Budi" not in raw and b"Rahasia" not in raw  # not even in an old revision
    assert not [p for p in tmp_path.iterdir() if ".vert-tmp" in p.name]
