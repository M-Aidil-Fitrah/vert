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
    ("data.xyz", None),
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


@pytest.mark.parametrize("name,cat", [
    ("a.zip", "archive"), ("b.7z", "archive"), ("c.rar", "archive"), ("d.tar.gz", "archive"),
    ("e.tgz", "archive"), ("f.tar.xz", "archive"), ("g.tar.zst", "archive"),
    ("h.csv", "csv"), ("i.svg", "image"),
])
def test_v03_categories(name, cat):
    assert mime.category_for_path(Path(name)) == cat


def test_folder_category(tmp_path):
    assert mime.category_for_path(tmp_path) == "folder"


def test_selection_category_marks_unknown_as_other():
    assert mime.selection_category(Path("x.weird")) == "other"
    assert mime.selection_category(Path("x.mp3")) == "audio"


def test_archive_stem():
    assert mime.archive_stem(Path("/a/backup.tar.gz")) == "backup"
    assert mime.archive_stem(Path("/a/foto.zip")) == "foto"
