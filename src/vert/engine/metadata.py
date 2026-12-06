"""Remove metadata without re-encoding the content.

Photos use exiftool (keeping orientation and colour profile so the picture looks
the same), PDFs are cleaned and then rewritten so the old values are not left in
an earlier revision, audio and video are stream-copied by ffmpeg, and Office or
OpenDocument files get their document properties blanked.
"""
import re
import zipfile
from pathlib import Path

NS_CORE = ('xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
           'xmlns:dc="http://purl.org/dc/elements/1.1/" '
           'xmlns:dcterms="http://purl.org/dc/terms/" '
           'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"')
BLANK = {
    "docProps/core.xml": f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                         f'<cp:coreProperties {NS_CORE}/>',
    "docProps/app.xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                        '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/'
                        '2006/extended-properties" xmlns:vt="http://schemas.openxmlformats.org/'
                        'officeDocument/2006/docPropsVTypes"/>',
    "docProps/custom.xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                           '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/'
                           '2006/custom-properties" xmlns:vt="http://schemas.openxmlformats.org/'
                           'officeDocument/2006/docPropsVTypes"/>',
}
ODF_META = ('<?xml version="1.0" encoding="UTF-8"?><office:document-meta xmlns:office="urn:oasis:'
            'names:tc:opendocument:xmlns:office:1.0" xmlns:meta="urn:oasis:names:tc:opendocument:'
            'xmlns:meta:1.0" office:version="1.3"><office:meta/></office:document-meta>')


def build_image(src: Path, tmp: Path) -> list[str]:
    return ["exiftool", "-q", "-m", "-all=", "-tagsFromFile", "@", "-Orientation",
            "-ICC_Profile", "-o", str(tmp), str(src)]


def build_pdf_clean(src: Path, stage: Path) -> list[str]:
    return ["exiftool", "-q", "-m", "-all=", "-o", str(stage), str(src)]


def build_pdf_rewrite(stage: Path, tmp: Path) -> list[str]:
    """qpdf writes only objects still in use, dropping the previous revision."""
    return ["qpdf", str(stage), str(tmp)]


def _drop_relationship(xml: bytes, needle: str) -> bytes:
    return re.sub(rb"<Relationship\b[^>]*" + needle.encode() + rb"[^>]*/>", b"", xml)


def clean_office(src: Path, dst: Path) -> None:
    """Copy an Office or OpenDocument file with its document properties blanked."""
    with zipfile.ZipFile(src) as zin:
        names = zin.namelist()
        odf = "meta.xml" in names and "mimetype" in names
        ooxml = "[Content_Types].xml" in names
        if not (odf or ooxml):
            raise ValueError("not an Office or OpenDocument file")
        with zipfile.ZipFile(dst, "w") as zout:
            for info in zin.infolist():
                name = info.filename
                data = zin.read(name)
                if ooxml:
                    if name.startswith("docProps/thumbnail"):
                        continue
                    if name in BLANK:
                        data = BLANK[name].encode()
                    elif name == "_rels/.rels":
                        data = _drop_relationship(data, "thumbnail")
                else:
                    if name.startswith("Thumbnails/"):
                        continue
                    if name == "meta.xml":
                        data = ODF_META.encode()
                    elif name == "META-INF/manifest.xml":
                        data = re.sub(rb"<manifest:file-entry\b[^>]*[Tt]humbnail[^>]*/>", b"",
                                      data)
                out = zipfile.ZipInfo(name, info.date_time)
                out.compress_type = info.compress_type
                out.external_attr = info.external_attr
                zout.writestr(out, data)
