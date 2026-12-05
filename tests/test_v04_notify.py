from pathlib import Path

from vert import config, main
from vert.engine.runner import JobState
from vert.ui import progress_text as pt

DATA = Path(__file__).resolve().parents[1] / "data"


def test_notification_targets():
    a = JobState(status="done", outputs=[Path("/x/out/a.png")], history_id="h1")
    b = JobState(status="failed")
    c = JobState(status="done", outputs=[Path("/x/out/c.png")], history_id="h2")
    folder, ids = pt.notification_targets([a, b, c])
    assert folder == "/x/out" and ids == ["h1", "h2"]
    assert pt.notification_targets([b]) == (None, [])


def test_desktop_file_is_dbus_activatable():
    desktop = (DATA / f"{config.APP_ID}.desktop.in").read_text()
    assert "DBusActivatable=true" in desktop
    service = (DATA / f"{config.APP_ID}.service.in").read_text()
    assert f"Name={config.APP_ID}" in service and "--gapplication-service" in service


def test_service_flag_is_recognised(monkeypatch):
    calls = []
    monkeypatch.setattr(main, "_settings", lambda service=False: calls.append(service) or 0)
    assert main.main(["--gapplication-service"]) == 0
    assert calls == [True]


def test_undo_action_moves_results(tmp_path, monkeypatch):
    from conftest import preset_by_id
    from vert import history
    from vert.ui import app_actions
    out = tmp_path / "a.png"
    out.write_text("x")
    entry_id = history.record(preset_by_id("to-png"), [], [out])
    trashed = []
    monkeypatch.setattr("vert.engine.actions._trash", trashed.append)
    moved, failed = app_actions.undo_entries([entry_id])
    assert (moved, failed) == (1, 0) and trashed == [out]


def test_undo_message_mentions_failures():
    from vert.ui import app_actions
    assert app_actions.undo_message(2, 0) == "Moved 2 files to Trash"
    assert "could not move 1" in app_actions.undo_message(0, 1)
