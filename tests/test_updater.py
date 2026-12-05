import http.server
import io
import json
import shutil
import subprocess
import tarfile
import threading
from pathlib import Path

import pytest

from vert import updater

REPO = Path(__file__).resolve().parents[1]

CHANGELOG = """# Changelog

## [Unreleased]

## [0.5.0] - 2027-01-02

### Added
- Big thing.

## [0.4.1] - 2027-01-01

### Fixed
- Small fix.

## [0.4.0] - 2026-12-06

### Added
- Updates.
"""


def test_parse_and_compare_versions():
    assert updater.parse_version("v0.4.1") == (0, 4, 1)
    assert updater.parse_version("0.10.0") > updater.parse_version("0.9.9")
    assert updater.parse_version("v1.0-beta") is None
    assert updater.parse_version("latest") is None


def test_latest_from_tags():
    tags = [{"name": "v0.3.0"}, {"name": "v0.10.0"}, {"name": "v0.9.1"}, {"name": "nightly"}]
    assert updater.latest_from_tags(tags) == "0.10.0"
    assert updater.latest_from_tags([]) is None


def test_changelog_between():
    sections = updater.changelog_between(CHANGELOG, "0.4.0", "0.5.0")
    assert [v for v, _body in sections] == ["0.5.0", "0.4.1"]
    assert "Big thing." in sections[0][1] and "Small fix." in sections[1][1]
    assert updater.changelog_between(CHANGELOG, "0.5.0", "0.5.0") == []


def test_safe_extract_refuses_escape(tmp_path):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        data = b"x"
        info = tarfile.TarInfo("../evil.txt")
        info.size = len(data)
        tar.addfile(info, io.BytesIO(data))
    archive = tmp_path / "a.tar.gz"
    archive.write_bytes(buf.getvalue())
    with pytest.raises(updater.UpdateError):
        updater.extract(archive, tmp_path / "out")
    assert not (tmp_path / "evil.txt").exists()


class _Server:
    """Pretend to be GitHub: /repos/<repo>/tags, archive and raw CHANGELOG."""

    def __init__(self, root: Path, tags):
        self.root, self.tags, self.hits = root, tags, []
        outer = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                outer.hits.append(self.path)
                if self.path.split("?")[0].endswith("/tags"):
                    body = json.dumps(outer.tags).encode()
                else:
                    f = outer.root / self.path.lstrip("/")
                    if not f.is_file():
                        self.send_response(404)
                        self.end_headers()
                        return
                    body = f.read_bytes()
                self.send_response(200)
                self.end_headers()
                self.wfile.write(body)

        self.httpd = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.httpd.server_port}"

    def close(self):
        self.httpd.shutdown()


def test_check_uses_server_and_caches(monkeypatch, tmp_path):
    server = _Server(tmp_path, [{"name": "v0.4.0"}, {"name": "v9.9.9"}])
    monkeypatch.setenv("VERT_UPDATE_SERVER", server.url)
    try:
        assert updater.check(force=True) == "9.9.9"
        hits = len(server.hits)
        assert updater.check() == "9.9.9"        # cached: no new request today
        assert len(server.hits) == hits
    finally:
        server.close()


def test_check_offline_returns_none(monkeypatch):
    monkeypatch.setenv("VERT_UPDATE_SERVER", "http://127.0.0.1:9")
    assert updater.check(force=True) is None


def test_no_update_when_current_is_newest(monkeypatch, tmp_path):
    server = _Server(tmp_path, [{"name": "v0.0.1"}])
    monkeypatch.setenv("VERT_UPDATE_SERVER", server.url)
    try:
        assert updater.check(force=True) is None
    finally:
        server.close()


@pytest.mark.skipif(shutil.which("meson") is None, reason="meson missing")
def test_install_downloads_builds_and_installs(monkeypatch, tmp_path):
    # A fake release v0.4.99 made from this source tree.
    src = tmp_path / "vert-0.4.99"
    subprocess.run(["git", "-C", str(REPO), "archive", "--prefix=vert-0.4.99/", "-o",
                    str(tmp_path / "plain.tar"), "HEAD"], check=True)
    with tarfile.open(tmp_path / "plain.tar") as t:
        t.extractall(tmp_path, filter="data")
    meson = src / "meson.build"
    text = meson.read_text()
    meson.write_text(text.replace(text[text.index("version: '"):].split(",")[0],
                                  "version: '0.4.99'", 1))
    served = tmp_path / "srv" / updater.REPO / "archive" / "refs" / "tags"
    served.mkdir(parents=True)
    with tarfile.open(served / "v0.4.99.tar.gz", "w:gz") as t:
        t.add(src, arcname="vert-0.4.99")
    server = _Server(tmp_path / "srv", [{"name": "v0.4.99"}])
    monkeypatch.setenv("VERT_UPDATE_SERVER", server.url)
    prefix = tmp_path / "prefix"
    log = []
    try:
        updater.install("0.4.99", prefix, log.append)
    finally:
        server.close()
    out = subprocess.run([str(prefix / "bin" / "vert"), "--version"], capture_output=True,
                         text=True)
    assert out.stdout.strip() == "vert 0.4.99", log[-5:]
    assert updater.pending_whats_new() == "0.4.99"


def test_failed_download_changes_nothing(monkeypatch, tmp_path):
    server = _Server(tmp_path, [{"name": "v0.4.98"}])
    monkeypatch.setenv("VERT_UPDATE_SERVER", server.url)
    prefix = tmp_path / "prefix"
    try:
        with pytest.raises(updater.UpdateError):
            updater.install("0.4.98", prefix, lambda line: None)
    finally:
        server.close()
    assert not prefix.exists()
