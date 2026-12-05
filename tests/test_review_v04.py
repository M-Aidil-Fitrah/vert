"""Regression tests for the v0.4 review findings."""
import http.server
import json
import threading
from pathlib import Path

import pytest

from vert import config, updater


def _serve(handler_body, status=200):
    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            self.send_response(status)
            self.end_headers()
            self.wfile.write(handler_body)

    httpd = http.server.HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, f"http://127.0.0.1:{httpd.server_port}"


# I2 a failed manual check is reported, not shown as "up to date"
def test_forced_check_reports_rate_limit(monkeypatch):
    httpd, url = _serve(b'{"message": "API rate limit exceeded"}', status=403)
    monkeypatch.setenv("VERT_UPDATE_SERVER", url)
    try:
        with pytest.raises(updater.CheckError):
            updater.check(force=True, raise_errors=True)
        assert updater.check(force=True) is None  # quiet background check stays silent
    finally:
        httpd.shutdown()


def test_forced_check_reports_bad_json(monkeypatch):
    httpd, url = _serve(b'{"not": "a list"}')
    monkeypatch.setenv("VERT_UPDATE_SERVER", url)
    try:
        with pytest.raises(updater.CheckError):
            updater.check(force=True, raise_errors=True)
    finally:
        httpd.shutdown()


def test_tags_request_asks_for_many():
    assert "per_page=100" in updater._urls()["tags"]


# I3 install failures say whether files may have changed
def test_update_error_knows_if_files_changed():
    assert updater.UpdateError("x").changed is False
    assert updater.UpdateError("x", changed=True).changed is True


# I4 only per-user installs update themselves
def test_can_update_only_for_writable_home_prefix(monkeypatch, tmp_path):
    monkeypatch.setattr(updater.shutil, "which", lambda b: "/usr/bin/meson")
    monkeypatch.setattr(config, "PREFIX", Path("/usr"))
    assert updater.can_update() is False
    home_prefix = Path.home() / ".local"
    monkeypatch.setattr(config, "PREFIX", home_prefix)
    assert updater.can_update() is (home_prefix.exists() and __import__("os").access(
        home_prefix, __import__("os").W_OK))
    monkeypatch.setattr(config, "PREFIX", None)
    assert updater.can_update() is False


# I5 one notification per new version
def test_notify_once_per_version():
    assert updater.should_notify("0.4.1") is True
    updater.mark_notified("0.4.1")
    assert updater.should_notify("0.4.1") is False
    assert updater.should_notify("0.4.2") is True


# minor: restart command survives quotes in paths
def test_restart_command_quotes_paths():
    from vert.ui.update_window import restart_command
    cmd = restart_command(["/home/o'neil/.local/bin/vert"], 4242)
    assert cmd[:2] == ["sh", "-c"] and "o'\"'\"'neil" in cmd[2]


def test_restart_waits_for_the_old_process():
    import subprocess, time
    from vert.ui.update_window import restart_command
    pid = int(subprocess.run(["sh", "-c", "sleep 1 >/dev/null 2>&1 & echo $!"],
                             capture_output=True, text=True).stdout)  # not our child
    started = time.monotonic()
    subprocess.run(restart_command(["true"], pid), check=True, timeout=10)
    assert time.monotonic() - started >= 0.8  # did not start before the old one ended


def test_restart_does_not_wait_for_a_zombie():
    import subprocess, time
    from vert.ui.update_window import restart_command
    child = subprocess.Popen(["true"])
    time.sleep(0.3)  # exited but not reaped: a zombie
    started = time.monotonic()
    subprocess.run(restart_command(["true"], child.pid), check=True, timeout=10)
    assert time.monotonic() - started < 2
    child.wait()
