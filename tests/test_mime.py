from pathlib import Path

import pytest

from vert import mime


@pytest.mark.parametrize("name,cat", [
    ("a.MP3", "audio"),
    ("b.mkv", "video"),
    ("c.heic", "image"),
    ("d.docx", "office"),
    ("e.odt", "office"),
    ("f.pdf", "pdf"),
    ("g.txt", "text"),
    ("notes.md", "markdown"),
    ("README.markdown", "markdown"),
    ("data.csv", None),
    ("h", None),
])
def test_category_for_path(name, cat):
    assert mime.category_for_path(Path(name)) == cat


@pytest.mark.parametrize("m,cat", [
    ("audio/flac", "audio"),
    ("video/webm", "video"),
    ("image/webp", "image"),
    ("application/vnd.ms-powerpoint", "office"),
    ("application/vnd.oasis.opendocument.spreadsheet", "office"),
    ("application/pdf", "pdf"),
    ("text/plain", "text"),
    ("text/markdown", "markdown"),
    ("text/html", None),
])
def test_category_for_mime(m, cat):
    assert mime.category_for_mime(m) == cat
