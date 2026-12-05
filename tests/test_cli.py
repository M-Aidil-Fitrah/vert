from conftest import make_wav, needs_ffmpeg
from vert import main


@needs_ffmpeg
def test_cli_convert_no_ui(tmp_path, xdg, capsys):
    src = make_wav(tmp_path / "a.wav", 0.3)
    code = main.main(["convert", "--preset", "to-mp3", "--no-ui", str(src)])
    assert code == 0
    assert f"done: {tmp_path / 'a.mp3'}" in capsys.readouterr().out
    assert (tmp_path / "a.mp3").exists()


@needs_ffmpeg
def test_cli_reports_failure(tmp_path, xdg, capsys):
    bad = tmp_path / "bad.wav"
    bad.write_text("x")
    assert main.main(["convert", "--preset", "to-mp3", "--no-ui", str(bad)]) == 1
    assert "failed:" in capsys.readouterr().err


def test_cli_unknown_preset(tmp_path, xdg, capsys):
    f = tmp_path / "a.wav"
    f.touch()
    assert main.main(["convert", "--preset", "nope", "--no-ui", str(f)]) == 2
    assert "nope" in capsys.readouterr().err


def test_cli_missing_file(tmp_path, xdg, capsys):
    assert main.main(["convert", "--preset", "to-mp3", "--no-ui",
                      str(tmp_path / "gone.wav")]) == 2
    assert "gone.wav" in capsys.readouterr().err


def test_prepare_convert_reports_bad_output_instead_of_raising(tmp_path, xdg):
    import json
    from vert import presets
    cfg, _ = presets.load()
    data = presets.to_dict(cfg)
    data["presets"][0]["output"] = "xyz"
    presets.config_path().write_text(json.dumps(data))
    f = tmp_path / "a.wav"
    f.touch()
    result = main.prepare_convert(data["presets"][0]["id"], [str(f)])
    assert isinstance(result, str) and "xyz" in result


def test_convert_ui_failure_is_shown(tmp_path, xdg, monkeypatch):
    shown = []
    monkeypatch.setattr(main, "_notify_error", shown.append)
    assert main.main(["convert", "--preset", "nope", str(tmp_path / "a.wav")]) == 2
    assert shown and "nope" in shown[0]


def test_protect_needs_password(tmp_path, xdg, capsys, monkeypatch):
    from vert import deps
    monkeypatch.setattr(deps, "cached", lambda *a, **k: deps.DepStatus(
        binaries={b: True for b in deps.BINARIES}, h264_encoder="libx264", img2pdf=True))
    f = tmp_path / "a.pdf"
    f.write_bytes(b"%PDF-1.4")
    assert main.main(["convert", "--preset", "protect-pdf", "--no-ui", str(f)]) == 2
    assert "password" in capsys.readouterr().err.lower()


def test_quiet_mode_skips_progress_window(tmp_path, xdg, monkeypatch):
    from vert import presets
    cfg, _w = presets.load()
    cfg.settings.show_progress = False
    presets.save(cfg)
    calls = []
    monkeypatch.setattr(main, "_convert_quiet", lambda cfg, jobs: calls.append("quiet") or 0)
    monkeypatch.setattr(main, "_convert_ui", lambda cfg, jobs: calls.append("window") or 0)
    f = tmp_path / "a.png"
    f.write_bytes(b"x")
    assert main.main(["convert", "--preset", "to-jpg", str(f)]) == 0
    assert calls == ["quiet"]


def test_drop_command(tmp_path):
    cmd = main.pick_command([tmp_path / "-a.png"])
    assert cmd[-3:] == ["pick", "--", str(tmp_path / "-a.png")]


def test_password_checks():
    from vert.ui.password_dialog import check_password
    assert check_password("", "") and check_password("a", "b")
    assert check_password("a\nb", "a\nb")
    assert check_password("rahasia", "rahasia") is None
