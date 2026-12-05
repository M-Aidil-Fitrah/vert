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
